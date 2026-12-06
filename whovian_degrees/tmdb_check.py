"""Checks the connection paths Gemini suggests against The Movie Database (TMDB).

For each step "A was in X with B", both actors are looked up on TMDB and their
film and TV acting credits compared:
  - verified:   they share a credit whose title matches X
  - corrected:  they share a credit, but not X; the real shared title is given instead
  - unverified: TMDB has no shared credit for them (or could not find one of them)

The key comes from TMDB_API_KEY. Both kinds of TMDB key work: the v4 "API Read
Access Token" (sent as a Bearer header) and the shorter v3 "API Key".
"""
import json
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

TMDB_BASE = "https://api.themoviedb.org/3"
TMDB_TIMEOUT = 10
TMDB_WORKERS = 8


class TmdbError(Exception):
    """TMDB could not be reached, or refused the key."""


def normalize(text):
    """Lower-case, strip accents, a trailing (year), punctuation and a leading 'the'."""
    text = unicodedata.normalize('NFKD', text or '')
    text = ''.join(c for c in text if not unicodedata.combining(c)).lower()
    text = re.sub(r'\(\d{4}\)', ' ', text)
    text = re.sub(r'&', ' and ', text)
    text = re.sub(r'[^a-z0-9]+', ' ', text).strip()
    return re.sub(r'^the ', '', text)


def titles_match(claimed, actual):
    a, b = normalize(claimed), normalize(actual)
    if not a or not b:
        return False
    if a == b:
        return True
    # "Harry Potter and the Goblet of Fire" vs "Harry Potter and the Goblet of Fire: Special"
    short, long_ = sorted((a, b), key=len)
    return len(short) >= 4 and long_.startswith(short + ' ')


class TmdbClient:
    def __init__(self, api_key):
        self.api_key = api_key
        self._people = {}
        self._credits = {}

    def _get(self, path, params=None):
        params = dict(params or {})
        headers = {'Accept': 'application/json'}
        if self.api_key.startswith('eyJ'):
            headers['Authorization'] = f'Bearer {self.api_key}'
        else:
            params['api_key'] = self.api_key
        url = f"{TMDB_BASE}{path}"
        if params:
            url += '?' + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers=headers)
        try:
            # URL starts with the hard-coded https:// TMDB_BASE, so B310 does not apply.
            with urllib.request.urlopen(req, timeout=TMDB_TIMEOUT) as response:  # nosec B310
                return json.loads(response.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise TmdbError(f'TMDB refused the API key (HTTP {e.code})') from e
            if e.code == 404:
                return {}
            raise TmdbError(f'TMDB HTTP error {e.code}') from e
        except Exception as e:  # timeouts, DNS, bad JSON
            raise TmdbError(f'TMDB request failed: {e!r}') from e

    def find_person(self, name):
        """The most popular TMDB person whose name matches, or None."""
        key = normalize(name)
        if key not in self._people:
            data = self._get('/search/person', {'query': name, 'include_adult': 'false'})
            match = None
            for person in data.get('results') or []:
                if isinstance(person, dict) and normalize(person.get('name')) == key:
                    match = person
                    break
            self._people[key] = match
        return self._people[key]

    def acting_credits(self, person_id):
        """{(media_type, id): {'title', 'mediaType', 'popularity'}} for a person's acting roles."""
        if person_id not in self._credits:
            data = self._get(f'/person/{int(person_id)}/combined_credits')
            credits = {}
            for c in data.get('cast') or []:
                if not isinstance(c, dict) or c.get('media_type') not in ('movie', 'tv'):
                    continue
                title = c.get('title') or c.get('name') or ''
                credits[(c['media_type'], c.get('id'))] = {
                    'title': title,
                    'originalTitle': c.get('original_title') or c.get('original_name') or '',
                    'mediaType': c['media_type'],
                    'id': c.get('id'),
                    'popularity': c.get('popularity') or 0,
                }
            self._credits[person_id] = credits
        return self._credits[person_id]

    def check_step(self, actor, project, co_star):
        a = self.find_person(actor)
        b = self.find_person(co_star)
        missing = [n for n, p in ((actor, a), (co_star, b)) if p is None]
        if missing:
            return {'status': 'unverified', 'note': f"Couldn't find {' or '.join(missing)} on TMDB."}

        a_credits = self.acting_credits(a['id'])
        b_credits = self.acting_credits(b['id'])
        shared = [a_credits[k] for k in a_credits.keys() & b_credits.keys()]
        if not shared:
            return {'status': 'unverified',
                    'note': f'TMDB has no film or TV show with both {actor} and {co_star}.'}

        for credit in shared:
            if titles_match(project, credit['title']) or titles_match(project, credit['originalTitle']):
                return {'status': 'verified', 'project': credit['title'], 'tmdbUrl': _url(credit)}

        best = max(shared, key=lambda c: c['popularity'])
        return {'status': 'corrected', 'project': best['title'], 'tmdbUrl': _url(best),
                'note': f'TMDB doesn\'t list both in "{project}", but they were both in "{best["title"]}".'}


def _url(credit):
    return f"https://www.themoviedb.org/{credit['mediaType']}/{int(credit['id'])}"


def _path_joins_up(start_actor, doctor, steps):
    names = [start_actor] + [s['coStar'] for s in steps]
    actors = [s['actor'] for s in steps] + [doctor]
    return all(normalize(x) == normalize(y) for x, y in zip(names, actors))


def verify_results(results, start_actor, api_key):
    """Add a TMDB 'check' to every step and a 'verification' to every Doctor, in place.

    Returns None, or an error message if TMDB could not be used at all (every result
    is then marked 'unchecked').
    """
    for r in results:
        r['verification'] = 'unchecked'
    if not api_key:
        return 'TMDB_API_KEY is not set'

    client = TmdbClient(api_key)
    unique = {}
    for r in results:
        for s in r['steps']:
            unique.setdefault((normalize(s['actor']), normalize(s['project']), normalize(s['coStar'])), s)

    # Look each actor up once before the steps run in parallel, so threads share the cache.
    try:
        names = {s['actor'] for s in unique.values()} | {s['coStar'] for s in unique.values()}
        with ThreadPoolExecutor(max_workers=TMDB_WORKERS) as pool:
            people = list(pool.map(client.find_person, sorted(names)))
            ids = sorted({p['id'] for p in people if p})
            list(pool.map(client.acting_credits, ids))
            checks = dict(zip(unique.keys(), pool.map(
                lambda s: client.check_step(s['actor'], s['project'], s['coStar']), unique.values())))
    except TmdbError as e:
        return str(e)

    for r in results:
        if not r['found']:
            continue
        for s in r['steps']:
            check = dict(checks[(normalize(s['actor']), normalize(s['project']), normalize(s['coStar']))])
            if check.get('project') and check['project'] != s['project']:
                check['claimedProject'] = s['project']
                s['project'] = check['project']
            check.pop('project', None)
            s['check'] = check
        ok = all(s['check']['status'] in ('verified', 'corrected') for s in r['steps'])
        joined = _path_joins_up(start_actor, r['doctor'], r['steps'])
        r['verification'] = 'verified' if ok and joined else 'unverified'
        if not joined:
            r['note'] = "The suggested path doesn't join up from start to finish."
    return None
