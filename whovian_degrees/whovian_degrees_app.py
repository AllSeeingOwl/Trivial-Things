import os
import json
import urllib.request
import urllib.error
import socket
import time
from flask import Flask, jsonify, request, render_template

try:
    from sentry_setup import init_sentry
except ModuleNotFoundError:
    from whovian_degrees.sentry_setup import init_sentry

# Start Sentry (if SENTRY_DSN is set) before the Flask app is created.
init_sentry("whovian_degrees")

app = Flask(__name__)
# Sentinel: Explicitly disable debug mode to prevent RCE vulnerabilities
app.config['DEBUG'] = False
# Sentinel: Limit request size to 1MB to prevent DoS attacks
app.config['MAX_CONTENT_LENGTH'] = 1 * 1024 * 1024

DOCTOR_ACTORS = [
    "William Hartnell", "Patrick Troughton", "Jon Pertwee", "Tom Baker",
    "Peter Davison", "Colin Baker", "Sylvester McCoy", "Paul McGann",
    "Christopher Eccleston", "David Tennant", "Matt Smith", "Peter Capaldi",
    "Jodie Whittaker", "Ncuti Gatwa"
]

# ⚡ Bolt Optimization: Pre-compute formatted string and set lookup at module load time.
# Pre-formatting DOCTOR_ACTORS into a string and converting to a set at module load
# avoids re-executing string joining and O(N) list search allocations on every API request.
DOCTOR_ACTORS_STR = ', '.join(DOCTOR_ACTORS)
DOCTOR_ACTORS_SET = set(DOCTOR_ACTORS)

# Gemini model used for path finding. Google retires older models, so this can be
# overridden with the GEMINI_MODEL env var without a code change.
# gemini-3.8-flash regularly took over 60s to answer; 3.6-flash replies in seconds.
GEMINI_MODEL = os.environ.get('GEMINI_MODEL', 'gemini-3.6-flash')
# Newer Gemini models can take well over 10s on multi-step path finding.
GEMINI_TIMEOUT = 60
# Linking an actor to all 14 Doctors is one bigger request, so it gets longer.
GEMINI_ALL_TIMEOUT = 90
# Gemini 3.x models think at length by default, which made replies slow and
# sometimes exceed the timeout. LOW keeps answers quick; set GEMINI_THINKING_LEVEL
# to MINIMAL/MEDIUM/HIGH to change it, or to an empty string to use the model default.
GEMINI_THINKING_LEVEL = os.environ.get('GEMINI_THINKING_LEVEL', 'LOW').strip().upper()

# Sentinel: Simple in-memory rate limiter for the external AI API to prevent abuse and billing exhaustion
IP_REQUESTS = {}
RATE_LIMIT = 5  # Max requests per IP
RATE_LIMIT_WINDOW = 60  # per minute

def check_rate_limit(client_ip):
    current_time = time.time()

    if client_ip in IP_REQUESTS:
        # Lazy cleanup for this specific IP only to prevent O(N) iteration DoS
        if current_time - IP_REQUESTS[client_ip]['start_time'] > RATE_LIMIT_WINDOW:
            IP_REQUESTS[client_ip] = {'count': 1, 'start_time': current_time}
            return True

        if IP_REQUESTS[client_ip]['count'] >= RATE_LIMIT:
            return False

        IP_REQUESTS[client_ip]['count'] += 1
    else:
        IP_REQUESTS[client_ip] = {'count': 1, 'start_time': current_time}

    # We should still periodically prune the entire dictionary to prevent memory leaks over days/months.
    # However, to avoid O(N) blocking per request, we only clean up globally once every ~1000 requests,
    # or rely on a background task. Since this is a simple Flask app, we'll just let memory grow slightly
    # or prune rarely (we could use len(IP_REQUESTS) to trigger a cleanup but let's avoid it for now to stay simple).
    return True

