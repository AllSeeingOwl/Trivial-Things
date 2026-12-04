"""Buzzer: everyone's phone is a buzzer, and only the fastest one sounds.

The host opens / on their phone and starts a game, which gives a four-letter code. Players
open / on their phones, type the code and their name, and get a buzzer sound nobody else has.
The first buzz to reach the server wins and locks everyone else out; the host resets the
buzzers for the next question. See buzz_rooms.py.
"""
import json
import os
import threading

from flask import Flask, Response, jsonify, render_template, request
from werkzeug.middleware.proxy_fix import ProxyFix

try:
    from sentry_setup import init_sentry
    from buzz_rooms import (CODE_LENGTH, MAX_NAME_CHARS, SOUNDS, Full, RoomError, RoomStore,
                       normalise_code)
except ModuleNotFoundError:
    from buzzer.sentry_setup import init_sentry
    from buzzer.buzz_rooms import (CODE_LENGTH, MAX_NAME_CHARS, SOUNDS, Full, RoomError, RoomStore,
                              normalise_code)

# Start Sentry (if SENTRY_DSN is set) before the Flask app is created.
init_sentry("buzzer")

app = Flask(__name__)
app.config['DEBUG'] = False
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024
# Render puts one proxy in front of the app: trust it for the visitor's address (used to slow
# down code guessing).
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

ROOMS = RoomStore()

# Each open event stream holds a server thread, so cap them.
MAX_STREAMS = 1000
STREAM_HEARTBEAT_SECONDS = 15
STREAM_MAX_SECONDS = 10 * 60  # the browser reconnects by itself; this frees threads of lost phones
_streams = threading.BoundedSemaphore(MAX_STREAMS)


@app.after_request
def add_security_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'SAMEORIGIN'
    response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    response.headers['Content-Security-Policy'] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        "connect-src 'self'; font-src 'self'; object-src 'none'; media-src 'none'; "
        "frame-src 'none'; base-uri 'none'; form-action 'self'")
    return response


def no_store(response):
    response.headers['Cache-Control'] = 'no-store'
    return response


def error(message, status):
    return no_store(jsonify({'error': message})), status


def body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def client_address():
    return request.remote_addr or 'unknown'


NO_GAME = "There's no game with that code. Check it with the host."


def find_room(code):
    return ROOMS.get(code)


# --- page --------------------------------------------------------------------------------

@app.route('/')
def index():
    sounds = [{'id': i, 'name': n, 'colour': c} for i, n, c in SOUNDS]
    return no_store(app.make_response(render_template(
        'index.html', code_length=CODE_LENGTH, max_name=MAX_NAME_CHARS,
        sounds_json=json.dumps(sounds))))


@app.route('/healthz')
def healthz():
    return 'ok'


# --- host --------------------------------------------------------------------------------

@app.route('/api/rooms', methods=['POST'])
def create_room():
    try:
        room = ROOMS.create()
    except Full as e:
        return error(str(e), 503)
    return no_store(jsonify({'code': room.code, 'host_token': room.host_token,
                             'state': ROOMS.view(room)})), 201


def host_action(code, action):
    room = find_room(code)
    if room is None:
        return error(NO_GAME, 404)
    data = body()
    try:
        action(room, data.get('host_token'), data)
    except RoomError as e:
        return error(str(e), 409)
    return no_store(jsonify({'state': ROOMS.view(room)}))


@app.route('/api/rooms/<code>/reset', methods=['POST'])
def reset(code):
    return host_action(code, lambda room, token, _d: ROOMS.reset(room, token))


@app.route('/api/rooms/<code>/reopen', methods=['POST'])
def reopen(code):
    return host_action(code, lambda room, token, _d: ROOMS.reopen(room, token))


@app.route('/api/rooms/<code>/lock', methods=['POST'])
def lock(code):
    return host_action(code, lambda room, token, _d: ROOMS.lock(room, token))


