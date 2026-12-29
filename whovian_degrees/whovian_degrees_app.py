import os
import json
import urllib.request
import urllib.error
import socket
import time
import copy
import threading
from collections import OrderedDict
from flask import Flask, jsonify, request, render_template

try:
    import anthropic
except ImportError:  # Claude is optional: without the SDK only Gemini is offered
    anthropic = None

try:
    from sentry_setup import init_sentry
    from tmdb_check import verify_results
    import imdb_paths
except ModuleNotFoundError:
    from whovian_degrees.sentry_setup import init_sentry
    from whovian_degrees.tmdb_check import verify_results
    from whovian_degrees import imdb_paths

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
# Gemini answers 503 "model is overloaded" (or 429/500) when busy; those are retried after these
# pauses in seconds. Set GEMINI_FALLBACK_MODEL to try a different model on the last retry.
GEMINI_RETRY_CODES = {429, 500, 503}
GEMINI_RETRY_DELAYS = (2, 5)
GEMINI_FALLBACK_MODEL = os.environ.get('GEMINI_FALLBACK_MODEL', '').strip()

# Gemini prices in US dollars per million tokens, used only to log what each request
# roughly cost. "Thinking" tokens are billed as output. Defaults are Gemini 3.6 Flash's
# standard paid-tier prices from January 2027; override if Google changes them.
GEMINI_PRICE_INPUT_PER_M = float(os.environ.get('GEMINI_PRICE_INPUT_PER_M', '1.50'))
GEMINI_PRICE_OUTPUT_PER_M = float(os.environ.get('GEMINI_PRICE_OUTPUT_PER_M', '7.50'))
USAGE_TOTALS = {'requests': 0, 'input': 0, 'output': 0, 'cost': 0.0}
USAGE_LOCK = threading.Lock()

# Finished searches are remembered so repeating one does not ask Gemini again.
# The cache lives in memory, so it empties whenever the server restarts.
CACHE_TTL = float(os.environ.get('WHOVIAN_CACHE_HOURS', '24')) * 3600
CACHE_MAX_ENTRIES = 500
RESULT_CACHE = OrderedDict()
CACHE_LOCK = threading.Lock()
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

@app.route('/api/ai-options')
def ai_options():
    """Which AI services this server can ask, so the page can offer a choice."""
    providers = available_providers()
    return jsonify({
        'providers': [{'id': p, 'name': AI_PROVIDER_NAMES[p]} for p in providers],
        'default': providers[0] if providers else None,
    })


def requested_ai(data):
    """The 'ai' field of a request: None, 'gemini' or 'claude'. Returns (value, error_response)."""
    ai = data.get('ai')
    if ai is None or ai == '':
        return None, None
    if not isinstance(ai, str) or ai not in AI_PROVIDERS:
        return None, (jsonify({'error': 'Invalid ai. Must be "gemini" or "claude"'}), 400)
    return ai, None


@app.route('/api/connect', methods=['POST'])
def connect_actors():
    """Link an actor to one chosen Doctor."""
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

    ai, error = requested_ai(data)
    if error:
        return error

    results, error = find_paths(start_actor, [target_doctor], GEMINI_TIMEOUT, ai)
    if error:
        return error
    result = results[0]
    return jsonify({
        'startActor': start_actor,
        'result': result,
        'tmdbChecked': result['verification'] != 'unchecked',
        'connectionPath': '\n'.join(
            f"{st['actor']} was in \"{st['project']}\" with {st['coStar']}." for st in result['steps']
        ) or 'No direct path found within 6 steps.',
    })


def _cache_key(start_actor, doctors, provider='gemini'):
    return (' '.join(start_actor.casefold().split()), tuple(doctors), provider)


