import json
import random

import pytest

from game import TEAM_COLOURS, MazeGame
from maze import distances, neighbours
from remote import RoomError


def _banks():
    mcq = [{'id': f'mcq:{i}', 'question': f'MCQ question {i}?',
            'answer': f'SECRET-ANSWER-{i}',
            'choices': [f'SECRET-ANSWER-{i}', f'wrong-{i}-a', f'wrong-{i}-b', f'wrong-{i}-c']}
           for i in range(50)]
    opn = [{'id': f'open:{i}_A', 'question': f'Open question {i}?',
            'answer': f'SECRET-OPEN-ANSWER-{i}'} for i in range(50)]
    return {'mcq': mcq, 'open': opn}


@pytest.fixture
def game():
    return MazeGame(_banks(), rng=random.Random(0))


def _start(game, teams=('Owls', 'Foxes'), bank='mcq', minutes=15):
    s = game.new_state()
    game.act(s, 'start', {'teams': list(teams), 'minutes': minutes, 'bank': bank})
    return s


@pytest.fixture
def started(game):
    return _start(game)


@pytest.fixture
def started_open(game):
    return _start(game, bank='open')


def play(game, state, action, **data):
    game.act(state, action, data)


def answer_right(game, s):
    """Choose the current team's first door and answer it right (mcq)."""
    to = game.host_view(s)['options'][0]['to']
    play(game, s, 'choose_door', to=to)
    play(game, s, 'pick', choice=game.host_view(s)['question']['correct'])
    play(game, s, 'reveal')
    return to


def answer_wrong(game, s):
    to = game.host_view(s)['options'][0]['to']
    play(game, s, 'choose_door', to=to)
    q = game.host_view(s)['question']
    play(game, s, 'pick', choice=(q['correct'] + 1) % len(q['choices']))
    play(game, s, 'reveal')
    return to


# --- setup -------------------------------------------------------------------------------

def test_start_validates_teams(game):
    s = game.new_state()
    for teams in ([], ['A'], ['A', ' '], ['A', 'a'], [str(i) for i in range(9)]):
        with pytest.raises(RoomError):
            game.act(s, 'start', {'teams': teams, 'minutes': 15, 'bank': 'mcq'})
    with pytest.raises(RoomError):
        game.act(s, 'start', {'teams': ['A', 'B'], 'minutes': 20, 'bank': 'mcq'})
    game.act(s, 'start', {'teams': ['  Owls ', 'x' * 40], 'minutes': 15, 'bank': 'mcq'})
    v = game.display_view(s)
    assert [t['name'] for t in v['teams']] == ['Owls', 'x' * 24]
    assert v['size'] == 5 and all(t['cell'] == 0 for t in v['teams'])


def test_start_sets_up_the_game(game):
    s = _start(game, teams=[f'T{i}' for i in range(8)], minutes=30, bank='open')
    assert s['phase'] == 'playing' and s['turn'] == 0 and s['bank'] == 'open'
    assert [t['colour'] for t in s['teams']] == TEAM_COLOURS
    assert s['maze']['size'] == 6 and s['visited'] == [0]
    assert s['question'] is None and s['winner'] is None
    assert s['used'] == {'mcq': [], 'open': []}


@pytest.mark.parametrize('data', [
    None, 'x', {},
    {'teams': 'AB', 'minutes': 15, 'bank': 'mcq'},
    {'teams': ['A', 2], 'minutes': 15, 'bank': 'mcq'},
    {'teams': ['A', 'B'], 'minutes': '15', 'bank': 'mcq'},
    {'teams': ['A', 'B'], 'minutes': True, 'bank': 'mcq'},
    {'teams': ['A', 'B'], 'minutes': 15.0, 'bank': 'mcq'},
    {'teams': ['A', 'B'], 'minutes': 15, 'bank': 'pictures'},
    {'teams': ['A', 'B'], 'minutes': 15, 'bank': ['mcq']},
])
def test_start_rejects_bad_data(game, data):
    s = game.new_state()
    with pytest.raises(RoomError):
        game.act(s, 'start', data)
    assert s['phase'] == 'setup'


