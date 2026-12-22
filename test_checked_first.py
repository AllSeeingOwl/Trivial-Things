"""Double-checked questions are asked first, and skipping never gets stuck on them."""
import csv
import random
import sqlite3
from pathlib import Path

import pytest

import mcq_flashcards.mcq_flashcards_app as mcq
import sliding_rows_flashcards.sliding_rows_flashcards_app as sliding
import trivia_flashcards.trivia_flashcards_app as trivia
import trivia_maze.game as maze
from sliding_rows_flashcards.krypton import KryptonBank

ROOT = Path(__file__).resolve().parent


def item(n):
    return {'id': str(n), 'question': f'Q{n}', 'answer': f'A{n}', 'used': False,
            'choices': [f'A{n}', 'x', 'y', 'z']}


CLEAN = {('Q3', 'A3'), ('Q7', 'A7')}


def use_clean(monkeypatch, app):
    # The apps' folders are all on the test path, so patch the list this app really uses.
    monkeypatch.setitem(app.checked_first.__globals__, 'CHECKED', CLEAN)


@pytest.mark.parametrize('app, game', [(trivia, 'TriviaGame'), (mcq, 'McqGame')])
def test_flashcards(app, game, monkeypatch):
    questions = {str(n): item(n) for n in range(20)}
    use_clean(monkeypatch, app)
    monkeypatch.setattr(app, 'load_questions', lambda: questions)
    monkeypatch.setattr(app, 'update_used_status', lambda i, used: questions[i].update(used=used))
    client = app.app.test_client()
    for _ in range(5):   # opening the page starts again with the checked ones
        client.get('/')
        got = [client.get('/api/question').get_json()['id'] for _ in range(40)]
        assert set(got[:2]) == {'3', '7'}
        assert len(set(got)) > 2   # skipping moves on to the others

        rules = getattr(app, game)()
        state = rules.new_state()
        got = [state['qid']]
        for _ in range(40):
            rules.act(state, 'skip', {})
            got.append(state['qid'])
        assert set(got[:2]) == {'3', '7'} and len(set(got)) > 2

    state = rules.new_state()
    rules.act(state, 'eliminate', {})
    assert state['qid'] in ('3', '7')
    rules.act(state, 'eliminate', {})
    assert state['qid'] not in ('3', '7')


def test_sliding_rows_wants_every_question_checked(monkeypatch):
    def chain(cid, *ns):
        return {'chain_id': cid, 'used': False, 'questions': [dict(item(n), order=n) for n in ns]}
    chains = {c['chain_id']: c for c in (chain('part', 3, 4), chain('all', 3, 7), chain('none', 1, 2))}
    use_clean(monkeypatch, sliding)
    monkeypatch.setattr(sliding, 'load_chains', lambda: chains)
    client = sliding.app.test_client()
    for _ in range(10):
        client.get('/')
        assert client.get('/api/get_chain').get_json()['chain_id'] == 'all'
        assert client.get('/api/get_chain').status_code == 200
    seen = {client.get('/api/get_chain').get_json()['chain_id'] for _ in range(40)}
    assert seen == {'part', 'all', 'none'}


def test_krypton_sets(monkeypatch, tmp_path):
    path = tmp_path / 'k.csv'
    with open(path, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Set_ID', 'Order', 'Question', 'Answer', 'Link', 'Link_From'])
        for set_id, ns in (('K1', (1, 3)), ('K2', (3, 7)), ('K3', (4, 5))):
            for order, n in enumerate(ns, 1):
                w.writerow([set_id, order, f'Q{n}', f'A{n}', '' if order == 1 else 'Q', ''])
    use_clean(monkeypatch, sliding)
    bank = KryptonBank(str(path), lambda: sqlite3.connect(tmp_path / 's.db'))
    for _ in range(10):
        assert [bank.take(), bool(bank.take()), bool(bank.take()), bank.take()] == ['K2', True, True, None]
        bank.reset()


def test_trivia_maze_does_not_repeat_them_every_game(monkeypatch):
    use_clean(monkeypatch, maze)
    game = maze.MazeGame({'mcq': [item(n) for n in range(200)], 'open': []}, rng=random.Random(1))

    def first_two():
        s = game.new_state()
        game.act(s, 'start', {'teams': ['A', 'B'], 'minutes': 15, 'bank': 'mcq'})
        for _ in range(2):
            game.act(s, 'choose_door', {'to': game.host_view(s)['options'][0]['to']})
            wrong = (game.host_view(s)['question']['correct'] + 1) % 4
            game.act(s, 'pick', {'choice': wrong})
            game.act(s, 'reveal', {})
            game.act(s, 'next_turn', {})
        return set(s['used']['mcq'])
    assert first_two() == {'3', '7'}
    assert not first_two() & {'3', '7'}


@pytest.mark.parametrize('name', ['trivia_flashcards/Questions & All That.csv', 'mcq_flashcards/MCQ Questions.csv'])
def test_the_real_list_matches_the_real_banks(name):
    checked = trivia.checked_first.__globals__['CHECKED']
    with open(ROOT / name, newline='', encoding='utf-8') as f:
        pairs = {(r[c].strip(), r[c + 1].strip()) for r in csv.reader(f) for c in (0, 3) if len(r) > c + 1}
    assert len(pairs & checked) > 20
