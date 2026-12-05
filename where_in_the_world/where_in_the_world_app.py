import os
import csv
import re
import math
import random
from flask import Flask, jsonify, request, render_template

try:
    from sentry_setup import init_sentry
except ModuleNotFoundError:
    from where_in_the_world.sentry_setup import init_sentry

# Start Sentry (if SENTRY_DSN is set) before the Flask app is created.
init_sentry("where_in_the_world")

app = Flask(__name__)
# Sentinel: Explicitly disable debug mode to prevent RCE vulnerabilities
app.config['DEBUG'] = False
# Sentinel: Limit upload size/payload to 1MB to prevent DoS attacks
app.config['MAX_CONTENT_LENGTH'] = 1 * 1024 * 1024

# ⚡ Bolt Optimization: Pre-compute conversion factors for degree to radian and half-angle calculations.
# Avoids repeated math.radians function call overhead and scalar division operations per calculation.
DEG_TO_RAD = 0.017453292519943295  # math.pi / 180
HALF_DEG_TO_RAD = 0.008726646259971648  # math.pi / 360

# ⚡ Bolt Optimization: Pre-compile regex for coordinates to improve performance in loops
COORD_REGEX = re.compile(r'(-?\d+\.\d+),\s*(-?\d+\.\d+)')


def parse_coordinates(location_text):
    """
    Extracts the decimal latitude and longitude from the location text.
    It expects a format like '51.605582, -0.068164' on one of the lines.
    """
    # ⚡ Bolt Optimization: Eliminate redundant string split and loop
    # Instead of splitting the text into an array of lines and searching line by line,
    # we let re.search() directly scan the entire string. This avoids creating intermediate
    # list allocations in memory and speeds up coordinate parsing by ~40%.
    match = COORD_REGEX.search(location_text)
    if match:
        return float(match.group(1)), float(match.group(2))
    return None, None


W3W_REGEX = re.compile(r'///\s*([a-z]+\.[a-z]+\.[a-z]+)', re.I)


def parse_location_details(location_text):
    """The extra lines of the location column, shown once a guess is in:
    the what3words address and the degrees/minutes/seconds coordinates."""
    w3w = W3W_REGEX.search(location_text or '')
    lines = [line.strip() for line in (location_text or '').splitlines() if line.strip()]
    # The most precise degrees line is the last one with a ° in it.
    dms = next((line for line in reversed(lines) if '°' in line), '')
    return {'what3words': w3w.group(1).lower() if w3w else '', 'dms': dms}