def cache_get(start_actor, doctors, provider='gemini'):
    """A copy of the remembered results for this search, or None.

    A one-Doctor search can also be answered from an earlier all-Doctors search."""
    keys = [_cache_key(start_actor, doctors, provider)]
    if len(doctors) == 1:
        keys.append(_cache_key(start_actor, DOCTOR_ACTORS, provider))
    now = time.time()
    with CACHE_LOCK:
        for key in keys:
            entry = RESULT_CACHE.get(key)
            if entry is None:
                continue
            stored_at, results = entry
            if now - stored_at > CACHE_TTL:
                del RESULT_CACHE[key]
                continue
            RESULT_CACHE.move_to_end(key)
            wanted = [r for r in results if r['doctor'] in doctors]
            if len(wanted) == len(doctors):
                return copy.deepcopy(wanted)
    return None


def cache_put(start_actor, doctors, results, provider='gemini'):
    key = _cache_key(start_actor, doctors, provider)
    with CACHE_LOCK:
        RESULT_CACHE[key] = (time.time(), copy.deepcopy(results))
        RESULT_CACHE.move_to_end(key)
        while len(RESULT_CACHE) > CACHE_MAX_ENTRIES:
            RESULT_CACHE.popitem(last=False)


def find_paths(start_actor, doctors, timeout, provider=None):
    """Find the shortest path from start_actor to each of doctors, then check each step
    on TMDB. Returns (results, None) or (None, flask_error_response).

    Paths come from the IMDb map when it is loaded and knows the actor; the AI (provider:
    'gemini' or 'claude', else the server's default) is asked only for the Doctors the map
    can't reach, or for actors it doesn't know. Results are remembered for CACHE_TTL, so a
    repeated search costs nothing."""
    provider = choose_provider(provider)
    cached = cache_get(start_actor, doctors, provider)
    if cached is not None:
        print(f"Answered from cache ({len(doctors)} Doctor{'s' if len(doctors) != 1 else ''}); "
              f"no AI request needed", flush=True)
        return cached, None

    imdb_map = imdb_paths.current()
    results = imdb_map.find(start_actor, doctors, MAX_STEPS) if imdb_map else None
    if results is None:
        results, error = ask_ai(start_actor, doctors, timeout, provider)
        if error:
            return None, error
    else:
        missing = [r['doctor'] for r in results if not r['found']]
        print(f"Answered from IMDb map: {len(doctors) - len(missing)} of {len(doctors)} "
              f"Doctor{'s' if len(doctors) != 1 else ''}"
              + (f"; asking {AI_PROVIDER_NAMES[provider]} for {len(missing)}" if missing
                 else "; no AI request needed"),
              flush=True)
        if missing:
            extra, error = ask_ai(start_actor, missing, timeout, provider)
            if extra:
                by_doctor = {r['doctor']: r for r in extra}
                results = [by_doctor.get(r['doctor'], r) if not r['found'] else r for r in results]
            # If the AI fails here, the IMDb paths are still worth showing.

    tmdb_key = os.environ.get('TMDB_API_KEY')
    tmdb_error = verify_results(results, start_actor, tmdb_key)
    if tmdb_error:
        print(f"TMDB check skipped: {tmdb_error}", flush=True)
    # Don't remember results whose TMDB check failed for a passing reason (TMDB down or slow).
    if not tmdb_error or not tmdb_key:
        cache_put(start_actor, doctors, results, provider)
    return results, None


def build_prompt(start_actor, doctors):
    doctor_list = ', '.join(doctors)
    prompt = (
        f"For the actor \"{start_actor}\", find the SHORTEST connection path to EACH of these "
        f"actors who played the Doctor in Doctor Who: {doctor_list}.\n"
        f"A step is a real film or television project that two actors both appeared in as cast. "
        f"The first step's actor is \"{start_actor}\", each step's actor is the previous step's coStar, "
        f"and the last step's coStar must be the Doctor. "
        f"Use at most {MAX_STEPS} steps per Doctor and prefer the fewest steps possible "
        f"(1 step means they acted together directly). Use each person's full credited name.\n"
        f"If \"{start_actor}\" is that Doctor, set found to false and steps to an empty list.\n"
        f"Only use connections you are confident are real. If you cannot find a path within "
        f"{MAX_STEPS} steps to a Doctor, set found to false and steps to an empty list.\n"
        f"Return one entry per Doctor, using the Doctor's name exactly as written above."
    )
    return prompt