def test_start_refuses_empty_bank():
    g = MazeGame({'mcq': _banks()['mcq'], 'open': []}, rng=random.Random(0))
    s = g.new_state()
    with pytest.raises(RoomError):
        g.act(s, 'start', {'teams': ['A', 'B'], 'minutes': 15, 'bank': 'open'})
    g.act(s, 'start', {'teams': ['A', 'B'], 'minutes': 15, 'bank': 'mcq'})
    assert s['phase'] == 'playing'


def test_start_only_in_setup(game, started):
    with pytest.raises(RoomError):
        play(game, started, 'start', teams=['A', 'B'], minutes=15, bank='mcq')


def test_setup_views_have_every_key(game):
    s = game.new_state()
    tv = game.display_view(s)
    assert tv['phase'] == 'setup'
    assert set(tv) == {'phase', 'size', 'start', 'exit', 'cells', 'doors', 'teams', 'turn',
                       'winner', 'standings', 'question'}
    assert tv['cells'] == [] and tv['doors'] == [] and tv['teams'] == []
    assert tv['question'] is None and tv['size'] is None
    host = game.host_view(s)
    assert host['options'] == [] and host['clock'] is None and host['can_undo'] is False
    assert host['needed'] == {'15': 30, '30': 60, '60': 120}
    assert host['banks'] == {'mcq': {'label': 'Multiple choice', 'total': 50, 'left': 50},
                             'open': {'label': 'Open answer', 'total': 50, 'left': 50}}
    json.dumps(tv), json.dumps(host)


def test_unknown_action(game, started):
    with pytest.raises(RoomError, match='Unknown action.'):
        play(game, started, 'teleport')
    with pytest.raises(RoomError):
        game.act(started, None, {})


# --- turns -------------------------------------------------------------------------------

def test_right_answer_moves_team_wrong_does_not(game, started):   # started: 2 teams, mcq
    s = started
    to = game.host_view(s)['options'][0]['to']
    game.act(s, 'choose_door', {'to': to})
    q = game.host_view(s)['question']
    game.act(s, 'pick', {'choice': q['correct']}); game.act(s, 'reveal', {})
    assert s['teams'][0]['cell'] == to and to in game.display_view(s)['cells']
    game.act(s, 'next_turn', {})
    to2 = game.host_view(s)['options'][0]['to']
    game.act(s, 'choose_door', {'to': to2})
    q = game.host_view(s)['question']
    game.act(s, 'pick', {'choice': (q['correct'] + 1) % len(q['choices'])}); game.act(s, 'reveal', {})
    assert s['teams'][1]['cell'] == 0 and game.display_view(s)['question']['right'] is False


def test_wrong_answer_leaves_door_open_for_later(game, started):
    s = started
    to = answer_wrong(game, s)
    play(game, s, 'next_turn')
    answer_wrong(game, s)
    play(game, s, 'next_turn')
    # team 0 can try the same door again
    assert to in [o['to'] for o in game.host_view(s)['options']]
    play(game, s, 'choose_door', to=to)
    assert s['question']['door'] == [0, to]


def test_mcq_question_shape(game, started):
    s = started
    to = game.host_view(s)['options'][0]['to']
    play(game, s, 'choose_door', to=to)
    q = s['question']
    assert q['bank'] == 'mcq' and q['door'] == [0, to] and q['revealed'] is False
    assert q['picked'] is None and q['judged'] is None and q['right'] is None
    assert len(q['choices']) == 4 and s['used']['mcq'] == [q['id']]
    host = game.host_view(s)['question']
    assert q['choices'][host['correct']] == host['answer']
    assert game.host_view(s)['options'] == []
    assert game.host_view(s)['banks']['mcq']['left'] == 49


def test_mcq_choices_are_shuffled(game):
    s = _start(game)
    positions = set()
    for _ in range(20):
        to = game.host_view(s)['options'][0]['to']
        play(game, s, 'choose_door', to=to)
        positions.add(game.host_view(s)['question']['correct'])
        play(game, s, 'pick', choice=0)
        play(game, s, 'reveal')
        play(game, s, 'next_turn')
        if s['phase'] != 'playing':
            break
    assert len(positions) > 1


