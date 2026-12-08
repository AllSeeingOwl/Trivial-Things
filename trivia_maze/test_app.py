"""Trivia Maze over HTTP: the phone drives the game, the TV only ever sees the safe view."""
import random
import re

import pytest

import trivia_maze.trivia_maze_app as tm
from trivia_maze.game import MazeGame


def _banks():
    mcq = [{'id': f'mcq:{i}', 'question': f'MCQ question {i}?',
            'answer': f'SECRET-ANSWER-{i}',
            'choices': [f'SECRET-ANSWER-{i}', f'wrong-{i}-a', f'wrong-{i}-b', f'wrong-{i}-c']}
           for i in range(50)]
    opn = [{'id': f'open:{i}_A', 'question': f'Open question {i}?',
            'answer': f'SECRET-OPEN-ANSWER-{i}'} for i in range(50)]
    return {'mcq': mcq, 'open': opn}


@pytest.fixture
def client():
    tm.ROOMS.__init__(MazeGame(_banks(), rng=random.Random(0)))
    return tm.app.test_client()


def start(client):
    body = client.post('/api/rooms').get_json()
    return body['code'], {'X-Host-Token': body['token']}, body['state']


def act(client, code, host, **data):
    return client.post(f'/api/rooms/{code}/actions', json=data, headers=host)


def tv(client, code):
    return client.get(f'/api/rooms/{code}')


def test_tv_never_gets_answer_over_http(client):
    code, host, state = start(client)
    assert act(client, code, host, action='start', teams=['A', 'B'], minutes=15,
               bank='mcq').status_code == 200
    assert act(client, code, host, action='switch_bank', bank='open').status_code == 200
    opts = client.get(f'/api/rooms/{code}/host', headers=host).get_json()['options']
    door = act(client, code, host, action='choose_door', to=opts[0]['to'])
    assert door.status_code == 200
    phone = door.get_json()
    assert phone['question']['answer'].encode() not in client.get(f'/api/rooms/{code}').data


def test_tv_json_has_no_correct_or_judged_after_pick(client):
    code, host, _ = start(client)
    assert act(client, code, host, action='start', teams=['A', 'B'], minutes=15,
               bank='mcq').status_code == 200
    opts = client.get(f'/api/rooms/{code}/host', headers=host).get_json()['options']
    door = act(client, code, host, action='choose_door', to=opts[0]['to'])
    assert door.status_code == 200
    phone = door.get_json()
    assert phone['question']['correct'] is not None
    assert act(client, code, host, action='pick', choice=0).status_code == 200
    shown = tv(client, code).get_json()
    assert shown['question']['picked'] == 0
    assert 'correct' not in shown['question'] and 'judged' not in shown['question']
    assert 'answer' not in shown['question'] and 'right' not in shown['question']


def test_only_the_host_phone_can_act(client):
    code, host, _ = start(client)
    wrong = {'X-Host-Token': 'nope'}
    assert act(client, code, wrong, action='start', teams=['A', 'B'], minutes=15, bank='mcq').status_code == 403
    assert client.post(f'/api/rooms/{code}/actions',
                       json={'action': 'start'}).status_code == 403
    assert client.get(f'/api/rooms/{code}/host', headers=wrong).status_code == 403


def test_setup_shows_bank_sizes_to_phone(client):
    code, host, state = start(client)
    assert state['phase'] == 'setup'
    assert state['banks']['mcq']['total'] == 50
    assert state['needed']['15'] == 30
    assert tv(client, code).get_json()['phase'] == 'setup'


@pytest.mark.parametrize('path', ['/', '/host'])
def test_pages_have_no_inline_code_and_only_local_assets(client, path):
    resp = client.get(path)
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    csp = resp.headers.get('Content-Security-Policy', '')
    assert "'unsafe-inline'" not in csp and "default-src 'self'" in csp
    assert resp.headers['X-Content-Type-Options'] == 'nosniff'
    assert not re.search(r'\son[a-z]+\s*=', html), "inline event handler found"
    assert not re.search(r'\sstyle\s*=', html), "inline style attribute found"
    assert not re.search(r'<script>(?!\s*</script>)', html), "inline script found"
    for ref in re.findall(r'(?:src|href)="(/static/[^"]+)"', html):
        assert client.get(ref).status_code == 200, ref


def test_index_has_tv_shell(client):
    html = client.get('/').get_data(as_text=True)
    assert 'id="remote-view"' in html and 'remote-follow.js' in html
