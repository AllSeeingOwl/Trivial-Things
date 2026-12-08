from flask import Flask, render_template
import os

try:
    from sentry_setup import init_sentry
    from game import MazeGame
    from questions import load_banks
    from remote import RoomStore, add_remote_routes
except ModuleNotFoundError:
    from trivia_maze.sentry_setup import init_sentry
    from trivia_maze.game import MazeGame
    from trivia_maze.questions import load_banks
    from trivia_maze.remote import RoomStore, add_remote_routes

# Start Sentry (if SENTRY_DSN is set) before the Flask app is created.
init_sentry("trivia_maze")

app = Flask(__name__)
# Sentinel: Explicitly disable debug mode to prevent RCE vulnerabilities
app.config['DEBUG'] = False
# Sentinel: Limit upload size/payload to 1MB to prevent DoS attacks
app.config['MAX_CONTENT_LENGTH'] = 1 * 1024 * 1024


@app.after_request
def add_security_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'SAMEORIGIN'
    response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; font-src 'self'; object-src 'none'; media-src 'self'; frame-src 'none';"
    return response


BANKS_DIR = os.environ.get('BANKS_DIR', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'banks'))


@app.route('/')
def index():
    return render_template('index.html')


# The quizmaster's phone runs the game (see remote.py and game.py). The TV is only ever given
# MazeGame.display_view: no answers, no judgement, no unrevealed maze.
ROOMS = add_remote_routes(app, RoomStore(MazeGame(load_banks(BANKS_DIR))))


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    host = os.environ.get('HOST', '127.0.0.1')
    app.run(debug=False, port=port, host=host)