def test_pick_validation(game, started, started_open):
    s = started
    with pytest.raises(RoomError):
        play(game, s, 'pick', choice=0)                      # no question yet
    play(game, s, 'choose_door', to=game.host_view(s)['options'][0]['to'])
    for bad in (4, -1, True, 1.0, '1'):
        with pytest.raises(RoomError):
            play(game, s, 'pick', choice=bad)
    with pytest.raises(RoomError):
        game.act(s, 'pick', {})
    play(game, s, 'pick', choice=2)
    assert s['question']['picked'] == 2
    play(game, s, 'pick', choice=None)
    assert s['question']['picked'] is None
    with pytest.raises(RoomError):
        play(game, s, 'reveal')                              # nothing picked
    with pytest.raises(RoomError):
        play(game, s, 'judge', right=True)                   # judge is for open answer
    play(game, s, 'pick', choice=1)
    play(game, s, 'reveal')
    with pytest.raises(RoomError):
        play(game, s, 'pick', choice=0)                      # after reveal


def test_open_answer_uses_judge(game, started_open):   # judge right → moves; pick refused
    s = started_open
    to = game.host_view(s)['options'][0]['to']
    play(game, s, 'choose_door', to=to)
    assert s['question']['choices'] is None and s['question']['bank'] == 'open'
    assert game.host_view(s)['question']['correct'] is None
    with pytest.raises(RoomError):
        play(game, s, 'pick', choice=0)
    with pytest.raises(RoomError):
        play(game, s, 'reveal')                              # not judged yet
    for bad in (None, 1, 'yes'):
        with pytest.raises(RoomError):
            play(game, s, 'judge', right=bad)
    play(game, s, 'judge', right=False)
    play(game, s, 'judge', right=True)                       # can change their mind
    assert game.host_view(s)['question']['judged'] is True
    play(game, s, 'reveal')
    assert s['teams'][0]['cell'] == to and to in s['visited']
    assert game.display_view(s)['question']['right'] is True
    with pytest.raises(RoomError):
        play(game, s, 'judge', right=False)                  # after reveal
    play(game, s, 'next_turn')
    to2 = game.host_view(s)['options'][0]['to']
    play(game, s, 'choose_door', to=to2)
    play(game, s, 'judge', right=False)
    play(game, s, 'reveal')
    assert s['teams'][1]['cell'] == 0 and s['question']['right'] is False


def test_choose_door_must_be_a_real_door(game, started):   # non-neighbour, second door while one open → RoomError
    s = started
    near = neighbours(s['maze'], 0)
    far = next(c for c in range(25) if c not in near)
    for bad in (far, 99, -1, '1', True, None, near[0] + 0.0):
        with pytest.raises(RoomError):
            play(game, s, 'choose_door', to=bad)
    with pytest.raises(RoomError):
        game.act(s, 'choose_door', {})
    assert s['question'] is None and s['used']['mcq'] == []
    play(game, s, 'choose_door', to=near[0])
    with pytest.raises(RoomError):
        play(game, s, 'choose_door', to=near[0])             # a question is already open
    assert len(s['used']['mcq']) == 1


def test_choose_door_refused_outside_play(game):
    s = game.new_state()
    with pytest.raises(RoomError):
        play(game, s, 'choose_door', to=1)


def test_reveal_twice_is_refused(game, started):
    s = started
    with pytest.raises(RoomError):
        play(game, s, 'reveal')                              # no question
    answer_right(game, s)
    with pytest.raises(RoomError):
        play(game, s, 'reveal')
    assert s['question']['revealed'] is True


def test_next_turn_needs_revealed_question(game, started):
    s = started
    with pytest.raises(RoomError):
        play(game, s, 'next_turn')                           # no question
    play(game, s, 'choose_door', to=game.host_view(s)['options'][0]['to'])
    play(game, s, 'pick', choice=0)
    with pytest.raises(RoomError):
        play(game, s, 'next_turn')                           # not revealed
    assert s['turn'] == 0
    play(game, s, 'reveal')
    play(game, s, 'next_turn')
    assert s['turn'] == 1 and s['question'] is None


