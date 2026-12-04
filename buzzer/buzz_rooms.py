"""Buzzer rooms: a host starts a game and gets a code, players join with it on their phones.

Each player gets a buzzer sound nobody else in the room has. While the buzzers are open, the
first buzz to reach the server wins: the buzzers lock, only the winner's phone plays its sound,
and everyone else sees who got there first. Later presses in the same round are recorded with
how far behind they were, so the host can settle "I was nearly first". If the winner gets it
wrong, the host reopens the buzzers: that player is out for the rest of the question and
everyone else can buzz again, until someone gets it right or nobody is left. The host resets
the buzzers for the next question, or locks them while reading one out.

Rooms live in memory, like TV Link's screens: the app runs as a single process and a room only
needs to last for the evening. A room ends when nothing has happened in it for ROOM_TTL_SECONDS.
Pages follow a room through Server-Sent Events: each change bumps the room's version and wakes
everyone waiting on it.
"""
import hmac
import re
import secrets
import threading
import time
from collections import deque

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ"  # no I or O, which look like 1 and 0
CODE_LENGTH = 4
ROOM_TTL_SECONDS = 4 * 60 * 60
MAX_ROOMS = 200
MAX_PLAYERS = 30
MAX_NAME_CHARS = 20
MAX_LATE = 10  # late buzzes shown per round

JOIN_FAILURES_ALLOWED = 20
JOIN_FAILURE_WINDOW_SECONDS = 10 * 60

# (id, name, colour). The page's sounds.js makes each sound; test_buzzer checks they match.
# Colours are bright enough for dark text (--qn-ink) on top of them.
SOUNDS = (
    ("klaxon", "Klaxon", "#f87171"),
    ("ding", "Ding", "#fbbf24"),
    ("laser", "Laser", "#a3e635"),
    ("boing", "Boing", "#34d399"),
    ("siren", "Siren", "#22d3ee"),
    ("chime", "Chime", "#60a5fa"),
    ("honk", "Honk", "#a78bfa"),
    ("blips", "Blips", "#f472b6"),
    ("whoop", "Whoop", "#fb923c"),
    ("gong", "Gong", "#facc15"),
    ("fanfare", "Fanfare", "#4ade80"),
    ("bubble", "Bubble", "#38bdf8"),
)
SOUND_IDS = tuple(s[0] for s in SOUNDS)


class RoomError(Exception):
    """A request the room can't carry out; the message is safe to show."""


class Full(Exception):
    """No room for another game (or another player); the message is safe to show."""


def normalise_code(code):
    return re.sub(r"\s+", "", str(code or "")).upper()


def clean_name(name):
    name = re.sub(r"\s+", " ", str(name or "")).strip()
    return name[:MAX_NAME_CHARS]


class Player:
    def __init__(self, name, sound):
        self.id = secrets.token_urlsafe(6)
        self.token = secrets.token_urlsafe(18)
        self.name = name
        self.sound = sound


class Room:
    def __init__(self, code, now):
        self.code = code
        self.host_token = secrets.token_urlsafe(18)
        self.players = {}  # id -> Player, in joining order
        self.open = True
        self.round = 1  # one per question
        self.turn = 1  # one per opening of the buzzers (reopening after a wrong answer counts)
        self.out = set()  # player ids who answered this question wrong
        self.winner = None  # player id
        self.won_at = None
        self.late = []  # [(player id, seconds behind)]
        self.version = 1
        self.touched = now
        self.ended = False


def _same(a, b):
    return hmac.compare_digest(str(a or "").encode(), str(b or "").encode())


