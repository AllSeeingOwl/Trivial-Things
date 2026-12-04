"""Buzzer: joining, first buzz wins, host controls, sounds, and the live event stream."""
import json
import re
import threading
from pathlib import Path

import pytest

try:
    import buzzer_app
    import buzz_rooms as rooms
except ModuleNotFoundError:
    from buzzer import buzzer_app
    from buzzer import buzz_rooms as rooms

HERE = Path(__file__).resolve().parent


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(buzzer_app, 'ROOMS', rooms.RoomStore())
    buzzer_app.app.config['TESTING'] = True
    return buzzer_app.app.test_client()


def host(client):
    r = client.post('/api/rooms')
    assert r.status_code == 201
    return r.get_json()


def join(client, code, name, **extra):
    return client.post(f'/api/rooms/{code}/join', json={'name': name, **extra})


def player(client, code, name):
    r = join(client, code, name)
    assert r.status_code == 201, r.get_json()
    return r.get_json()['player']


def buzz(client, code, p):
    return client.post(f'/api/rooms/{code}/buzz', json={'token': p['token']}).get_json()


def test_page_loads(client):
    r = client.get('/')
    assert r.status_code == 200
    assert b'Join a game' in r.data
    assert "script-src 'self'" in r.headers['Content-Security-Policy']


def test_first_buzz_wins_and_locks_everyone_else(client):
    game = host(client)
    code = game['code']
    alice, bob, cara = (player(client, code, n) for n in ('Alice', 'Bob', 'Cara'))

    assert buzz(client, code, bob)['result'] == 'won'
    late = buzz(client, code, alice)
    assert late['result'] == 'late'
    assert buzz(client, code, cara)['result'] == 'late'
    assert buzz(client, code, alice)['result'] == 'late'  # pressing again changes nothing

    state = late['state']
    assert state['winner'] == bob['id']
    assert state['open'] is False
    view = buzzer_app.ROOMS.view(buzzer_app.ROOMS.get(code))
    assert [l['id'] for l in view['late']] == [alice['id'], cara['id']]
    assert all(l['behind'] >= 0 for l in view['late'])


def test_simultaneous_buzzes_have_exactly_one_winner(client):
    store = buzzer_app.ROOMS
    room = store.create()
    players = [store.join(room, f'P{i}') for i in range(20)]
    results = []
    start = threading.Barrier(len(players))

    def press(p):
        start.wait()
        results.append(store.buzz(room, p.token))

    threads = [threading.Thread(target=press, args=(p,)) for p in players]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert results.count('won') == 1
    assert results.count('late') == 19


def test_host_reset_opens_a_new_round(client):
    game = host(client)
    code, token = game['code'], game['host_token']
    alice, bob = player(client, code, 'Alice'), player(client, code, 'Bob')
    buzz(client, code, alice)

    r = client.post(f'/api/rooms/{code}/reset', json={'host_token': token})
    state = r.get_json()['state']
    assert state['open'] is True and state['winner'] is None and state['late'] == []
    assert state['round'] == 2
    assert buzz(client, code, bob)['result'] == 'won'


def test_wrong_answer_reopens_for_everyone_else(client):
    game = host(client)
    code, token = game['code'], game['host_token']
    alice, bob, cara = (player(client, code, n) for n in ('Alice', 'Bob', 'Cara'))
    reopen = lambda: client.post(f'/api/rooms/{code}/reopen', json={'host_token': token})

    assert reopen().status_code == 409  # nobody has buzzed yet
    buzz(client, code, alice)
    buzz(client, code, bob)  # late
    state = reopen().get_json()['state']
    assert state['open'] is True and state['winner'] is None and state['late'] == []
    assert state['out'] == [alice['id']] and state['round'] == 1 and state['turn'] == 2

    assert buzz(client, code, alice)['result'] == 'out'
    assert buzz(client, code, cara)['result'] == 'won'
    reopen()
    assert buzz(client, code, bob)['result'] == 'won'
    state = reopen().get_json()['state']
    assert sorted(state['out']) == sorted(p['id'] for p in (alice, bob, cara))
    assert state['open'] is False  # nobody left
    assert buzz(client, code, bob)['result'] == 'out'

    state = client.post(f'/api/rooms/{code}/reset', json={'host_token': token}).get_json()['state']
    assert state['out'] == [] and state['open'] is True and state['round'] == 2
    assert buzz(client, code, alice)['result'] == 'won'


def test_only_the_host_can_reopen(client):
    game = host(client)
    code = game['code']
    alice = player(client, code, 'Alice')
    buzz(client, code, alice)
    r = client.post(f'/api/rooms/{code}/reopen', json={'host_token': alice['token']})
    assert r.status_code == 409 and 'host' in r.get_json()['error']


def test_host_lock_stops_buzzing_until_reset(client):
    game = host(client)
    code, token = game['code'], game['host_token']
    alice = player(client, code, 'Alice')
    client.post(f'/api/rooms/{code}/lock', json={'host_token': token})
    assert buzz(client, code, alice)['result'] == 'locked'
    client.post(f'/api/rooms/{code}/reset', json={'host_token': token})
    assert buzz(client, code, alice)['result'] == 'won'