def test_turns_rotate_and_wrap(game):             # three teams: 0 → 1 → 2 → 0
    s = _start(game, teams=['A', 'B', 'C'])
    seen = [s['turn']]
    for _ in range(3):
        answer_wrong(game, s)
        play(game, s, 'next_turn')
        seen.append(s['turn'])
    assert seen == [0, 1, 2, 0]
    assert game.display_view(s)['turn'] == 0


def test_options_list_doors_with_directions(game, started):
    s = started
    opts = game.host_view(s)['options']
    assert [o['to'] for o in opts] == neighbours(s['maze'], 0)
    for o in opts:
        assert o['direction'] == {1: 'east', 5: 'south'}[o['to']]
    assert game.display_view(s).get('options') is None


def test_reaching_exit_wins(game, started):                # put team 0 next to the exit, answer right → phase 'over', winner 0
    s = started
    ex = s['maze']['exit']
    s['teams'][0]['cell'] = neighbours(s['maze'], ex)[0]
    play(game, s, 'choose_door', to=ex)
    play(game, s, 'pick', choice=game.host_view(s)['question']['correct'])
    play(game, s, 'reveal')
    assert s['phase'] == 'over' and s['winner'] == 0
    assert game.display_view(s)['winner'] == 0 and ex in s['visited']
    assert game.host_view(s)['options'] == []
    with pytest.raises(RoomError):
        play(game, s, 'next_turn')
    with pytest.raises(RoomError):
        play(game, s, 'choose_door', to=neighbours(s['maze'], 0)[0])


def test_no_question_repeats_in_a_game(game, started):     # 40 turns, all ids in used are unique
    s = started
    for _ in range(40):
        answer_wrong(game, s)
        play(game, s, 'next_turn')
    assert len(s['used']['mcq']) == 40 and len(set(s['used']['mcq'])) == 40


def test_new_game_resets(game, started):
    answer_right(game, started)
    play(game, started, 'new_game')
    assert started == game.new_state()


# --- what the TV may see -----------------------------------------------------------------

def test_display_view_never_leaks_answer(game, started, started_open):
    """Walk both kinds of game through choose → pick/judge, and check the TV's view each step.
    In mcq the answer text is one of the choices, so check keys there; in open answer the
    answer text itself must be absent."""
    for s, mark in ((started, ('pick', {'choice': 0})), (started_open, ('judge', {'right': True}))):
        hidden = set(range(25)) - set(game.display_view(s)['cells'])
        game.act(s, 'choose_door', {'to': game.host_view(s)['options'][0]['to']})
        answer = game.host_view(s)['question']['answer']

        def check():
            tv = game.display_view(s)
            assert set(tv['question']) == {'text', 'choices', 'picked', 'door', 'revealed'}
            if s is started_open:
                assert answer not in json.dumps(tv)

        check()              # door chosen
        game.act(s, *mark)   # team's pick marked, or quizmaster's judgement made
        check()
        shown = game.display_view(s)
        assert all(a in shown['cells'] or b in shown['cells'] for a, b in shown['doors'])
        assert not hidden & set(shown['cells'])   # nothing hidden became visible before reveal


def test_display_view_hides_judgement_and_unvisited_maze(game, started, started_open):
    s = started_open
    play(game, s, 'choose_door', to=game.host_view(s)['options'][0]['to'])
    play(game, s, 'judge', right=True)
    tv = json.dumps(game.display_view(s))
    assert 'judged' not in tv and 'correct' not in tv and '"right"' not in tv
    shown = game.display_view(s)
    assert set(shown['cells']) == {0, 24}
    assert len(shown['doors']) < len(s['maze']['doors'])
    assert game.host_view(s)['cells'] == list(range(25))
    assert game.host_view(s)['doors'] == s['maze']['doors']
    # the TV view is built from an allow-list: stray state never shows up
    s['secret_note'] = 'SECRET-NOTE'
    s['question']['secret'] = 'SECRET-NOTE'
    assert 'SECRET-NOTE' not in json.dumps(game.display_view(s))