@app.after_request
def add_security_headers(response):
    # Sentinel: Add essential security headers
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'SAMEORIGIN'
    response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    # React, the compiled app and Tailwind are all served from this app's own static folder.
    csp = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self'; "
        "img-src 'self' data:; "
        "connect-src 'self'; "
        "font-src 'self'; "
        "object-src 'none'; "
        "base-uri 'self';"
    )
    response.headers['Content-Security-Policy'] = csp
    return response

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/connect', methods=['POST'])
def connect_actors():
    # Sentinel: Use request.remote_addr exclusively. Trusting X-Forwarded-For allows trivial spoofing and bypasses.
    # In a production environment behind a reverse proxy, Werkzeug's ProxyFix middleware should be used instead
    # to securely overwrite remote_addr with the parsed header.
    client_ip = request.remote_addr or 'unknown'

    if not check_rate_limit(client_ip):
        return jsonify({'error': 'Rate limit exceeded. Please try again later.'}), 429

    data = request.json
    if not data or not isinstance(data, dict):
        return jsonify({'error': 'Invalid or missing request body'}), 400

    start_actor = data.get('startActor', '')
    target_doctor = data.get('targetDoctor', '')

    # Sentinel: Type validation to prevent unhandled AttributeErrors (e.g., .strip() on lists)
    # Sentinel: Length validation to prevent DoS via excessive processing and Gemini payload size
    if not isinstance(start_actor, str) or not isinstance(target_doctor, str) or \
       len(start_actor) > 100 or len(target_doctor) > 100:
        return jsonify({'error': 'Invalid input format or length exceeded'}), 400

    start_actor = start_actor.strip()
    target_doctor = target_doctor.strip()

    if not start_actor or not target_doctor:
        return jsonify({'error': 'Missing startActor or targetDoctor'}), 400

    # Sentinel: Strictly validate that target_doctor is one of the valid Doctor Who actors
    # ⚡ Bolt Optimization: Use O(1) hash set lookup instead of O(N) list scanning
    if target_doctor not in DOCTOR_ACTORS_SET:
        return jsonify({'error': 'Invalid targetDoctor. Must be a valid Doctor Who actor'}), 400

    # API key should be provided by environment
    api_key = os.environ.get('GEMINI_API_KEY')
    if not api_key:
        return jsonify({'error': 'Server configuration error: API key missing'}), 500

    prompt = (
        f"Find a connection path between two actors, \"{start_actor}\" and \"{target_doctor}\", "
        f"through shared film or television projects. The path should be no more than 6 steps "
        f"(where a step is a shared project leading to a co-star).\n"
        f"For each step in the path, provide the actor, the project they were in, and the co-star "
        f"they shared that project with.\n"
        f"Format each step as:\n"
        f"\"[Actor Name 1] was in \"[Project Title]\" with [Actor Name 2].\"\n"
        f"If no direct path within 6 steps is easily found, state that clearly (e.g., \"No direct path found within 6 steps.\").\n"
        f"The target actor, \"{target_doctor}\", is one of the actors who played Doctor Who. "
        f"Here is a list of the main actors who played Doctor Who for your reference: {DOCTOR_ACTORS_STR}.\n\n"
        f"Please provide the shortest possible path you can find."
    )

    payload = {"contents": [{"parts": [{"text": prompt}]}]}
    if GEMINI_THINKING_LEVEL:
        payload["generationConfig"] = {
            "thinkingConfig": {"thinkingLevel": GEMINI_THINKING_LEVEL}
        }

    text, error = call_gemini(payload, api_key, GEMINI_TIMEOUT)
    if error:
        return error
    return jsonify({'connectionPath': text})


def call_gemini(payload, api_key, timeout):
    """Send payload to Gemini. Returns (text, None) on success or (None, flask_error_response)."""
    # Sentinel: Pass API key via header instead of URL query string to prevent credential leakage in HTTP request logs
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    timeout_error = (None, (jsonify({'error': 'The AI service took too long to respond. Please try again.'}), 504))

    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode('utf-8'),
            headers={
                'Content-Type': 'application/json',
                'x-goog-api-key': api_key
            },
            method='POST'
        )
        # Sentinel: Add timeout to prevent DoS from hanging external API calls
        # URL is a hard-coded https:// constant above, so B310 (file:/custom schemes) does not apply.
        with urllib.request.urlopen(req, timeout=timeout) as response:  # nosec B310
            result = json.loads(response.read().decode('utf-8'))

            if 'candidates' in result and len(result['candidates']) > 0:
                content = result['candidates'][0].get('content', {})
                parts = content.get('parts', [])
                if parts:
                    return parts[0].get('text', ''), None

            return None, (jsonify({'error': 'Unexpected response from AI service'}), 502)

    except urllib.error.HTTPError as e:
        error_body = e.read().decode('utf-8')
        try:
            error_json = json.loads(error_body)
            msg = error_json.get('error', {}).get('message', 'AI service error')
        except Exception:
            msg = f"HTTP error {e.code}"
        return None, (jsonify({'error': msg}), e.code)
    except (TimeoutError, socket.timeout) as e:
        print(f"Gemini request timed out after {timeout}s: {e}", flush=True)
        return timeout_error
    except urllib.error.URLError as e:
        if isinstance(e.reason, (TimeoutError, socket.timeout)):
            print(f"Gemini request timed out after {timeout}s: {e}", flush=True)
            return timeout_error
        print(f"Security/Error connecting to external API: {e!r}", flush=True)
        return None, (jsonify({'error': 'An internal error occurred'}), 500)
    except Exception as e:
        # Sentinel: Log actual error but return generic message to avoid leaking internals
        print(f"Security/Error connecting to external API: {e!r}", flush=True)
        return None, (jsonify({'error': 'An internal error occurred'}), 500)


