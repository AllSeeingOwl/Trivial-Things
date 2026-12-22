"""Trivia Maze rules: the game object the phone remote drives.

The TV gets ``display_view``, which is built only from an allow-list of keys: it never
carries an answer, the correct choice, the quizmaster's judgement before the reveal, or any
part of the maze no team has reached yet. The phone gets ``host_view``, which has it all.

A door is never locked: a wrong answer only ends the turn.
"""
import copy
import math
import random
import time

try:
    from checked import checked_first
    from maze import choose_size, direction, distances, generate, neighbours
    from questions import BANK_LABELS, questions_needed
    from remote import RoomError
except ModuleNotFoundError:
    from trivia_maze.checked import checked_first
    from trivia_maze.maze import choose_size, direction, distances, generate, neighbours
    from trivia_maze.questions import BANK_LABELS, questions_needed
    from trivia_maze.remote import RoomError

TEAM_COLOURS = ['blue', 'orange', 'green', 'pink', 'yellow', 'purple', 'teal', 'red']
MIN_TEAMS = 2
MAX_TEAMS = len(TEAM_COLOURS)
NAME_LENGTH = 24
LENGTHS = (15, 30, 60)
UNDOABLE = ('choose_door', 'pick', 'judge', 'reveal', 'next_turn', 'end_game')
KEEPS_UNDO = ('undo', 'pause', 'resume')   # these leave the undo snapshot as it is


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