def test_display_view_after_reveal_shows_answer(game, started):
    s = started
    answer_right(game, s)
    q = game.display_view(s)['question']
    assert set(q) == {'text', 'choices', 'picked', 'door', 'revealed', 'answer', 'right'}
    assert q['revealed'] is True and q['right'] is True
    assert q['answer'] == q['choices'][q['picked']]
    tv = game.display_view(s)
    assert set(tv['teams'][0]) == {'name', 'colour', 'cell'}


def test_host_view_keys(game, started):
    s = started
    play(game, s, 'choose_door', to=game.host_view(s)['options'][0]['to'])
    host = game.host_view(s)
    assert set(host['question']) >= {'text', 'choices', 'picked', 'door', 'revealed',
                                      'answer', 'correct', 'judged'}
    assert host['clock'] == {'remaining': 900, 'paused': False, 'time_up': False}
    assert host['can_undo'] is True
    json.dumps(host)


# --- clock, undo, standings, running out -------------------------------------------------

@pytest.fixture
def t():
    return [1000.0]


@pytest.fixture
def game_t(t):
    return MazeGame(_banks(), now=lambda: t[0], rng=random.Random(0))


def _remaining(g, s):
    return g.host_view(s)['clock']['remaining']


def test_clock_counts_down_and_flags_time_up(game_t, t):
    s = _start(game_t)
    assert s['clock'] == {'duration': 900, 'started': 1000.0, 'banked': 0}
    t[0] += 60
    assert _remaining(game_t, s) == 840
    assert game_t.host_view(s)['clock'] == {'remaining': 840, 'paused': False, 'time_up': False}
    t[0] += 900
    assert game_t.host_view(s)['clock'] == {'remaining': 0, 'paused': False, 'time_up': True}


def test_clock_pause_resume(game_t, t):
    s = _start(game_t)
    t[0] += 60
    play(game_t, s, 'pause')
    t[0] += 500
    assert _remaining(game_t, s) == 840 and game_t.host_view(s)['clock']['paused'] is True
    with pytest.raises(RoomError):
        play(game_t, s, 'pause')
    play(game_t, s, 'resume')
    with pytest.raises(RoomError):
        play(game_t, s, 'resume')
    t[0] += 40
    assert _remaining(game_t, s) == 800


def test_pause_resume_only_while_playing(game):
    s = game.new_state()
    for a in ('pause', 'resume', 'end_game', 'undo', 'switch_bank'):
        with pytest.raises(RoomError):
            play(game, s, a, bank='open')


def test_undo_restores_one_step(game, started):
    s = started
    before = game.host_view(s)['banks']['mcq']['left']
    play(game, s, 'choose_door', to=game.host_view(s)['options'][0]['to'])
    assert game.host_view(s)['can_undo'] is True
    play(game, s, 'undo')
    assert s['question'] is None and s['turn'] == 0
    # the question was already on the TV, so it stays used
    assert len(s['used']['mcq']) == 1 and game.host_view(s)['banks']['mcq']['left'] == before - 1
    assert game.host_view(s)['can_undo'] is False
    with pytest.raises(RoomError):
        play(game, s, 'undo')


def test_undo_keeps_the_clock(game_t, t):
    s = _start(game_t)
    play(game_t, s, 'choose_door', to=game_t.host_view(s)['options'][0]['to'])
    t[0] += 100
    play(game_t, s, 'undo')
    assert _remaining(game_t, s) == 800


def test_undo_after_win_restores_play(game, started):
    s = started
    ex = s['maze']['exit']
    near = neighbours(s['maze'], ex)[0]
    s['teams'][0]['cell'] = near
    play(game, s, 'choose_door', to=ex)
    play(game, s, 'pick', choice=game.host_view(s)['question']['correct'])
    play(game, s, 'reveal')
    assert s['phase'] == 'over'
    play(game, s, 'undo')
    assert s['phase'] == 'playing' and s['winner'] is None
    assert s['teams'][0]['cell'] == near and ex not in s['visited']
    q = game.host_view(s)['question']
    assert q['revealed'] is False and q['picked'] == q['correct']
    assert game.display_view(s)['standings'] is None


