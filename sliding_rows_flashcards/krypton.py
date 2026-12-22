"""The Krypton round: a timed run of questions where each one contains the last answer, a word
from it, or a word that sounds like it (as in the TV show The Krypton Factor).

KryptonBank reads the question sets and remembers which have been played. KryptonRound holds
the rules; sliding_rows_flashcards_app.py runs it inside a phone-remote room.
"""
import csv
import random
import time

try:
    from checked import checked_first
    from remote import RoomError
except ModuleNotFoundError:
    from sliding_rows_flashcards.checked import checked_first
    from sliding_rows_flashcards.remote import RoomError

ROUND_SECONDS = (60, 90, 120)


def split_link(text, link):
    """[before, link, after], so a page can light up the link; the middle is '' without one."""
    at = text.lower().find(link.lower()) if link else -1
    if at < 0:
        return [text, '', '']
    return [text[:at], text[at:at + len(link)], text[at + len(link):]]


class KryptonBank:
    def __init__(self, csv_file, connect):
        self.csv_file = csv_file
        self.connect = connect
        self._sets = None
        with self.connect() as conn:
            conn.execute('CREATE TABLE IF NOT EXISTS krypton_state (set_id TEXT PRIMARY KEY)')

    def sets(self):
        """{set id: [question, ...]}, each with its text split around its links."""
        if self._sets is None:
            sets = {}
            with open(self.csv_file, newline='', encoding='utf-8') as f:
                for row in csv.DictReader(f):
                    sets.setdefault(row['Set_ID'], []).append(row)
            for set_id, rows in sets.items():
                rows.sort(key=lambda r: int(r['Order']))
                following = rows[1:] + [None]
                # An answer is lit where the next question picks it up.
                sets[set_id] = [{
                    'question': split_link(row['Question'], row['Link']),
                    'answer': split_link(row['Answer'], after and (after['Link_From'] or after['Link'])),
                } for row, after in zip(rows, following)]
            self._sets = sets
        return self._sets

    def _unused(self):
        with self.connect() as conn:
            used = {row[0] for row in conn.execute('SELECT set_id FROM krypton_state')}
        return [s for s in self.sets() if s not in used]

    def stats(self):
        return {'total': len(self.sets()), 'remaining': len(self._unused())}

    def take(self):
        """A random unplayed set's id (fully double-checked sets first), now marked as played;
        None if there are none left."""
        unused = self._unused()
        if not unused:
            return None
        pool = checked_first([{'id': s, 'questions': self.sets()[s]} for s in unused], questions=lambda s: [
            {part: ''.join(q[part]) for part in ('question', 'answer')} for q in s['questions']])
        set_id = random.choice(pool)['id']
        with self.connect() as conn:
            conn.execute('INSERT OR IGNORE INTO krypton_state (set_id) VALUES (?)', (set_id,))
        return set_id

    def reset(self):
        with self.connect() as conn:
            conn.execute('DELETE FROM krypton_state')


class KryptonRound:
    """phase: 'ready' (choose a time), 'playing', then 'done' (score and questions played)."""

    def __init__(self, bank, now=time.time):
        self.bank = bank
        self.now = now

    def new_state(self):
        # marks: True or False for each question answered so far. started: when the clock last
        # started, or None while it's stopped; banked: seconds used before that.
        return {'phase': 'ready', 'set': None, 'marks': [], 'seconds': 0, 'banked': 0, 'started': None,
                'ended': False}

    def _remaining(self, state):
        used = state['banked']
        if state['started'] is not None:
            used += self.now() - state['started']
        return max(0, round(state['seconds'] - used, 1))

    def _stop_clock(self, state):
        if state['started'] is not None:
            state['banked'] += self.now() - state['started']
            state['started'] = None

    def view(self, state, host):
        phase, marks = state['phase'], state['marks']
        view = {'phase': phase, 'stats': self.bank.stats()}
        if phase == 'ready':
            return view
        questions = self.bank.sets()[state['set']]
        view.update(score=sum(marks), answered=len(marks))
        if phase == 'done':
            view['played'] = [dict(q, right=right) for q, right in zip(questions, marks)]
            return view
        current = questions[len(marks)]
        paused = state['started'] is None
        view.update(
            number=len(marks) + 1,
            remaining=self._remaining(state),
            paused=paused,
            # Hidden while paused, so a pause isn't thinking time.
            question=None if paused else current['question'],
            last={'answer': questions[len(marks) - 1]['answer'], 'right': marks[-1]} if marks else None,
        )
        if host:
            view['host'] = {'question': ''.join(current['question']), 'answer': ''.join(current['answer'])}
        return view

    def act(self, state, action, data):
        handler = {'k_start': self._start, 'k_mark': self._mark, 'k_undo': self._undo, 'k_pause': self._pause,
                   'k_resume': self._resume, 'k_end': self._end, 'k_new': self._new, 'k_reset': self._reset}.get(action)
        if handler is None:
            raise RoomError('Unknown action.')
        handler(state, data)

    @staticmethod
    def _need(state, *phases):
        if state['phase'] not in phases:
            raise RoomError('There is no round being played.' if 'playing' in phases
                            else 'Finish this round first.')

    def _start(self, state, data):
        self._need(state, 'ready', 'done')
        seconds = data.get('seconds')
        if type(seconds) is not int or seconds not in ROUND_SECONDS:
            raise RoomError('Choose 60, 90 or 120 seconds.')
        set_id = self.bank.take()
        if set_id is None:
            raise RoomError('Every set has been played. Reset the sets to play them again.')
        state.update(self.new_state(), phase='playing', set=set_id, seconds=seconds, started=self.now())

    def _mark(self, state, data):
        self._need(state, 'playing')
        index, right = data.get('index'), data.get('right')
        if type(index) is not int or type(right) is not bool:
            raise RoomError('Mark the question right or wrong.')
        if state['started'] is None:
            raise RoomError('Resume the clock first.')
        if index != len(state['marks']):
            return  # a double tap: that question has already been marked
        time_up = self._remaining(state) <= 0
        state['marks'].append(right)
        if time_up or len(state['marks']) == len(self.bank.sets()[state['set']]):
            self._finish(state)

    def _finish(self, state):
        self._stop_clock(state)
        state['phase'] = 'done'

    def _undo(self, state, data):
        """Takes back the last mark, or an End round that was tapped by mistake."""
        self._need(state, 'playing', 'done')
        ended_by_hand = state['phase'] == 'done' and state['ended']
        if not ended_by_hand:
            if not state['marks']:
                raise RoomError('There is nothing to undo.')
            state['marks'].pop()
        if state['phase'] == 'done':
            state.update(phase='playing', ended=False, started=self.now())

    def _pause(self, state, data):
        self._need(state, 'playing')
        self._stop_clock(state)

    def _resume(self, state, data):
        self._need(state, 'playing')
        if state['started'] is None:
            state['started'] = self.now()

    def _end(self, state, data):
        self._need(state, 'playing')
        self._finish(state)
        state['ended'] = True

    def _new(self, state, data):
        self._need(state, 'ready', 'done')
        state.update(self.new_state())

    def _reset(self, state, data):
        self._need(state, 'ready', 'done')
        self.bank.reset()