class RoomStore:
    def __init__(self, clock=time.monotonic):
        self._now = clock
        self._lock = threading.Lock()
        self._changed = threading.Condition(self._lock)
        self._rooms = {}
        self._failures = {}  # address -> deque of failure times

    # --- rooms ---------------------------------------------------------------------------

    def create(self):
        with self._lock:
            self._expire()
            if len(self._rooms) >= MAX_ROOMS:
                raise Full("Too many games are running right now. Try again in a little while.")
            while True:
                code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
                if code not in self._rooms:
                    break
            room = Room(code, self._now())
            self._rooms[code] = room
            return room

    def get(self, code):
        with self._lock:
            self._expire()
            return self._rooms.get(normalise_code(code))

    def end(self, room, host_token):
        with self._lock:
            self._check_host(room, host_token)
            room.ended = True
            self._rooms.pop(room.code, None)
            self._bump(room)

    # --- players -------------------------------------------------------------------------

    def join(self, room, name, sound=None):
        name = clean_name(name)
        if not name:
            raise RoomError("Type your name so everyone knows who buzzed.")
        with self._lock:
            self._check_live(room)
            if len(room.players) >= MAX_PLAYERS:
                raise Full(f"This game is full ({MAX_PLAYERS} players).")
            if any(p.name.casefold() == name.casefold() for p in room.players.values()):
                raise RoomError(f"Someone called {name} is already playing. Try another name.")
            taken = {p.sound for p in room.players.values()}
            if sound not in SOUND_IDS or sound in taken:
                free = [s for s in SOUND_IDS if s not in taken]
                # More players than sounds: share, spreading them out.
                sound = free[0] if free else SOUND_IDS[len(room.players) % len(SOUND_IDS)]
            player = Player(name, sound)
            room.players[player.id] = player
            self._bump(room)
            return player

    def player(self, room, token):
        with self._lock:
            return next((p for p in room.players.values() if _same(p.token, token)), None)

    def is_host(self, room, token):
        return _same(room.host_token, token)

    def set_sound(self, room, token, sound):
        with self._lock:
            self._check_live(room)
            me = self._player(room, token)
            if sound not in SOUND_IDS:
                raise RoomError("That isn't one of the buzzer sounds.")
            if any(p.sound == sound and p is not me for p in room.players.values()):
                raise RoomError("Someone else has that sound. Pick another.")
            me.sound = sound
            self._bump(room)

    def leave(self, room, token):
        with self._lock:
            me = self._player(room, token)
            self._remove(room, me.id)

    def remove(self, room, host_token, player_id):
        with self._lock:
            self._check_host(room, host_token)
            if player_id not in room.players:
                raise RoomError("That player has already left.")
            self._remove(room, player_id)

    def _remove(self, room, player_id):
        room.players.pop(player_id, None)
        room.out.discard(player_id)
        if room.winner == player_id:
            room.winner = None
        room.late = [(pid, s) for pid, s in room.late if pid != player_id]
        self._bump(room)

    # --- buzzing -------------------------------------------------------------------------

    def buzz(self, room, token):
        """Returns 'won', 'late' (someone beat you), 'out' (you already answered this question
        wrong) or 'locked' (the host locked the buzzers)."""
        with self._lock:
            self._check_live(room)
            me = self._player(room, token)
            if me.id in room.out:
                return "out"
            if room.winner is None:
                if not room.open:
                    return "locked"
                room.winner = me.id
                room.won_at = self._now()
                room.open = False
                self._bump(room)
                return "won"
            if room.winner == me.id:
                return "won"
            if (len(room.late) < MAX_LATE and room.won_at is not None
                    and all(pid != me.id for pid, _ in room.late)):
                room.late.append((me.id, self._now() - room.won_at))
                self._bump(room)
            return "late"

    def reset(self, room, host_token):
        """Clear the winner and open the buzzers for the next question."""
        with self._lock:
            self._check_host(room, host_token)
            room.open = True
            room.winner = None
            room.won_at = None
            room.late = []
            room.out = set()
            room.round += 1
            room.turn += 1
            self._bump(room)

    def reopen(self, room, host_token):
        """The winner got it wrong: they're out for this question, and everyone else who
        hasn't answered can buzz again. With nobody left, the buzzers stay locked."""
        with self._lock:
            self._check_host(room, host_token)
            if room.winner is None:
                raise RoomError("Nobody has buzzed yet.")
            room.out.add(room.winner)
            room.winner = None
            room.won_at = None
            room.late = []
            room.turn += 1
            room.open = any(pid not in room.out for pid in room.players)
            self._bump(room)

    def lock(self, room, host_token):
        """Close the buzzers without a winner, e.g. while the question is read out."""
        with self._lock:
            self._check_host(room, host_token)
            if room.winner is None:
                room.open = False
                self._bump(room)

    # --- following -----------------------------------------------------------------------

    def view(self, room):
        with self._lock:
            return self._view(room)

    def wait(self, room, version, timeout):
        """Block until the room's version is past `version` or `timeout` passes.
        Returns the room's view, or None if nothing changed."""
        with self._changed:
            if room.version <= version and not room.ended:
                self._changed.wait(timeout)
            if room.version <= version and not room.ended:
                return None
            if not room.ended:
                room.touched = self._now()
            return self._view(room)

    def _view(self, room):
        players = room.players
        return {
            "code": room.code,
            "version": room.version,
            "ended": room.ended,
            "round": room.round,
            "turn": room.turn,
            "out": [pid for pid in players if pid in room.out],
            "open": room.open,
            "winner": room.winner,
            "late": [{"id": pid, "behind": round(s, 3)} for pid, s in room.late if pid in players],
            "players": [{"id": p.id, "name": p.name, "sound": p.sound} for p in players.values()],
        }

    # --- guessing codes ------------------------------------------------------------------

    def join_blocked(self, address):
        with self._lock:
            return len(self._recent_failures(address)) >= JOIN_FAILURES_ALLOWED

    def join_failed(self, address):
        with self._lock:
            self._recent_failures(address).append(self._now())

    def _recent_failures(self, address):
        times = self._failures.setdefault(address, deque())
        cutoff = self._now() - JOIN_FAILURE_WINDOW_SECONDS
        while times and times[0] < cutoff:
            times.popleft()
        if len(self._failures) > 10000:  # forget quiet addresses
            for key in [k for k, v in self._failures.items() if not v and k != address]:
                del self._failures[key]
        return times

    # --- helpers (call with the lock held) -----------------------------------------------

    def _bump(self, room):
        room.version += 1
        room.touched = self._now()
        self._changed.notify_all()

    def _check_live(self, room):
        if room.ended or self._rooms.get(room.code) is not room:
            raise RoomError("This game has ended.")

    def _check_host(self, room, host_token):
        self._check_live(room)
        if not _same(room.host_token, host_token):
            raise RoomError("Only the host can do that.")

    def _player(self, room, token):
        for p in room.players.values():
            if _same(p.token, token):
                return p
        raise RoomError("You're not in this game any more. Join again with the code.")

    def _expire(self):
        cutoff = self._now() - ROOM_TTL_SECONDS
        for code in [c for c, r in self._rooms.items() if r.touched < cutoff]:
            room = self._rooms.pop(code)
            room.ended = True
            self._bump(room)