def ask_ai(start_actor, doctors, timeout, provider):
    """Ask the chosen AI for the shortest path from start_actor to each of doctors.
    Returns (results, None) or (None, flask_error_response)."""
    prompt = build_prompt(start_actor, doctors)
    if provider == 'claude':
        text, error = call_claude(prompt, timeout)
    else:
        text, error = ask_gemini_text(prompt, timeout)
    if error:
        return None, error

    results = parse_all_doctors_reply(text, doctors)
    if results is None:
        print(f"Unparseable reply from {AI_PROVIDER_NAMES[provider]}: {text[:500]!r}", flush=True)
        return None, (jsonify({'error': 'Unexpected response from AI service'}), 502)
    for r in results:
        r['source'] = provider
    return results, None


def ask_gemini_text(prompt, timeout):
    """Send the prompt to Gemini. Returns (reply text, None) or (None, flask_error_response)."""
    api_key = os.environ.get('GEMINI_API_KEY')
    if not api_key:
        return None, (jsonify({'error': 'Server configuration error: API key missing'}), 500)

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

    return call_gemini(payload, api_key, timeout)


class GeminiTimeout(Exception):
    pass


def _gemini_attempt(model, payload, api_key, timeout):
    """One request to Gemini. Returns (reply text or None, usageMetadata dict).
    Raises urllib.error.HTTPError, GeminiTimeout or other errors."""
    # Sentinel: Pass API key via header instead of URL query string to prevent credential leakage in HTTP request logs
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'Content-Type': 'application/json',
            'x-goog-api-key': api_key
        },
        method='POST'
    )
    try:
        # Sentinel: Add timeout to prevent DoS from hanging external API calls
        # URL is built from a hard-coded https:// constant, so B310 (file:/custom schemes) does not apply.
        with urllib.request.urlopen(req, timeout=timeout) as response:  # nosec B310
            result = json.loads(response.read().decode('utf-8'))
    except (TimeoutError, socket.timeout) as e:
        raise GeminiTimeout(str(e)) from e
    except urllib.error.HTTPError:
        raise
    except urllib.error.URLError as e:
        if isinstance(e.reason, (TimeoutError, socket.timeout)):
            raise GeminiTimeout(str(e)) from e
        raise

    usage = result.get('usageMetadata') if isinstance(result.get('usageMetadata'), dict) else {}
    if 'candidates' in result and len(result['candidates']) > 0:
        parts = result['candidates'][0].get('content', {}).get('parts', [])
        if parts:
            return parts[0].get('text', ''), usage
    return None, usage


def record_usage(usage):
    """Add one Gemini reply's token counts to the running totals. Returns a short log string."""
    def count(name):
        value = usage.get(name, 0)
        return value if isinstance(value, int) and value >= 0 else 0

    prompt, answer, thinking = count('promptTokenCount'), count('candidatesTokenCount'), count('thoughtsTokenCount')
    output = answer + thinking
    cost = (prompt * GEMINI_PRICE_INPUT_PER_M + output * GEMINI_PRICE_OUTPUT_PER_M) / 1_000_000
    return _add_usage(prompt, output, cost,
                      f"tokens: {prompt:,} in, {answer:,} out, {thinking:,} thinking, about ${cost:.4f}")


def record_claude_usage(model, usage):
    """Add one Claude reply's token counts (thinking is part of output) to the running totals."""
    def count(name):
        value = getattr(usage, name, 0)
        return value if isinstance(value, int) and value >= 0 else 0

    prompt = count('input_tokens') + count('cache_read_input_tokens') + count('cache_creation_input_tokens')
    output = count('output_tokens')
    price_in, price_out = CLAUDE_PRICES.get(model, CLAUDE_PRICES.get(CLAUDE_MODEL, (4.00, 20.00)))
    cost = (prompt * price_in + output * price_out) / 1_000_000
    return _add_usage(prompt, output, cost,
                      f"tokens: {prompt:,} in, {output:,} out (thinking included), about ${cost:.4f}")