class MazeGame:
    def __init__(self, banks, now=time.time, rng=None):
        self.banks = {key: list(banks.get(key, [])) for key in BANK_LABELS}
        self._by_id = {q['id']: q for qs in self.banks.values() for q in qs}
        self.now = now
        self.rng = rng or random.Random()
        # Questions asked in any game since the server started: "used" starts afresh each game,
        # so without this every game would open with the same few checked questions.
        self._asked = set()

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

    @staticmethod
    def _dedupe(choices, answer):
        """Drop repeated choices (ignoring case), keeping the first; if a repeat is the
        answer written exactly, that spelling wins so the answer stays among the choices."""
        seen = {}
        for c in choices:
            key = c.casefold()
            if key not in seen:
                seen[key] = c
            elif c == answer:
                seen[key] = c
        return list(seen.values())

    def _usable(self, bank, q):
        if bank == 'mcq':
            return len(self._dedupe(q['choices'], q['answer'])) >= 2
        return True

    @staticmethod
    def _text_key(q):
        return q['question'].strip().casefold()

    def _available(self, state, bank):
        # A question already used in either bank is out, matched by its text, because the
        # two banks share questions and the room has seen those answers.
        used = set(state['used'][bank])
        seen = {self._text_key(self._by_id[i]) for ids in state['used'].values()
                for i in ids if i in self._by_id}
        return [q for q in self.banks[bank]
                if q['id'] not in used and self._text_key(q) not in seen
                and self._usable(bank, q)]

    def _correct(self, q):
        if q['choices'] is None:
            return None
        answer = self._by_id[q['id']]['answer']
        return next((i for i, c in enumerate(q['choices']) if c == answer), None)

    def _remaining(self, state):
        clock = state['clock']
        elapsed = clock['banked']
        if clock['started'] is not None:
            elapsed += self.now() - clock['started']
        return max(0, math.ceil(clock['duration'] - elapsed))

    def standings(self, state):
        exit_cell = state['maze']['exit']
        dist = distances(state['maze'], exit_cell)
        rows = []
        for i, t in enumerate(state['teams']):
            escaped = state['winner'] == i
            rows.append((0 if escaped else dist.get(t['cell'], 0), i, t, escaped))
        rows.sort(key=lambda r: (r[0], r[1]))
        out = []
        for n, (d, _, t, escaped) in enumerate(rows):
            place = out[-1]['place'] if out and out[-1]['doors_left'] == d else n + 1
            out.append({'name': t['name'], 'colour': t['colour'], 'place': place,
                        'doors_left': d, 'escaped': escaped})
        return out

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
            'standings': self.standings(state) if state['phase'] == 'over' else None,
            'question': self._question_view(state) if state['phase'] != 'over' else None,
        }

    def host_view(self, state):
        view = self.display_view(state)
        maze = state['maze']
        view['bank'] = state['bank']
        view['question'] = self._question_view(state)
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
                               'left': len(self._available(state, key))}
                         for key, label in BANK_LABELS.items()}
        view['needed'] = {str(m): questions_needed(m) for m in LENGTHS}
        clock = state['clock']
        view['clock'] = None if clock is None else {
            'remaining': self._remaining(state), 'paused': clock['started'] is None,
            'time_up': self._remaining(state) <= 0}
        view['can_undo'] = bool(state['undo'])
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
        undoable = action in UNDOABLE
        if undoable:
            snapshot = {k: copy.deepcopy(v) for k, v in state.items()
                        if k not in ('undo', 'clock')}
        handler(self, state, data)
        if undoable:
            state['undo'] = [snapshot]
            if action == 'choose_door':
                # Undoing a door keeps its question used: the TV already showed it.
                bank, qid = state['question']['bank'], state['question']['id']
                if qid not in snapshot['used'][bank]:
                    snapshot['used'][bank].append(qid)
        elif action not in KEEPS_UNDO:
            state['undo'] = []   # undo never jumps back across these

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
            'clock': {'duration': minutes * 60, 'started': self.now(), 'banked': 0},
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
        pool = self._available(state, bank)
        reuse = None
        if not pool:
            other = next(k for k in BANK_LABELS if k != bank)
            if self._available(state, other):
                raise RoomError(f'The {BANK_LABELS[bank]} questions have run out. '
                                f'Switch to {BANK_LABELS[other]} to keep going.')
            # both banks are out: reuse the least recently used question of this bank
            reuse = next((self._by_id[i] for i in state['used'][bank]
                          if i in self._by_id and self._usable(bank, self._by_id[i])), None)
            if reuse is None:
                raise RoomError('There are no questions left in this bank.')
        q = reuse or self.rng.choice(checked_first(pool, self._asked))
        self._asked.add(q['id'])
        choices = None
        if bank == 'mcq':
            choices = self._dedupe(q['choices'], q['answer'])
            self.rng.shuffle(choices)
        if reuse:
            state['used'][bank].remove(q['id'])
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
            right = q['choices'][q['picked']] == self._by_id[q['id']]['answer']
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

    def _pause(self, state, data):
        clock = state['clock']
        if state['phase'] != 'playing':
            raise RoomError('There is no game under way.')
        if clock['started'] is None:
            raise RoomError('The clock is already paused.')
        clock['banked'] += self.now() - clock['started']
        clock['started'] = None

    def _resume(self, state, data):
        clock = state['clock']
        if state['phase'] != 'playing':
            raise RoomError('There is no game under way.')
        if clock['started'] is not None:
            raise RoomError('The clock is already running.')
        clock['started'] = self.now()

    def _end_game(self, state, data):
        if state['phase'] != 'playing':
            raise RoomError('There is no game under way.')
        state['phase'] = 'over'

    def _undo(self, state, data):
        if not state['undo']:
            raise RoomError('There is nothing to undo.')
        snapshot = state['undo'][0]
        clock = state['clock']
        state.clear()
        state.update(copy.deepcopy(snapshot))
        state['clock'] = clock
        state['undo'] = []

    def _switch_bank(self, state, data):
        bank = data.get('bank')
        if not isinstance(bank, str) or bank not in BANK_LABELS:
            raise RoomError('Choose a question bank.')
        if state['phase'] != 'playing':
            raise RoomError('There is no game under way.')
        if state['question'] is not None:
            raise RoomError('Finish this question first.')
        if bank == state['bank']:
            raise RoomError(f'Already using the {BANK_LABELS[bank]} questions.')
        if not self._available(state, bank):
            raise RoomError(f'The {BANK_LABELS[bank]} bank has no questions left.')
        state['bank'] = bank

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
        'pause': _pause,
        'resume': _resume,
        'end_game': _end_game,
        'undo': _undo,
        'switch_bank': _switch_bank,
        'new_game': _new_game,
    }