# Gemini is asked for a JSON reply in this shape when linking an actor to every Doctor.
ALL_DOCTORS_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "results": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "doctor": {"type": "STRING"},
                    "found": {"type": "BOOLEAN"},
                    "steps": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "actor": {"type": "STRING"},
                                "project": {"type": "STRING"},
                                "coStar": {"type": "STRING"},
                            },
                            "required": ["actor", "project", "coStar"],
                        },
                    },
                },
                "required": ["doctor", "found", "steps"],
            },
        }
    },
    "required": ["results"],
}

MAX_STEPS = 6
MAX_FIELD_LEN = 200


def _clean_text(value):
    return value.strip()[:MAX_FIELD_LEN] if isinstance(value, str) else ''


def parse_all_doctors_reply(text):
    """Turn Gemini's JSON reply into one result per Doctor, in DOCTOR_ACTORS order.

    Doctors Gemini left out, or gave an empty or over-long path for, are reported as not linked.
    """
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get('results'), list):
        return None

    by_doctor = {}
    for item in data['results']:
        if not isinstance(item, dict):
            continue
        doctor = _clean_text(item.get('doctor'))
        if doctor not in DOCTOR_ACTORS_SET or doctor in by_doctor:
            continue
        raw_steps = item.get('steps') if isinstance(item.get('steps'), list) else []
        steps = []
        for step in raw_steps:
            if not isinstance(step, dict):
                continue
            cleaned = {k: _clean_text(step.get(k)) for k in ('actor', 'project', 'coStar')}
            if all(cleaned.values()):
                steps.append(cleaned)
        found = item.get('found') is True and 0 < len(steps) <= MAX_STEPS
        by_doctor[doctor] = steps if found else []

    results = []
    for doctor in DOCTOR_ACTORS:
        steps = by_doctor.get(doctor, [])
        results.append({
            'doctor': doctor,
            'found': bool(steps),
            'degrees': len(steps) if steps else None,
            'steps': steps,
        })
    return results


@app.route('/api/connect-all', methods=['POST'])
def connect_all_doctors():
    """Try to link one actor to every Doctor, with the fewest steps found for each."""
    client_ip = request.remote_addr or 'unknown'
    if not check_rate_limit(client_ip):
        return jsonify({'error': 'Rate limit exceeded. Please try again later.'}), 429

    data = request.json
    if not data or not isinstance(data, dict):
        return jsonify({'error': 'Invalid or missing request body'}), 400

    start_actor = data.get('startActor', '')
    if not isinstance(start_actor, str) or len(start_actor) > 100:
        return jsonify({'error': 'Invalid input format or length exceeded'}), 400
    start_actor = start_actor.strip()
    if not start_actor:
        return jsonify({'error': 'Missing startActor'}), 400

    api_key = os.environ.get('GEMINI_API_KEY')
    if not api_key:
        return jsonify({'error': 'Server configuration error: API key missing'}), 500

    prompt = (
        f"For the actor \"{start_actor}\", find the SHORTEST connection path to EACH of these "
        f"{len(DOCTOR_ACTORS)} actors who played the Doctor in Doctor Who: {DOCTOR_ACTORS_STR}.\n"
        f"A step is a real film or television project that two actors both appeared in. "
        f"The first step starts with \"{start_actor}\" and the last step's coStar must be the Doctor. "
        f"Use at most {MAX_STEPS} steps per Doctor and prefer the fewest steps possible "
        f"(1 step means they worked together directly). "
        f"If \"{start_actor}\" is themselves one of the Doctors, use any shared project with each other Doctor "
        f"and return an empty steps list with found=false for themselves.\n"
        f"Only use connections you are confident are real. If you cannot find a path within "
        f"{MAX_STEPS} steps to a Doctor, set found to false and steps to an empty list.\n"
        f"Return one entry per Doctor, using the Doctor's name exactly as written above."
    )

    generation_config = {
        "responseMimeType": "application/json",
        "responseSchema": ALL_DOCTORS_SCHEMA,
    }
    if GEMINI_THINKING_LEVEL:
        generation_config["thinkingConfig"] = {"thinkingLevel": GEMINI_THINKING_LEVEL}
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": generation_config,
    }

    text, error = call_gemini(payload, api_key, GEMINI_ALL_TIMEOUT)
    if error:
        return error

    results = parse_all_doctors_reply(text)
    if results is None:
        print(f"Unparseable all-Doctors reply from Gemini: {text[:500]!r}", flush=True)
        return jsonify({'error': 'Unexpected response from AI service'}), 502

    linked = [r for r in results if r['found']]
    return jsonify({
        'startActor': start_actor,
        'results': results,
        'linkedCount': len(linked),
        'totalDoctors': len(DOCTOR_ACTORS),
        'allLinked': len(linked) == len(DOCTOR_ACTORS),
        'totalDegrees': sum(r['degrees'] for r in linked),
    })


if __name__ == '__main__':
    # Sentinel: Disabled debug=True to prevent RCE and info disclosure
    port = int(os.environ.get('PORT', 5005))
    host = os.environ.get('HOST', '127.0.0.1')
    app.run(debug=False, port=port, host=host)