def _add_usage(prompt, output, cost, summary):
    with USAGE_LOCK:
        USAGE_TOTALS['requests'] += 1
        USAGE_TOTALS['input'] += prompt
        USAGE_TOTALS['output'] += output
        USAGE_TOTALS['cost'] += cost
        totals = dict(USAGE_TOTALS)
    return f"{summary}; since server start: {totals['requests']} requests, about ${totals['cost']:.2f}"


_CLAUDE_CLIENTS = {}


def _claude_client(api_key, timeout):
    """One SDK client per key and timeout, reused so connections are kept open."""
    key = (api_key, timeout)
    client = _CLAUDE_CLIENTS.get(key)
    if client is None:
        client = anthropic.Anthropic(api_key=api_key, timeout=float(timeout), max_retries=CLAUDE_MAX_RETRIES)
        _CLAUDE_CLIENTS[key] = client
    return client


def call_claude(prompt, timeout):
    """Ask Claude for the JSON reply. Returns (text, None) on success or (None, flask_error_response)."""
    api_key = os.environ.get('ANTHROPIC_API_KEY')
    if anthropic is None or not api_key:
        return None, (jsonify({'error': 'Server configuration error: Claude is not set up'}), 500)

    request_args = {
        'model': CLAUDE_MODEL,
        'max_tokens': CLAUDE_MAX_TOKENS,
        'messages': [{'role': 'user', 'content': prompt}],
        'output_config': {
            'effort': CLAUDE_EFFORT,
            'format': {'type': 'json_schema', 'schema': CLAUDE_SCHEMA},
        },
    }
    client = _claude_client(api_key, timeout)
    started = time.monotonic()
    try:
        if CLAUDE_MODEL in CLAUDE_SERVER_FALLBACK_MODELS:
            # If a safety check declines the request, it is re-run on the model Anthropic
            # recommends for that case, inside the same call.
            response = client.beta.messages.create(
                betas=['server-side-fallback-2026-07-01'], fallbacks='default', **request_args)
        else:
            response = client.messages.create(**request_args)
    except anthropic.APITimeoutError:
        print(f"Claude request timed out after {timeout}s ({CLAUDE_MODEL})", flush=True)
        return None, (jsonify({'error': 'The AI service took too long to respond. Please try again.'}), 504)
    except anthropic.RateLimitError as e:
        print(f"Claude {CLAUDE_MODEL} rate limited (HTTP 429): {e.message[:200]}", flush=True)
        return None, (jsonify({'error': "Claude's usage limit has been reached for now. Please try again in a minute."}), 503)
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
        print(f"Claude refused the API key (HTTP {e.status_code}): {e.message[:200]}", flush=True)
        return None, (jsonify({'error': 'Server configuration error: Claude API key was refused'}), 500)
    except anthropic.InternalServerError as e:  # 5xx, including 529 overloaded
        print(f"Claude {CLAUDE_MODEL} answered HTTP {e.status_code}: {e.message[:200]}", flush=True)
        return None, (jsonify({'error': 'The AI service is busy right now. Please try again in a minute.'}), 503)
    except anthropic.APIStatusError as e:
        print(f"Claude {CLAUDE_MODEL} answered HTTP {e.status_code}: {e.message[:300]}", flush=True)
        return None, (jsonify({'error': 'Unexpected response from AI service'}), 502)
    except anthropic.APIConnectionError as e:
        print(f"Could not reach Claude: {e!r}", flush=True)
        return None, (jsonify({'error': 'The AI service could not be reached. Please try again.'}), 503)

    served_by = getattr(response, 'model', None) or CLAUDE_MODEL
    print(f"Claude {served_by} answered in {time.monotonic() - started:.1f}s, stop: {response.stop_reason}; "
          f"{record_claude_usage(served_by, response.usage)}", flush=True)

    if response.stop_reason == 'refusal':
        details = getattr(response, 'stop_details', None)
        print(f"Claude declined: {getattr(details, 'category', None)!r}", flush=True)
        return None, (jsonify({'error': 'The AI declined to answer this one. Please try another actor.'}), 502)
    if response.stop_reason != 'end_turn':  # max_tokens, schema_enforcement_failed, ...
        return None, (jsonify({'error': 'Unexpected response from AI service'}), 502)
    text = next((b.text for b in reversed(response.content) if getattr(b, 'type', None) == 'text'), None)
    if not text:
        return None, (jsonify({'error': 'Unexpected response from AI service'}), 502)
    return text, None