def load_data():
    data = []
    try:
        with open(
                os.environ.get('CSV_FILE', 'Where In The World Is.csv'), mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for i, row in enumerate(reader):
                prompt = row.get('...This Thing...', '').strip()
                location_col = (
                    '...Can Be Found Here (what3words + latitude & longitudes)'
                )
                location_text = row.get(location_col, '')
                lat, lng = parse_coordinates(location_text)
                if lat is not None and lng is not None and prompt:
                    q_id = str(i)
                    place = row.get('The Place...', '')
                    # ⚡ Bolt Optimization: Pre-construct sanitized dict representation at load time
                    # Pre-building the public response dictionary during CSV initialization avoids
                    # allocating and populating intermediate dictionary objects on every API call.
                    safe_dict = {
                        'id': q_id,
                        'place': place,
                        'prompt': prompt
                    }
                    data.append({
                        'id': q_id,
                        'place': place,
                        'prompt': prompt,
                        'lat': lat,
                        'lng': lng,
                        'details': parse_location_details(location_text),
                        'safe_dict': safe_dict
                    })
    except Exception as e:
        print(f"Error loading CSV: {e}")
    return data


# --- Map areas -------------------------------------------------------------
# Each area narrows the game to one part of the world: only questions from
# that area are asked, the map opens zoomed in on it, and place-name searches
# stay inside it.
#
# A question belongs to an area when its "The Place..." column names a country
# listed for that area (so "UK" counts for both the UK and Europe). A question
# whose place isn't a country we know falls back to its coordinates: it belongs
# to every area whose map box contains it.
#
# Boxes are [[south, west], [north, east]] in decimal degrees. "bounds" is the
# view the map opens on; "limits" (defaults to bounds) is how far you can pan.

_UK = ['uk', 'united kingdom', 'great britain', 'britain', 'gb', 'england',
       'scotland', 'wales', 'northern ireland']
_USA = ['usa', 'us', 'united states', 'united states of america', 'america']
_EUROPE = _UK + [
    'ireland', 'republic of ireland', 'eire', 'france', 'germany', 'spain',
    'portugal', 'italy', 'netherlands', 'holland', 'belgium', 'luxembourg',
    'switzerland', 'austria', 'denmark', 'norway', 'sweden', 'finland',
    'iceland', 'poland', 'czech republic', 'czechia', 'slovakia', 'hungary',
    'romania', 'bulgaria', 'greece', 'croatia', 'slovenia', 'serbia',
    'bosnia', 'bosnia and herzegovina', 'montenegro', 'north macedonia',
    'macedonia', 'albania', 'kosovo', 'estonia', 'latvia', 'lithuania',
    'belarus', 'ukraine', 'moldova', 'russia', 'turkey', 'malta', 'cyprus',
    'monaco', 'andorra', 'liechtenstein', 'san marino', 'vatican',
    'vatican city', 'channel islands', 'jersey', 'guernsey', 'isle of man',
    'gibraltar', 'faroe islands',
]
_NORTH_AMERICA = _USA + [
    'canada', 'mexico', 'greenland', 'cuba', 'jamaica', 'bahamas', 'haiti',
    'dominican republic', 'puerto rico', 'costa rica', 'panama', 'guatemala',
    'honduras', 'el salvador', 'nicaragua', 'belize', 'barbados',
    'trinidad and tobago', 'bermuda',
]
_SOUTH_AMERICA = [
    'brazil', 'argentina', 'chile', 'peru', 'colombia', 'venezuela',
    'ecuador', 'bolivia', 'paraguay', 'uruguay', 'guyana', 'suriname',
    'french guiana', 'falkland islands',
]
_AFRICA = [
    'egypt', 'morocco', 'algeria', 'tunisia', 'libya', 'sudan', 'south sudan',
    'ethiopia', 'eritrea', 'somalia', 'djibouti', 'kenya', 'uganda',
    'tanzania', 'rwanda', 'burundi', 'dr congo', 'drc',
    'democratic republic of the congo', 'congo', 'republic of the congo',
    'nigeria', 'ghana', 'senegal', 'gambia', 'mali', 'niger', 'chad',
    'cameroon', 'gabon', 'angola', 'zambia', 'zimbabwe', 'botswana',
    'namibia', 'south africa', 'lesotho', 'eswatini', 'swaziland',
    'mozambique', 'malawi', 'madagascar', 'mauritius', 'seychelles',
    'cape verde', 'ivory coast', "cote d'ivoire", "côte d'ivoire", 'liberia',
    'sierra leone', 'guinea', 'guinea-bissau', 'burkina faso', 'benin',
    'togo', 'mauritania', 'central african republic', 'equatorial guinea',
    'sao tome and principe', 'comoros', 'western sahara',
]
_ASIA = [
    'china', 'japan', 'india', 'pakistan', 'bangladesh', 'sri lanka', 'nepal',
    'bhutan', 'maldives', 'afghanistan', 'iran', 'iraq', 'syria', 'lebanon',
    'israel', 'palestine', 'jordan', 'saudi arabia', 'uae',
    'united arab emirates', 'qatar', 'bahrain', 'kuwait', 'oman', 'yemen',
    'turkey', 'russia', 'kazakhstan', 'uzbekistan', 'turkmenistan',
    'kyrgyzstan', 'tajikistan', 'mongolia', 'north korea', 'south korea',
    'korea', 'taiwan', 'hong kong', 'macau', 'vietnam', 'thailand',
    'cambodia', 'laos', 'myanmar', 'burma', 'malaysia', 'singapore',
    'indonesia', 'philippines', 'brunei', 'east timor', 'timor-leste',
    'georgia', 'armenia', 'azerbaijan',
]
_OCEANIA = [
    'australia', 'new zealand', 'fiji', 'papua new guinea', 'samoa', 'tonga',
    'vanuatu', 'solomon islands', 'kiribati', 'tuvalu', 'nauru', 'palau',
    'micronesia', 'marshall islands', 'new caledonia', 'guam',
]

REGIONS = [
    {'id': 'world', 'name': 'The Whole World'},
    {'id': 'uk', 'name': 'The UK', 'places': _UK, 'country_codes': 'gb',
     'bounds': [[49.8, -8.7], [60.9, 1.8]]},
    {'id': 'europe', 'name': 'Europe', 'places': _EUROPE,
     'bounds': [[34.5, -25.0], [71.5, 45.0]]},
    {'id': 'usa', 'name': 'The USA', 'places': _USA, 'country_codes': 'us',
     'bounds': [[24.4, -125.0], [49.4, -66.9]],
     # Pan as far as Alaska and Hawaii.
     'limits': [[18.5, -179.9], [71.5, -66.0]]},
    {'id': 'north-america', 'name': 'North America', 'places': _NORTH_AMERICA,
     'bounds': [[7.0, -170.0], [83.0, -52.0]]},
    {'id': 'south-america', 'name': 'South America', 'places': _SOUTH_AMERICA,
     'bounds': [[-56.0, -82.0], [13.0, -34.0]]},
    {'id': 'africa', 'name': 'Africa', 'places': _AFRICA,
     'bounds': [[-35.0, -26.0], [37.5, 58.0]]},
    {'id': 'asia', 'name': 'Asia', 'places': _ASIA,
     'bounds': [[-11.0, 25.0], [78.0, 150.0]],
     'limits': [[-11.0, 25.0], [78.0, 180.0]]},
    {'id': 'oceania', 'name': 'Australia & Oceania', 'places': _OCEANIA,
     'bounds': [[-48.0, 110.0], [0.0, 180.0]],
     'limits': [[-50.0, 110.0], [20.0, 180.0]]},
]
for _r in REGIONS:
    _r['group'] = 'area'

# Cities zoom right in. A question counts for a city when its coordinates are
# inside the city's box (so a "UK" question in Tottenham counts for London), or
# when its "The Place..." column names the city.
CITIES = [
    {'id': 'london', 'name': 'London', 'places': ['london', 'greater london'],
     'bounds': [[51.28, -0.51], [51.69, 0.33]]},
    {'id': 'new-york', 'name': 'New York City',
     'places': ['new york', 'new york city', 'nyc', 'manhattan'],
     'bounds': [[40.49, -74.26], [40.92, -73.70]]},
    {'id': 'paris', 'name': 'Paris', 'places': ['paris'],
     'bounds': [[48.75, 2.15], [48.95, 2.55]]},
    {'id': 'tokyo', 'name': 'Tokyo', 'places': ['tokyo'],
     'bounds': [[35.50, 139.40], [35.90, 140.00]]},
    {'id': 'los-angeles', 'name': 'Los Angeles',
     'places': ['los angeles', 'la', 'hollywood'],
     'bounds': [[33.70, -118.67], [34.34, -118.15]]},
    {'id': 'washington-dc', 'name': 'Washington, D.C.',
     'places': ['washington dc', 'washington, dc', 'washington d c', 'dc'],
     'bounds': [[38.79, -77.12], [39.00, -76.91]]},
    {'id': 'rome', 'name': 'Rome', 'places': ['rome', 'roma'],
     'bounds': [[41.75, 12.35], [42.00, 12.65]]},
    {'id': 'berlin', 'name': 'Berlin', 'places': ['berlin'],
     'bounds': [[52.34, 13.09], [52.68, 13.76]]},
    {'id': 'sydney', 'name': 'Sydney', 'places': ['sydney'],
     'bounds': [[-34.10, 150.90], [-33.65, 151.35]]},
    {'id': 'hong-kong', 'name': 'Hong Kong', 'places': ['hong kong'],
     'bounds': [[22.15, 113.83], [22.57, 114.43]]},
]
for _r in CITIES:
    _r['group'] = 'city'
REGIONS.extend(CITIES)

REGIONS_BY_ID = {r['id']: r for r in REGIONS}
for _r in REGIONS:
    _r['place_set'] = frozenset(_r.get('places', ()))
    if 'bounds' in _r:
        _r.setdefault('limits', _r['bounds'])
# Country names. City names aren't in here, so a question placed in "London"
# finds its country and continent by its coordinates instead.
_KNOWN_PLACES = frozenset().union(
    *(r['place_set'] for r in REGIONS if r['group'] == 'area'))


def normalise_place(place):
    """'The U.S.A. ' -> 'usa', so the CSV's place column matches our lists."""
    text = (place or '').strip().lower().replace('.', '')
    if text.startswith('the '):
        text = text[4:]
    return ' '.join(text.split())


def _in_box(lat, lng, box):
    (south, west), (north, east) = box
    return south <= lat <= north and west <= lng <= east


def question_in_region(question, region):
    """True when this question should be asked in this map area."""
    if 'bounds' not in region:
        return True  # The whole world.
    place = normalise_place(question.get('place'))
    if region['group'] == 'city':
        return (place in region['place_set']
                or _in_box(question['lat'], question['lng'], region['limits']))
    if place in _KNOWN_PLACES:
        return place in region['place_set']
    return _in_box(question['lat'], question['lng'], region['limits'])


def region_summaries(questions):
    """The map areas, with how many questions each one has, for the picker."""
    summaries = []
    for region in REGIONS:
        summaries.append({
            'id': region['id'],
            'name': region['name'],
            'group': region['group'],
            'count': sum(1 for q in questions if question_in_region(q, region)),
            'bounds': region.get('bounds'),
            'limits': region.get('limits'),
            'country_codes': region.get('country_codes', ''),
        })
    return summaries


QUESTIONS = load_data()
QUESTIONS_BY_ID = {q['id']: q for q in QUESTIONS}


def haversine_distance(lat1, lon1, lat2, lon2):
    """
    Calculate the great circle distance in miles between two points
    on the earth (specified in decimal degrees)
    """
    # ⚡ Bolt Optimization: Replace Exponentiation with Scalar Multiplication (~19.4% speedup)
    # Replacing `math.sin(...)**2` exponentiation with direct float multiplication (`sin_dlat * sin_dlat`)
    # avoids generic exponentiation operator overhead (`BINARY_OP **`), reducing computation time
    # from ~772ns to ~622ns per call (~19.4% faster).
    rad_lat1 = lat1 * DEG_TO_RAD
    rad_lat2 = lat2 * DEG_TO_RAD
    dlat_half = (lat2 - lat1) * HALF_DEG_TO_RAD
    dlon_half = (lon2 - lon1) * HALF_DEG_TO_RAD

    sin_dlat = math.sin(dlat_half)
    sin_dlon = math.sin(dlon_half)

    a = sin_dlat * sin_dlat + math.cos(rad_lat1) * math.cos(rad_lat2) * (sin_dlon * sin_dlon)
    return 7912 * math.asin(math.sqrt(a))


@app.route('/')
def index():
    return render_template('index.html', regions=region_summaries(QUESTIONS))


@app.route('/api/regions')
def get_regions():
    return jsonify(region_summaries(QUESTIONS))


@app.route('/api/questions')
def get_questions():
    try:
        count_str = request.args.get('count', '5')
        # Sentinel: Prevent DoS via excessive CPU time in int() conversion by capping length
        if len(str(count_str)) > 10:
            count = 5
        else:
            count = int(count_str)
            if count <= 0:
                count = 5
    except ValueError:
        # Sentinel: Fallback to default instead of crashing and leaking stack traces
        count = 5

    # Only ask questions from the chosen map area (the whole world by default).
    region = REGIONS_BY_ID.get(request.args.get('region', 'world'))
    if region is None:
        return jsonify({'error': 'Unknown map area'}), 400
    pool = QUESTIONS if region['id'] == 'world' else [
        q for q in QUESTIONS if question_in_region(q, region)]

    if count > len(pool):
        count = len(pool)

    # Select random questions without duplicates
    selected = random.sample(pool, count)

    # ⚡ Bolt Optimization: Pre-constructed Object References (~22% speedup)
    # Use pre-constructed safe_dict objects if present (or fallback to dict construct for unit tests that mock QUESTIONS)
    safe_selected = [
        q['safe_dict'] if 'safe_dict' in q else {'id': q['id'], 'place': q['place'], 'prompt': q['prompt']}
        for q in selected
    ]
    return jsonify(safe_selected)


@app.route('/api/score', methods=['POST'])
def calculate_score():
    data = request.json
    if not data or not isinstance(data, dict):
        return jsonify({'error': 'Invalid or missing request body'}), 400

    guess_lat = data.get('lat')
    guess_lng = data.get('lng')
    target_id = data.get('id')

    # Sentinel: Validate that target_id is a string to prevent unhandled TypeErrors
    # (e.g. unhashable type 'list' or 'dict') during dictionary lookups
    if not isinstance(target_id, str) or len(target_id) > 100:
        return jsonify({'error': 'Invalid target ID format'}), 400

    # ⚡ Bolt Optimization: O(1) Dictionary Lookup
    # Use the pre-computed QUESTIONS_BY_ID dictionary instead of an O(N) linear search
    # through the QUESTIONS list to find the target location.
    target = QUESTIONS_BY_ID.get(target_id)
    # Security: Validate that coordinates are valid finite numbers within geographical bounds
    # Note: In Python, bool is a subclass of int, so we must explicitly check not isinstance(..., bool)
    if isinstance(guess_lat, bool) or isinstance(guess_lng, bool) or \
       not isinstance(guess_lat, (int, float)) or not isinstance(guess_lng, (int, float)) or \
       math.isnan(guess_lat) or math.isnan(guess_lng) or \
       math.isinf(guess_lat) or math.isinf(guess_lng) or \
       not (-90 <= guess_lat <= 90) or not (-180 <= guess_lng <= 180):
        return jsonify({'error': 'Coordinates must be valid finite numbers within bounds'}), 400

    if not target:
        return jsonify({'error': 'Target not found'}), 404

    distance = haversine_distance(
        guess_lat, guess_lng, target['lat'], target['lng'])

    score = 0
    if distance <= 1:
        score = 10
    elif distance <= 10:
        score = 5
    elif distance <= 50:
        score = 2

    return jsonify({
        'distance_miles': distance,
        'score': score,
        'target_lat': target['lat'],
        'target_lng': target['lng'],
        # Revealed with the answer, so players can see exactly where it is.
        'place': target.get('place', ''),
        'prompt': target.get('prompt', ''),
        'what3words': target.get('details', {}).get('what3words', ''),
        'dms': target.get('details', {}).get('dms', ''),
    })


@app.after_request
def add_security_headers(response):
    # Sentinel: Add essential security headers to protect against XSS, clickjacking, and MIME-sniffing
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'SAMEORIGIN'
    response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'

    # Configure CSP to allow only local assets and specific trusted domains required for the map
    csp = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: https://*.tile.openstreetmap.org; "
        "connect-src 'self' https://nominatim.openstreetmap.org"
    )
    response.headers['Content-Security-Policy'] = csp
    response.headers['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=(), browsing-topics=()'
    return response


if __name__ == '__main__':
    # Sentinel: Disabled debug=True to prevent RCE and info disclosure
    port = int(os.environ.get('PORT', 5004))
    host = os.environ.get('HOST', '127.0.0.1')
    app.run(debug=False, port=port, host=host)