@pytest.mark.parametrize('action,data', [('switch_bank', {'bank': 'open'})])
def test_non_undoable_actions_clear_undo(game, action, data):
    s = _start(game)
    answer_wrong(game, s)
    assert game.host_view(s)['can_undo'] is True
    if action == 'switch_bank':
        play(game, s, 'next_turn')
        assert s['undo']
    play(game, s, action, **data)
    assert s['undo'] == [] and game.host_view(s)['can_undo'] is False
    with pytest.raises(RoomError):
        play(game, s, 'undo')


@pytest.mark.parametrize('action', ['pause', 'resume'])
def test_pause_and_resume_keep_undo(game, action):
    s = _start(game)
    if action == 'resume':
        play(game, s, 'pause')
    answer_wrong(game, s)
    play(game, s, action)
    assert game.host_view(s)['can_undo'] is True


def test_reveal_pause_undo_restores_the_question(game, started):
    s = started
    play(game, s, 'choose_door', to=game.host_view(s)['options'][0]['to'])
    q = game.host_view(s)['question']
    play(game, s, 'pick', choice=(q['correct'] + 1) % len(q['choices']))
    play(game, s, 'reveal')
    play(game, s, 'pause')
    play(game, s, 'undo')
    q = game.host_view(s)['question']
    assert q['revealed'] is False and q['picked'] is not None
    assert game.host_view(s)['clock']['paused'] is True


def test_end_game_can_be_undone(game, started):
    s = started
    play(game, s, 'choose_door', to=game.host_view(s)['options'][0]['to'])
    play(game, s, 'end_game')
    assert s['phase'] == 'over' and game.display_view(s)['question'] is None
    play(game, s, 'undo')
    assert s['phase'] == 'playing' and s['question'] is not None


def test_failed_action_keeps_undo(game, started):
    s = started
    play(game, s, 'choose_door', to=game.host_view(s)['options'][0]['to'])
    with pytest.raises(RoomError):
        play(game, s, 'next_turn')
    assert game.host_view(s)['can_undo'] is True


def test_new_game_clears_clock_and_undo(game, started):
    answer_right(game, started)
    play(game, started, 'new_game')
    assert started['clock'] is None and started['undo'] == []


def _team_distances(game, s, doors):
    d = distances(s['maze'], s['maze']['exit'])
    by = {}
    for cell, n in d.items():
        by.setdefault(n, cell)
    for team, n in zip(s['teams'], doors):
        team['cell'] = by[n]


def test_end_game_and_standings(game):
    s = _start(game, teams=['A', 'B', 'C', 'D'])
    _team_distances(game, s, [3, 1, 1, 5])
    assert game.display_view(s)['standings'] is None and game.host_view(s)['standings'] is None
    play(game, s, 'end_game')
    assert s['phase'] == 'over' and s['winner'] is None
    for view in (game.display_view(s), game.host_view(s)):
        st = view['standings']
        assert [r['place'] for r in st] == [1, 1, 3, 4]
        assert [r['doors_left'] for r in st] == [1, 1, 3, 5]
        assert [r['name'] for r in st] == ['B', 'C', 'A', 'D']
        assert not any(r['escaped'] for r in st)
        assert set(st[0]) == {'name', 'colour', 'place', 'doors_left', 'escaped'}
    json.dumps(game.display_view(s))
    with pytest.raises(RoomError):
        play(game, s, 'end_game')
    with pytest.raises(RoomError):
        play(game, s, 'pause')


def test_winner_heads_standings(game, started):
    s = started
    s['teams'][1]['cell'] = neighbours(s['maze'], s['maze']['exit'])[0]
    s['turn'] = 1
    ex = s['maze']['exit']
    play(game, s, 'choose_door', to=ex)
    play(game, s, 'pick', choice=game.host_view(s)['question']['correct'])
    play(game, s, 'reveal')
    st = game.display_view(s)['standings']
    assert st[0]['name'] == 'Foxes' and st[0]['escaped'] is True
    assert st[0]['doors_left'] == 0 and st[0]['place'] == 1
    assert st[1]['name'] == 'Owls' and st[1]['escaped'] is False and st[1]['place'] == 2
    assert st[1]['doors_left'] == distances(s['maze'], ex)[0]