def call_gemini(payload, api_key, timeout):
    """Send payload to Gemini. Returns (text, None) on success or (None, flask_error_response).

    Gemini often answers 503 ("model is overloaded") or 429 when busy. Those are retried
    after GEMINI_RETRY_DELAYS, the last retry on GEMINI_FALLBACK_MODEL if one is set.
    A timeout is not retried: the person has already waited the whole timeout.
    """
    attempts = len(GEMINI_RETRY_DELAYS) + 1
    for attempt in range(attempts):
        last = attempt == attempts - 1
        model = GEMINI_FALLBACK_MODEL if (last and attempt > 0 and GEMINI_FALLBACK_MODEL) else GEMINI_MODEL
        started = time.monotonic()
        try:
            text, usage = _gemini_attempt(model, payload, api_key, timeout)
        except urllib.error.HTTPError as e:
            error_body = e.read().decode('utf-8', 'replace')
            try:
                msg = json.loads(error_body).get('error', {}).get('message', 'AI service error')
            except Exception:
                msg = f"HTTP error {e.code}"
            print(f"Gemini {model} answered HTTP {e.code} after {time.monotonic() - started:.1f}s "
                  f"(attempt {attempt + 1}/{attempts}): {msg[:200]}", flush=True)
            if e.code in GEMINI_RETRY_CODES and not last:
                time.sleep(GEMINI_RETRY_DELAYS[attempt])
                continue
            if e.code == 429:
                return None, (jsonify({'error': "Gemini's usage limit has been reached for now. Please try again in a minute."}), 503)
            if e.code in GEMINI_RETRY_CODES:
                return None, (jsonify({'error': 'The AI service is busy right now. Please try again in a minute.'}), 503)
            return None, (jsonify({'error': msg}), e.code)
        except GeminiTimeout as e:
            print(f"Gemini request timed out after {timeout}s ({model}): {e}", flush=True)
            return None, (jsonify({'error': 'The AI service took too long to respond. Please try again.'}), 504)
        except Exception as e:
            # Sentinel: Log actual error but return generic message to avoid leaking internals
            print(f"Security/Error connecting to external API: {e!r}", flush=True)
            return None, (jsonify({'error': 'An internal error occurred'}), 500)

        print(f"Gemini {model} answered in {time.monotonic() - started:.1f}s (attempt {attempt + 1}/{attempts}); "
              f"{record_usage(usage)}", flush=True)
        if text is None:
            return None, (jsonify({'error': 'Unexpected response from AI service'}), 502)
        return text, None