@app.route('/api/rooms/<code>/remove', methods=['POST'])
def remove(code):
    return host_action(code, lambda room, token, d: ROOMS.remove(room, token, str(d.get('player', ''))))


@app.route('/api/rooms/<code>/end', methods=['POST'])
def end(code):
    return host_action(code, lambda room, token, _d: ROOMS.end(room, token))


# --- players -----------------------------------------------------------------------------

@app.route('/api/rooms/<code>/join', methods=['POST'])
def join(code):
    address = client_address()
    if ROOMS.join_blocked(address):
        return error("Too many wrong codes. Wait a few minutes and try again.", 429)
    room = find_room(code)
    if room is None:
        ROOMS.join_failed(address)
        return error(NO_GAME, 404)
    data = body()
    try:
        player = ROOMS.join(room, data.get('name'), data.get('sound'))
    except Full as e:
        return error(str(e), 409)
    except RoomError as e:
        return error(str(e), 400)
    return no_store(jsonify({
        'player': {'id': player.id, 'token': player.token, 'name': player.name,
                   'sound': player.sound},
        'state': ROOMS.view(room)})), 201


@app.route('/api/rooms/<code>/resume', methods=['POST'])
def resume(code):
    """A page that was reloaded or reopened picks up where it left off."""
    room = find_room(code)
    if room is None:
        return error("That game has ended.", 404)
    token = body().get('token')
    if token and ROOMS.is_host(room, token):
        return no_store(jsonify({'role': 'host', 'state': ROOMS.view(room)}))
    player = ROOMS.player(room, token) if token else None
    if player is None:
        return error("You're not in this game any more. Join again with the code.", 404)
    return no_store(jsonify({'role': 'player', 'player': {'id': player.id, 'name': player.name,
                                                          'sound': player.sound},
                             'state': ROOMS.view(room)}))


def player_action(code, action, status=400):
    room = find_room(code)
    if room is None:
        return error("That game has ended.", 404)
    try:
        result = action(room, body())
    except RoomError as e:
        return error(str(e), status)
    payload = {'state': ROOMS.view(room)}
    if result is not None:
        payload['result'] = result
    return no_store(jsonify(payload))


@app.route('/api/rooms/<code>/buzz', methods=['POST'])
def buzz(code):
    return player_action(code, lambda room, d: ROOMS.buzz(room, d.get('token')), 409)


@app.route('/api/rooms/<code>/sound', methods=['POST'])
def set_sound(code):
    return player_action(code, lambda room, d: ROOMS.set_sound(room, d.get('token'), d.get('sound')), 409)


@app.route('/api/rooms/<code>/leave', methods=['POST'])
def leave(code):
    return player_action(code, lambda room, d: ROOMS.leave(room, d.get('token')))


# --- following a room ----------------------------------------------------------------------

def sse(data):
    return f"data: {json.dumps(data, separators=(',', ':'))}\n\n"


@app.route('/api/rooms/<code>/events')
def events(code):
    room = find_room(normalise_code(code))
    if room is None:
        return error("That game has ended.", 404)
    if not _streams.acquire(blocking=False):
        return error("The buzzer server is busy. Try again in a moment.", 503)

    def stream():
        try:
            state = ROOMS.view(room)
            yield "retry: 1000\n" + sse(state)
            version = state['version']
            waited = 0
            while not state['ended'] and waited < STREAM_MAX_SECONDS:
                state_or_none = ROOMS.wait(room, version, STREAM_HEARTBEAT_SECONDS)
                if state_or_none is None:
                    waited += STREAM_HEARTBEAT_SECONDS
                    yield ": ping\n\n"
                    continue
                state = state_or_none
                version = state['version']
                yield sse(state)
        finally:
            _streams.release()

    response = Response(stream(), mimetype='text/event-stream')
    response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Accel-Buffering'] = 'no'
    return response


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    host = os.environ.get('HOST', '127.0.0.1')
    app.run(debug=False, port=port, host=host, threaded=True)