def _small(mcq, opn):
    return MazeGame({'mcq': _banks()['mcq'][:mcq], 'open': _banks()['open'][:opn]},
                    rng=random.Random(0))


def _burn(g, s, n):
    for _ in range(n):
        answer_wrong(g, s)
        play(g, s, 'next_turn')


def test_bank_runs_out_offers_switch():
    g = _small(2, 50)
    s = _start(g)
    _burn(g, s, 2)
    to = g.host_view(s)['options'][0]['to']
    with pytest.raises(RoomError, match='Open answer') as e:
        play(g, s, 'choose_door', to=to)
    assert str(e.value) == ('The Multiple choice questions have run out. '
                            'Switch to Open answer to keep going.')
    assert s['question'] is None
    with pytest.raises(RoomError):
        play(g, s, 'switch_bank', bank='mcq')              # already on it
    play(g, s, 'switch_bank', bank='open')
    play(g, s, 'choose_door', to=to)
    assert s['question']['bank'] == 'open'
    with pytest.raises(RoomError):
        play(g, s, 'switch_bank', bank='mcq')              # question open


def test_switch_bank_validation(game, started):
    for bad in (None, 1, ['open'], 'pictures', {}, True):
        with pytest.raises(RoomError):
            game.act(started, 'switch_bank', {'bank': bad})
    with pytest.raises(RoomError):
        game.act(started, 'switch_bank', {})
    g = _small(50, 0)
    s = _start(g)
    with pytest.raises(RoomError):
        play(g, s, 'switch_bank', bank='open')             # nothing left there
    assert s['bank'] == 'mcq'


def test_both_banks_out_reuses_oldest():
    g = _small(2, 0)
    s = _start(g)
    _burn(g, s, 2)
    first, second = s['used']['mcq']
    play(g, s, 'choose_door', to=g.host_view(s)['options'][0]['to'])
    assert s['question']['id'] == first
    assert s['used']['mcq'] == [second, first]
    play(g, s, 'undo')
    assert s['used']['mcq'] == [first, second]
    _burn(g, s, 1)
    assert s['used']['mcq'] == [second, first]


def _tv_is_safe(game, s, answer):
    tv = game.display_view(s)
    text = json.dumps(tv)
    assert answer not in text
    assert 'correct' not in text and 'judged' not in text
    if tv['question'] is not None:
        assert tv['question']['revealed'] is False
        assert set(tv['question']) == {'text', 'choices', 'picked', 'door', 'revealed'}


def test_tv_is_safe_after_undo_of_a_reveal(game, started_open):
    s = started_open
    play(game, s, 'choose_door', to=game.host_view(s)['options'][0]['to'])
    answer = game.host_view(s)['question']['answer']
    play(game, s, 'judge', right=True)
    play(game, s, 'reveal')
    assert answer in json.dumps(game.display_view(s))
    play(game, s, 'undo')
    _tv_is_safe(game, s, answer)


def test_tv_is_safe_after_end_game_with_question_open(game, started_open):
    s = started_open
    play(game, s, 'choose_door', to=game.host_view(s)['options'][0]['to'])
    answer = game.host_view(s)['question']['answer']
    play(game, s, 'judge', right=True)
    play(game, s, 'end_game')
    _tv_is_safe(game, s, answer)
    assert game.display_view(s)['question'] is None
    assert game.host_view(s)['question']['answer'] == answer   # the phone still has it


def test_tv_is_safe_after_new_game(game, started_open):
    s = started_open
    play(game, s, 'choose_door', to=game.host_view(s)['options'][0]['to'])
    answer = game.host_view(s)['question']['answer']
    play(game, s, 'new_game')
    _tv_is_safe(game, s, answer)
    assert game.display_view(s)['question'] is None and game.display_view(s)['phase'] == 'setup'


def test_host_view_names_the_bank(game, started):
    assert game.host_view(started)['bank'] == 'mcq'
    assert 'bank' not in game.display_view(started)
    play(game, started, 'switch_bank', bank='open')
    assert game.host_view(started)['bank'] == 'open'