# Claude (Anthropic) can be offered as well as, or instead of, Gemini.
AI_PROVIDERS = ('gemini', 'claude')
AI_PROVIDER_NAMES = {'gemini': 'Google Gemini', 'claude': 'Claude (Anthropic)'}
CLAUDE_MODEL = os.environ.get('CLAUDE_MODEL', 'claude-opus-5-6').strip()
# How hard Claude thinks: low, medium (default), high, xhigh or max. Lower is faster and cheaper.
CLAUDE_EFFORT = os.environ.get('CLAUDE_EFFORT', 'medium').strip().lower()
CLAUDE_MAX_TOKENS = 16000
# The SDK retries overloads and rate limits itself; keep it to one retry so a player isn't
# left waiting for several timeouts in a row.
CLAUDE_MAX_RETRIES = 1
# Models that can retry a declined request on another model inside the same call.
CLAUDE_SERVER_FALLBACK_MODELS = {
    'claude-opus-5-6', 'claude-opus-5-5', 'claude-opus-5', 'claude-sonnet-5-6', 'claude-sonnet-5-5',
    'claude-fable-5-2', 'claude-fable-5-1',
}
# US dollars per million tokens (input, output), only to estimate cost in the log.
CLAUDE_PRICES = {
    'claude-opus-5-6': (4.00, 20.00), 'claude-opus-5-5': (4.00, 20.00), 'claude-opus-5': (5.00, 25.00),
    'claude-sonnet-5-6': (2.00, 10.00), 'claude-sonnet-5-5': (2.00, 10.00), 'claude-sonnet-5': (2.00, 10.00),
    'claude-haiku-5-5': (0.10, 0.50), 'claude-opus-4-8': (5.00, 25.00),
}


def available_providers():
    """The AI services this server has keys for, in order of preference."""
    found = []
    if os.environ.get('GEMINI_API_KEY'):
        found.append('gemini')
    if anthropic is not None and os.environ.get('ANTHROPIC_API_KEY'):
        found.append('claude')
    default = (os.environ.get('WHOVIAN_AI_PROVIDER') or '').strip().lower()
    if default in found:
        found.remove(default)
        found.insert(0, default)
    return found


def choose_provider(requested=None):
    """The provider to ask: the one requested if it's set up, else the server's default."""
    providers = available_providers()
    if requested in providers:
        return requested
    return providers[0] if providers else 'gemini'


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

# The same reply shape as standard JSON Schema, for Claude's structured outputs.
_STEP_SCHEMA = {
    "type": "object",
    "properties": {"actor": {"type": "string"}, "project": {"type": "string"}, "coStar": {"type": "string"}},
    "required": ["actor", "project", "coStar"],
    "additionalProperties": False,
}
CLAUDE_SCHEMA = {
    "type": "object",
    "properties": {
        "results": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "doctor": {"type": "string"},
                    "found": {"type": "boolean"},
                    "steps": {"type": "array", "items": _STEP_SCHEMA},
                },
                "required": ["doctor", "found", "steps"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["results"],
    "additionalProperties": False,
}

MAX_STEPS = 6
MAX_FIELD_LEN = 200


def _clean_text(value):
    return value.strip()[:MAX_FIELD_LEN] if isinstance(value, str) else ''


def parse_all_doctors_reply(text, doctors=DOCTOR_ACTORS):
    """Turn Gemini's JSON reply into one result per Doctor, in the order of doctors.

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
        if doctor not in doctors or doctor in by_doctor:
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
    for doctor in doctors:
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

    ai, error = requested_ai(data)
    if error:
        return error

    results, error = find_paths(start_actor, DOCTOR_ACTORS, GEMINI_ALL_TIMEOUT, ai)
    if error:
        return error

    linked = [r for r in results if r['found']]
    verified = [r for r in linked if r['verification'] == 'verified']
    return jsonify({
        'startActor': start_actor,
        'results': results,
        'linkedCount': len(linked),
        'verifiedCount': len(verified),
        'tmdbChecked': any(r['verification'] != 'unchecked' for r in linked),
        'totalDoctors': len(DOCTOR_ACTORS),
        'allLinked': len(linked) == len(DOCTOR_ACTORS),
        'allVerified': len(verified) == len(DOCTOR_ACTORS),
        'totalDegrees': sum(r['degrees'] for r in linked),
    })


if __name__ == '__main__':
    # Sentinel: Disabled debug=True to prevent RCE and info disclosure
    port = int(os.environ.get('PORT', 5005))
    host = os.environ.get('HOST', '127.0.0.1')
    imdb_paths.start_loading()
    app.run(debug=False, port=port, host=host)