def test_only_the_host_can_reset_lock_remove_or_end(client):
    game = host(client)
    code = game['code']
    alice = player(client, code, 'Alice')
    for action, extra in (('reset', {}), ('lock', {}), ('end', {}), ('remove', {'player': alice['id']})):
        r = client.post(f'/api/rooms/{code}/{action}', json={'host_token': alice['token'], **extra})
        assert r.status_code == 409, action
        assert 'host' in r.get_json()['error']


def test_every_player_gets_a_different_sound(client):
    code = host(client)['code']
    sounds = [player(client, code, f'P{i}')['sound'] for i in range(len(rooms.SOUNDS))]
    assert sorted(sounds) == sorted(rooms.SOUND_IDS)
    # More players than sounds still get in.
    assert player(client, code, 'Extra')['sound'] in rooms.SOUND_IDS


def test_changing_sound_refuses_one_someone_else_has(client):
    code = host(client)['code']
    alice, bob = player(client, code, 'Alice'), player(client, code, 'Bob')
    r = client.post(f'/api/rooms/{code}/sound', json={'token': alice['token'], 'sound': bob['sound']})
    assert r.status_code == 409
    free = next(s for s in rooms.SOUND_IDS if s not in (alice['sound'], bob['sound']))
    r = client.post(f'/api/rooms/{code}/sound', json={'token': alice['token'], 'sound': free})
    assert r.status_code == 200
    mine = next(p for p in r.get_json()['state']['players'] if p['id'] == alice['id'])
    assert mine['sound'] == free


def test_names_are_required_and_unique(client):
    code = host(client)['code']
    assert join(client, code, '   ').status_code == 400
    player(client, code, 'Alice')
    assert join(client, code, 'alice').status_code == 400
    long = player(client, code, 'X' * 50)
    assert len(long['name']) == rooms.MAX_NAME_CHARS


def test_codes_are_forgiving_and_wrong_ones_are_limited(client):
    code = host(client)['code']
    assert join(client, f' {code.lower()} ', 'Alice').status_code == 201
    for _ in range(rooms.JOIN_FAILURES_ALLOWED):
        assert join(client, 'ZZZZZ', 'Bob').status_code == 404
    assert join(client, code, 'Bob').status_code == 429


def test_no_tokens_in_the_shared_state(client):
    game = host(client)
    alice = player(client, game['code'], 'Alice')
    text = json.dumps(buzzer_app.ROOMS.view(buzzer_app.ROOMS.get(game['code'])))
    assert alice['token'] not in text
    assert game['host_token'] not in text


def test_resume_knows_host_and_player(client):
    game = host(client)
    code = game['code']
    alice = player(client, code, 'Alice')
    r = client.post(f'/api/rooms/{code}/resume', json={'token': game['host_token']})
    assert r.get_json()['role'] == 'host'
    r = client.post(f'/api/rooms/{code}/resume', json={'token': alice['token']})
    assert r.get_json()['role'] == 'player' and r.get_json()['player']['id'] == alice['id']
    assert client.post(f'/api/rooms/{code}/resume', json={'token': 'nope'}).status_code == 404


def test_removed_player_cannot_buzz_and_winner_is_cleared(client):
    game = host(client)
    code, token = game['code'], game['host_token']
    alice = player(client, code, 'Alice')
    buzz(client, code, alice)
    r = client.post(f'/api/rooms/{code}/remove', json={'host_token': token, 'player': alice['id']})
    assert r.get_json()['state']['winner'] is None
    r = client.post(f'/api/rooms/{code}/buzz', json={'token': alice['token']})
    assert r.status_code == 409


def test_ended_game_is_gone(client):
    game = host(client)
    code = game['code']
    client.post(f'/api/rooms/{code}/end', json={'host_token': game['host_token']})
    assert join(client, code, 'Alice').status_code == 404


def test_rooms_expire_when_idle():
    now = [0.0]
    store = rooms.RoomStore(clock=lambda: now[0])
    room = store.create()
    now[0] += rooms.ROOM_TTL_SECONDS + 1
    assert store.get(room.code) is None
    assert room.ended


def test_event_stream_sends_state_then_changes(client):
    game = host(client)
    code = game['code']
    r = client.get(f'/api/rooms/{code}/events', buffered=False)
    assert r.mimetype == 'text/event-stream'
    chunks = iter(r.response)
    first = next(chunks)
    first = first.decode() if isinstance(first, bytes) else first
    assert first.startswith('retry: 1000\n')
    state = json.loads(re.search(r'data: (.*)\n\n', first).group(1))
    assert state['code'] == code and state['players'] == []

    player(client, code, 'Alice')
    second = next(chunks)
    second = second.decode() if isinstance(second, bytes) else second
    state = json.loads(second[len('data: '):])
    assert [p['name'] for p in state['players']] == ['Alice']
    r.close()


def test_every_sound_has_a_synth_and_a_colour():
    js = (HERE / 'static' / 'js' / 'sounds.js').read_text()
    block = js[js.index('var SOUNDS = {'):js.index('function play(')]
    synths = set(re.findall(r'^\s{8}(\w+): function', block, re.M))
    assert synths == set(rooms.SOUND_IDS)
    for _id, _name, colour in rooms.SOUNDS:
        assert re.fullmatch(r'#[0-9a-f]{6}', colour)
    assert len({c for _, _, c in rooms.SOUNDS}) == len(rooms.SOUNDS)
