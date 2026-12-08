"""Trivia Maze rules: the game object the phone remote drives.

The TV gets ``display_view``, which is built only from an allow-list of keys: it never
carries an answer, the correct choice, the quizmaster's judgement before the reveal, or any
part of the maze no team has reached yet. The phone gets ``host_view``, which has it all.

A door is never locked: a wrong answer only ends the turn.
"""
import random
import time

try:
    from maze import choose_size, direction, generate, neighbours
    from questions import BANK_LABELS, questions_needed
    from remote import RoomError
except ModuleNotFoundError:
    from trivia_maze.maze import choose_size, direction, generate, neighbours
    from trivia_maze.questions import BANK_LABELS, questions_needed
    from trivia_maze.remote import RoomError

TEAM_COLOURS = ['blue', 'orange', 'green', 'pink', 'yellow', 'purple', 'teal', 'red']
MIN_TEAMS = 2
MAX_TEAMS = len(TEAM_COLOURS)
NAME_LENGTH = 24
LENGTHS = (15, 30, 60)


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


class MazeGame:
    def __init__(self, banks, now=time.time, rng=None):
        self.banks = {key: list(banks.get(key, [])) for key in BANK_LABELS}
        self._by_id = {q['id']: q for qs in self.banks.values() for q in qs}
        self.now = now
        self.rng = rng or random.Random()

    # --- state ---------------------------------------------------------------------------

    def new_state(self):
        return {
            'phase': 'setup',
            'maze': None,
            'teams': [],
            'turn': None,
            'visited': [],
            'bank': 'mcq',
            'used': {key: [] for key in BANK_LABELS},
            'question': None,
            'winner': None,
            'clock': None,
            'undo': [],
        }

    # --- views ---------------------------------------------------------------------------

    def _shown_cells(self, state):
        maze = state['maze']
        return sorted(set(state['visited']) | {maze['start'], maze['exit']})

    def _correct(self, q):
        if q['choices'] is None:
            return None
        return q['choices'].index(self._by_id[q['id']]['answer'])

    def _question_view(self, state):
        q = state['question']
        if q is None:
            return None
        view = {
            'text': self._by_id[q['id']]['question'],
            'choices': list(q['choices']) if q['choices'] is not None else None,
            'picked': q['picked'],
            'door': list(q['door']),
            'revealed': q['revealed'],
        }
        if q['revealed']:
            view['answer'] = self._by_id[q['id']]['answer']
            view['right'] = q['right']
        return view

    def display_view(self, state):
        if state['phase'] == 'setup' or state['maze'] is None:
            return {'phase': state['phase'], 'size': None, 'start': None, 'exit': None,
                    'cells': [], 'doors': [], 'teams': [], 'turn': None, 'winner': None,
                    'standings': None, 'question': None}
        maze = state['maze']
        cells = self._shown_cells(state)
        shown = set(cells)
        return {
            'phase': state['phase'],
            'size': maze['size'],
            'start': maze['start'],
            'exit': maze['exit'],
            'cells': cells,
            'doors': [[a, b] for a, b in maze['doors'] if a in shown or b in shown],
            'teams': [{'name': t['name'], 'colour': t['colour'], 'cell': t['cell']}
                      for t in state['teams']],
            'turn': state['turn'],
            'winner': state['winner'],
            'standings': None,  # Task 4
            'question': self._question_view(state),
        }

    def host_view(self, state):
        view = self.display_view(state)
        maze = state['maze']
        if maze is not None:
            view['cells'] = list(range(maze['size'] * maze['size']))
            view['doors'] = [list(d) for d in maze['doors']]
        q = state['question']
        if q is not None:
            view['question']['answer'] = self._by_id[q['id']]['answer']
            view['question']['correct'] = self._correct(q)
            view['question']['judged'] = q['judged']
        options = []
        if state['phase'] == 'playing' and q is None:
            here = state['teams'][state['turn']]['cell']
            options = [{'to': n, 'direction': direction(maze['size'], here, n)}
                       for n in neighbours(maze, here)]
        view['options'] = options
        view['banks'] = {key: {'label': label, 'total': len(self.banks[key]),
                               'left': len(self.banks[key]) - len(state['used'][key])}
                         for key, label in BANK_LABELS.items()}
        view['needed'] = {str(m): questions_needed(m) for m in LENGTHS}
        view['clock'] = None   # Task 4
        view['can_undo'] = False   # Task 4
        return view

    # --- actions -------------------------------------------------------------------------

    def act(self, state, action, data):
        if data is None:
            data = {}
        if not isinstance(data, dict):
            raise RoomError('That request was not understood.')
        handler = self._ACTIONS.get(action) if isinstance(action, str) else None
        if handler is None:
            raise RoomError('Unknown action.')
        handler(self, state, data)

    def _start(self, state, data):
        if state['phase'] != 'setup':
            raise RoomError('A game is already under way.')
        raw = data.get('teams')
        if not isinstance(raw, list) or not all(isinstance(n, str) for n in raw):
            raise RoomError('Give the team names as a list.')
        names = [n.strip()[:NAME_LENGTH].strip() for n in raw]
        if any(not n for n in names):
            raise RoomError('Every team needs a name.')
        if len({n.casefold() for n in names}) != len(names):
            raise RoomError('Two teams have the same name.')
        if not MIN_TEAMS <= len(names) <= MAX_TEAMS:
            raise RoomError(f'Play with {MIN_TEAMS} to {MAX_TEAMS} teams.')
        minutes = data.get('minutes')
        if not _is_int(minutes) or minutes not in LENGTHS:
            raise RoomError('Choose a game of 15, 30 or 60 minutes.')
        bank = data.get('bank')
        if not isinstance(bank, str) or bank not in BANK_LABELS:
            raise RoomError('Choose a question bank.')
        if not self.banks[bank]:
            raise RoomError(f'The {BANK_LABELS[bank]} bank has no questions.')
        maze = generate(choose_size(minutes, len(names)), self.rng)
        state.update({
            'phase': 'playing',
            'maze': maze,
            'teams': [{'name': n, 'colour': TEAM_COLOURS[i], 'cell': maze['start']}
                      for i, n in enumerate(names)],
            'turn': 0,
            'visited': [maze['start']],
            'bank': bank,
            'used': {key: [] for key in BANK_LABELS},
            'question': None,
            'winner': None,
        })

    def _choose_door(self, state, data):
        if state['phase'] != 'playing':
            raise RoomError('There is no game under way.')
        if state['question'] is not None:
            raise RoomError('Finish this question first.')
        to = data.get('to')
        here = state['teams'][state['turn']]['cell']
        if not _is_int(to) or to not in neighbours(state['maze'], here):
            raise RoomError('There is no door that way.')
        bank = state['bank']
        used = set(state['used'][bank])
        pool = [q for q in self.banks[bank] if q['id'] not in used]
        if not pool:
            raise RoomError('There are no questions left in this bank.')
        q = self.rng.choice(pool)
        choices = None
        if bank == 'mcq':
            choices = list(q['choices'])
            self.rng.shuffle(choices)
        state['used'][bank].append(q['id'])
        state['question'] = {'id': q['id'], 'bank': bank, 'door': [here, to],
                             'choices': choices, 'picked': None, 'judged': None,
                             'revealed': False, 'right': None}

    def _open_question(self, state):
        q = state['question']
        if state['phase'] != 'playing' or q is None:
            raise RoomError('There is no question open.')
        if q['revealed']:
            raise RoomError('The answer has already been revealed.')
        return q

    def _pick(self, state, data):
        q = self._open_question(state)
        if q['choices'] is None:
            raise RoomError('This question has no choices to pick.')
        if 'choice' not in data:
            raise RoomError('Pick a choice.')
        choice = data['choice']
        if choice is not None and (not _is_int(choice) or not 0 <= choice < len(q['choices'])):
            raise RoomError('That is not one of the choices.')
        q['picked'] = choice

    def _judge(self, state, data):
        q = self._open_question(state)
        if q['choices'] is not None:
            raise RoomError('Multiple choice answers are marked by picking a choice.')
        right = data.get('right')
        if not isinstance(right, bool):
            raise RoomError('Mark the answer right or wrong.')
        q['judged'] = right

    def _reveal(self, state, data):
        q = self._open_question(state)
        if q['choices'] is not None:
            if q['picked'] is None:
                raise RoomError("Pick the team's answer first.")
            right = q['picked'] == self._correct(q)
        else:
            if q['judged'] is None:
                raise RoomError('Mark the answer right or wrong first.')
            right = q['judged']
        q['revealed'] = True
        q['right'] = right
        if right:
            to = q['door'][1]
            state['teams'][state['turn']]['cell'] = to
            state['visited'] = sorted(set(state['visited']) | {to})
            if to == state['maze']['exit']:
                state['winner'] = state['turn']
                state['phase'] = 'over'

    def _next_turn(self, state, data):
        q = state['question']
        if state['phase'] != 'playing' or q is None or not q['revealed']:
            raise RoomError('Reveal the answer first.')
        state['question'] = None
        state['turn'] = (state['turn'] + 1) % len(state['teams'])

    def _new_game(self, state, data):
        state.clear()
        state.update(self.new_state())

    _ACTIONS = {
        'start': _start,
        'choose_door': _choose_door,
        'pick': _pick,
        'judge': _judge,
        'reveal': _reveal,
        'next_turn': _next_turn,
        'new_game': _new_game,
    }
