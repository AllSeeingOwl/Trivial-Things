"""Krypton round: a timed run where each question contains the last answer."""
import csv
import sqlite3

import pytest

import sliding_rows_flashcards.sliding_rows_flashcards_app as sliding
from sliding_rows_flashcards.krypton import KryptonBank

ROWS = [
    ('1', 'Bird of peace?', 'A dove', '', ''),
    ('2', 'Dover cliffs colour?', 'White', 'Dove', ''),
    ('3', 'Whales or white fish?', 'Wight', 'white', ''),
    ('4', 'What do you do with a pen?', 'Write', 'Wh', 'Wight'),
]


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def client(tmp_path, monkeypatch, clock):
    path = tmp_path / 'k.csv'
    with open(path, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Set_ID', 'Order', 'Question', 'Answer', 'Link', 'Link_From'])
        for set_id in ('K1', 'K2'):
            for order, q, a, link, source in ROWS:
                w.writerow([set_id, order, q, a, link, source])
    db = str(tmp_path / 's.db')
    bank = KryptonBank(str(path), lambda: sqlite3.connect(db))
    sliding.ROOMS.__init__(sliding.SlidingRowsGame(bank=bank, now=clock))
    return sliding.app.test_client()


class Remote:
    def __init__(self, client):
        self.client = client
        body = client.post('/api/rooms').get_json()
        self.code, self.headers = body['code'], {'X-Host-Token': body['token']}

    def post(self, action, **data):
        return self.client.post(f'/api/rooms/{self.code}/actions',
                                json=dict(data, action=action), headers=self.headers)

    def act(self, action, **data):
        res = self.post(action, **data)
        assert res.status_code == 200, res.get_json()
        return res.get_json()['krypton']

    def tv(self):
        return self.client.get(f'/api/rooms/{self.code}').get_json()


@pytest.fixture
def remote(client):
    r = Remote(client)
    r.act('mode', mode='krypton')
    return r


def test_starts_in_the_themed_game_and_switches(client):
    r = Remote(client)
    assert r.tv()['mode'] == 'chains' and 'rows' in r.tv()
    r.act('mode', mode='krypton')
    assert r.tv()['mode'] == 'krypton' and 'rows' not in r.tv()
    assert r.tv()['krypton']['phase'] == 'ready'
    r.post('mode', mode='chains')
    assert r.tv()['mode'] == 'chains'


def test_answer_reaches_the_tv_only_after_marking(remote):
    host = remote.act('k_start', seconds=90)
    assert host['host']['answer'] == 'A dove'
    tv = remote.tv()['krypton']
    assert tv['question'] == ['Bird of peace?', '', ''] and tv['last'] is None
    assert 'host' not in tv and 'dove' not in str(tv)
    remote.act('k_mark', index=0, right=True)
    tv = remote.tv()['krypton']
    assert tv['last'] == {'answer': ['A ', 'dove', ''], 'right': True}
    assert tv['question'] == ['', 'Dove', 'r cliffs colour?']
    assert tv['score'] == 1 and tv['number'] == 2 and 'White' not in str(tv)


def test_wrong_scores_nothing_and_soundalikes_light_the_answer(remote):
    remote.act('k_start', seconds=60)
    remote.act('k_mark', index=0, right=False)
    remote.act('k_mark', index=1, right=True)
    k = remote.act('k_mark', index=2, right=True)
    assert k['score'] == 2
    assert k['last']['answer'] == ['', 'Wight', ''] and k['question'][1] == 'Wh'


def test_double_tap_counts_once(remote):
    remote.act('k_start', seconds=90)
    remote.act('k_mark', index=0, right=True)
    k = remote.act('k_mark', index=0, right=True)
    assert k['score'] == 1 and k['number'] == 2


def test_question_on_screen_can_be_marked_after_time_is_up(remote, clock):
    remote.act('k_start', seconds=60)
    clock.t += 75
    assert remote.tv()['krypton']['remaining'] == 0
    assert remote.tv()['krypton']['phase'] == 'playing'
    k = remote.act('k_mark', index=0, right=True)
    assert k['phase'] == 'done' and k['score'] == 1 and len(k['played']) == 1
    assert remote.post('k_mark', index=1, right=True).status_code == 400


def test_undo_reopens_a_finished_round_with_its_clock(remote, clock):
    remote.act('k_start', seconds=60)
    clock.t += 10
    for i in range(4):
        k = remote.act('k_mark', index=i, right=True)
    assert k['phase'] == 'done' and k['score'] == 4
    clock.t += 500
    k = remote.act('k_undo')
    assert k['phase'] == 'playing' and k['remaining'] == 50 and k['score'] == 3 and k['number'] == 4
    clock.t += 5
    assert remote.tv()['krypton']['remaining'] == 45


def test_pause_stops_the_clock_and_hides_the_question(remote, clock):
    remote.act('k_start', seconds=60)
    clock.t += 20
    k = remote.act('k_pause')
    clock.t += 100
    tv = remote.tv()['krypton']
    assert tv['paused'] and tv['remaining'] == 40 and tv['question'] is None
    assert k['host']['question']
    assert remote.post('k_mark', index=0, right=True).status_code == 400
    assert remote.act('k_resume')['remaining'] == 40


def test_ending_early_shows_only_marked_questions(remote):
    remote.act('k_start', seconds=90)
    remote.act('k_mark', index=0, right=True)
    k = remote.act('k_end')
    assert k['phase'] == 'done' and len(k['played']) == 1
    assert 'White' not in str(remote.tv())
    assert remote.act('k_undo')['number'] == 2  # an accidental End round


def test_sets_are_used_once_then_reset(remote):
    seen = {'total': 2, 'remaining': 2}
    assert remote.tv()['krypton']['stats'] == seen
    for _ in range(2):
        remote.act('k_start', seconds=90)
        remote.act('k_end')
        remote.act('k_new')
    assert remote.tv()['krypton']['stats']['remaining'] == 0
    assert remote.post('k_start', seconds=90).status_code == 400
    assert remote.act('k_reset')['stats']['remaining'] == 2
    remote.act('k_start', seconds=90)


def test_cannot_leave_or_restart_mid_round(remote):
    remote.act('k_start', seconds=90)
    for action, data in [('mode', {'mode': 'chains'}), ('k_start', {'seconds': 90}), ('k_new', {}), ('k_reset', {})]:
        assert remote.post(action, **data).status_code == 400


@pytest.mark.parametrize('action,data', [
    ('k_start', {'seconds': 5}), ('k_start', {'seconds': '90'}), ('k_start', {'seconds': [90]}), ('k_start', {}),
    ('k_undo', {}), ('k_pause', {}), ('k_resume', {}), ('k_end', {}), ('k_mark', {'index': 0, 'right': True}),
    ('mode', {'mode': 'x'}), ('mode', {'mode': []}), ('k_fly', {}),
])
def test_bad_actions_are_refused(remote, action, data):
    assert remote.post(action, **data).status_code == 400


def test_mark_needs_a_real_verdict(remote):
    remote.act('k_start', seconds=90)
    for data in ({'index': 0}, {'index': 0, 'right': 'yes'}, {'index': '0', 'right': True}, {'index': True, 'right': True}):
        assert remote.post('k_mark', **data).status_code == 400


def test_themed_reset_leaves_krypton_sets_used(remote, monkeypatch):
    remote.act('k_start', seconds=90)
    remote.act('k_end')
    remote.post('mode', mode='chains')
    monkeypatch.setattr(sliding, 'reset_all_chains', lambda: None)
    remote.post('reset')
    assert remote.act('mode', mode='krypton')['stats']['remaining'] == 1


def test_krypton_page(client):
    page = client.get('/krypton')
    assert page.status_code == 200
    text = page.get_data(as_text=True)
    assert text.index('js/krypton-view.js') < text.index('js/krypton-board.js')
    assert ' style=' not in text and 'onclick' not in text
    assert 'href="/krypton"' in client.get('/').get_data(as_text=True)