def test_shared_question_text_is_never_drawn_again_after_a_switch():
    banks = _banks()
    banks['mcq'] = banks['mcq'][:2]
    banks['open'] = banks['open'][:5] + [
        {'id': 'open:shared', 'question': f'  {banks["mcq"][0]["question"].upper()} ',
         'answer': 'x'}]
    banks['open'][0]['question'] = banks['mcq'][1]['question']
    g = MazeGame(banks, rng=random.Random(0))
    s = _start(g)
    _burn(g, s, 2)
    assert g.host_view(s)['banks']['open']['left'] == 4       # 6 minus the two repeats
    play(g, s, 'switch_bank', bank='open')
    for _ in range(4):
        play(g, s, 'choose_door', to=g.host_view(s)['options'][0]['to'])
        play(g, s, 'judge', right=False)
        play(g, s, 'reveal')
        play(g, s, 'next_turn')
    seen = {g._text_key(g._by_id[i]) for ids in s['used'].values() for i in ids}
    assert len(seen) == 6 and len(s['used']['open']) == 4
    assert 'open:shared' not in s['used']['open'] and 'open:0_A' not in s['used']['open']


def test_undo_of_a_door_keeps_the_question_used_even_when_reused():
    g = _small(2, 0)
    s = _start(g)
    _burn(g, s, 2)
    play(g, s, 'choose_door', to=g.host_view(s)['options'][0]['to'])
    play(g, s, 'undo')
    assert len(s['used']['mcq']) == 2


def test_tv_view_has_no_clock_or_undo(game, started):
    play(game, started, 'choose_door', to=game.host_view(started)['options'][0]['to'])
    tv = game.display_view(started)
    assert 'clock' not in tv and 'can_undo' not in tv and 'undo' not in tv
    assert set(tv) == {'phase', 'size', 'start', 'exit', 'cells', 'doors', 'teams', 'turn',
                       'winner', 'standings', 'question'}


# --- multiple choice answer checking -----------------------------------------------------

def _dupe_game(choices, answer='Paris', n=1):
    qs = [{'id': f'mcq:{i}', 'question': f'Q{i}?', 'answer': answer, 'choices': list(choices)}
          for i in range(n)]
    return MazeGame({'mcq': qs, 'open': _banks()['open']}, rng=random.Random(0))


def test_duplicate_choices_are_removed_and_scored_by_text():
    g = _dupe_game(['Paris', 'paris', 'Rome', 'ROME', 'Oslo'])
    s = _start(g)
    play(g, s, 'choose_door', to=g.host_view(s)['options'][0]['to'])
    q = s['question']
    assert sorted(c.casefold() for c in q['choices']) == ['oslo', 'paris', 'rome']
    host = g.host_view(s)['question']
    assert q['choices'][host['correct']] == 'Paris'
    play(g, s, 'pick', choice=host['correct'])
    play(g, s, 'reveal')
    assert s['question']['right'] is True
    play(g, s, 'undo')
    wrong = (host['correct'] + 1) % 3
    play(g, s, 'pick', choice=wrong)
    play(g, s, 'reveal')
    assert s['question']['right'] is False


def test_question_with_fewer_than_two_choices_is_skipped():
    qs = [{'id': 'mcq:bad', 'question': 'Q?', 'answer': 'Paris',
           'choices': ['Paris', 'paris', 'PARIS']},
          {'id': 'mcq:ok', 'question': 'Q2?', 'answer': 'A', 'choices': ['A', 'B']}]
    g = MazeGame({'mcq': qs, 'open': _banks()['open']}, rng=random.Random(0))
    s = _start(g)
    assert g.host_view(s)['banks']['mcq']['left'] == 1
    for _ in range(1):
        answer_wrong(g, s)
        play(g, s, 'next_turn')
    assert s['used']['mcq'] == ['mcq:ok']
    with pytest.raises(RoomError, match='Open answer'):
        play(g, s, 'choose_door', to=g.host_view(s)['options'][0]['to'])
