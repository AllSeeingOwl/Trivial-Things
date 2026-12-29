"""Shortest paths from IMDb's datasets, worked out in advance (see imdb_build/).

The map file holds, for every actor who can reach a Doctor, the next title and next
actor on a shortest path to each Doctor. A search is then a short walk through
arrays, with no AI request. Only the standard library is used.

The file is built monthly by the "Whovian Degrees IMDb map" GitHub Action and kept as
an Actions artifact (not a public download, as IMDb's data is for personal,
non-commercial use). The app fetches it at start-up with a read-only GitHub token,
or reads a local copy from WHOVIAN_IMDB_MAP_FILE.

File format (gzip): MAGIC, then a 4-byte header length and a JSON header, then
length-prefixed sections: actor names, credit counts (uint16), the actors in order of
fold(name) (int32, for binary search), title labels, and per Doctor the next-title and
next-actor arrays (int32, little-endian, -1 for none).
"""
import gzip
import io
import json
import os
import struct
import sys
import threading
import time
import unicodedata
from bisect import bisect_left
import urllib.request
import zipfile
from array import array

MAGIC = b'WDIMDB1\n'
ARTIFACT_NAME = 'whovian-imdb-map'
MAP_MEMBER = 'imdb_map.bin.gz'
MAX_DOWNLOAD = 300 * 1024 * 1024
MAX_UNPACKED = 600 * 1024 * 1024
DOWNLOAD_TIMEOUT = 120

STATE = {'map': None, 'status': 'not loaded'}
_LOCK = threading.Lock()


def fold(text):
    """Case-, accent- and spacing-insensitive form of a name."""
    text = unicodedata.normalize('NFKD', text or '')
    return ' '.join(''.join(c for c in text if not unicodedata.combining(c)).casefold().split())


def _int_array(code, data):
    arr = array(code)
    arr.frombytes(data)
    if sys.byteorder == 'big':
        arr.byteswap()
    return arr


def _le_bytes(arr):
    if sys.byteorder == 'big':
        arr = array(arr.typecode, arr)
        arr.byteswap()
    return arr.tobytes()


def encode_map(names, credits, labels, doctor_nodes, next_titles, next_actors, info=None):
    """Write a map file (gzip bytes).

    names[i], credits[i]: actor i. labels[t]: title t, as shown to players.
    doctor_nodes: {doctor name: actor index}. next_titles[doctor][i] / next_actors[doctor][i]:
    the title and co-star of actor i's next step toward that Doctor (-1 when none).
    """
    doctors = list(doctor_nodes)
    header = dict(info or {})
    header.update({'doctors': doctors, 'doctorNodes': [int(doctor_nodes[d]) for d in doctors],
                   'actors': len(names), 'titles': len(labels)})
    names = [' '.join(str(n).split()) for n in names]
    order = sorted(range(len(names)), key=lambda i: fold(names[i]))
    sections = [
        '\n'.join(names).encode('utf-8'),
        _le_bytes(array('H', (min(int(c), 65535) for c in credits))),
        _le_bytes(array('i', order)),
        '\n'.join(' '.join(str(t).split()) for t in labels).encode('utf-8'),
    ]
    for d in doctors:
        sections.append(_le_bytes(array('i', (int(x) for x in next_titles[d]))))
        sections.append(_le_bytes(array('i', (int(x) for x in next_actors[d]))))
    out = io.BytesIO()
    with gzip.GzipFile(fileobj=out, mode='wb', mtime=0) as gz:
        head = json.dumps(header).encode('utf-8')
        gz.write(MAGIC + struct.pack('<I', len(head)) + head)
        for s in sections:
            gz.write(struct.pack('<Q', len(s)) + s)
    return out.getvalue()


class _FoldedNames:
    """fold() of each name, in sorted order, worked out only when looked at."""
    def __init__(self, names, order):
        self.names, self.order = names, order

    def __len__(self):
        return len(self.order)

    def __getitem__(self, pos):
        return fold(self.names[self.order[pos]])


class ImdbMap:
    def __init__(self, raw_gzip):
        data = memoryview(gzip.decompress(raw_gzip))
        if len(data) > MAX_UNPACKED or bytes(data[:len(MAGIC)]) != MAGIC:
            raise ValueError('not a Whovian Degrees IMDb map')
        pos = len(MAGIC)
        (head_len,) = struct.unpack_from('<I', data, pos)
        pos += 4
        self.info = json.loads(str(data[pos:pos + head_len], 'utf-8'))
        pos += head_len

        def section():
            nonlocal pos
            (n,) = struct.unpack_from('<Q', data, pos)
            pos += 8
            if pos + n > len(data):
                raise ValueError('map file is cut short')
            chunk = data[pos:pos + n]
            pos += n
            return chunk

        count = self.info['actors']
        self.names = str(section(), 'utf-8').split('\n') if count else []
        self.credits = _int_array('H', section())
        self.order = _int_array('i', section())
        self.labels = str(section(), 'utf-8').split('\n') if self.info['titles'] else []
        self.doctor_nodes = dict(zip(self.info['doctors'], self.info['doctorNodes']))
        self.next_title, self.next_actor = {}, {}
        for d in self.info['doctors']:
            self.next_title[d] = _int_array('i', section())
            self.next_actor[d] = _int_array('i', section())
        if len(self.names) != count or len(self.credits) != count or len(self.order) != count or any(
                len(a) != count for a in list(self.next_title.values()) + list(self.next_actor.values())):
            raise ValueError('map file sections do not match its header')
        self._folded = _FoldedNames(self.names, self.order)

    def actor_index(self, name):
        """The actor with this name; when several share it, the one with the most credits."""
        key = fold(name)
        if not key:
            return None
        pos = bisect_left(self._folded, key)
        best = None
        while pos < len(self.order) and self._folded[pos] == key:
            i = self.order[pos]
            if best is None or self.credits[i] > self.credits[best]:
                best = i
            pos += 1
        return best

    def path(self, actor, doctor, max_steps):
        """Steps from actor to doctor, [] if the actor is that Doctor, None if no path."""
        target = self.doctor_nodes.get(doctor)
        if target is None:
            return None
        titles, actors = self.next_title[doctor], self.next_actor[doctor]
        steps, cur = [], actor
        while cur != target:
            t, nxt = titles[cur], actors[cur]
            if t < 0 or nxt < 0 or len(steps) >= max_steps:
                return None
            steps.append({'actor': self.names[cur], 'project': self.labels[t], 'coStar': self.names[nxt]})
            cur = nxt
        return steps

    def find(self, start_actor, doctors, max_steps):
        """One result per Doctor, or None if the actor isn't in the map."""
        actor = self.actor_index(start_actor)
        if actor is None:
            return None
        results = []
        for doctor in doctors:
            steps = self.path(actor, doctor, max_steps) or []
            results.append({'doctor': doctor, 'found': bool(steps),
                            'degrees': len(steps) if steps else None, 'steps': steps,
                            'source': 'imdb'})
        return results


def current():
    return STATE['map']


def _download_artifact(repo, token):
    headers = {'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28'}

    def get(url, limit):
        req = urllib.request.Request(url, headers=headers)
        # Not forwarded when GitHub redirects the download to its storage host.
        req.add_unredirected_header('Authorization', f'Bearer {token}')
        # Fixed https://api.github.com URLs, or the archive URL GitHub's API returned.
        with urllib.request.urlopen(req, timeout=DOWNLOAD_TIMEOUT) as resp:  # nosec B310
            body = resp.read(limit + 1)
        if len(body) > limit:
            raise ValueError('download too large')
        return body

    listing = json.loads(get(f'https://api.github.com/repos/{repo}/actions/artifacts'
                             f'?name={ARTIFACT_NAME}&per_page=10', 5 * 1024 * 1024))
    artifacts = [a for a in listing.get('artifacts', []) if not a.get('expired')]
    if not artifacts:
        raise ValueError(f'no unexpired "{ARTIFACT_NAME}" artifact in {repo}')
    newest = max(artifacts, key=lambda a: a.get('created_at', ''))
    url = newest.get('archive_download_url', '')
    if not url.startswith('https://api.github.com/'):
        raise ValueError('unexpected artifact download URL')
    with zipfile.ZipFile(io.BytesIO(get(url, MAX_DOWNLOAD))) as zf:
        info = zf.getinfo(MAP_MEMBER)
        if info.file_size > MAX_DOWNLOAD:
            raise ValueError('map file too large')
        return zf.read(MAP_MEMBER), newest.get('created_at', '?')


def load(log=print):
    """Load the map from WHOVIAN_IMDB_MAP_FILE or the GitHub artifact. Never raises."""
    path = os.environ.get('WHOVIAN_IMDB_MAP_FILE', '').strip()
    token = os.environ.get('WHOVIAN_IMDB_MAP_GITHUB_TOKEN', '').strip()
    repo = os.environ.get('WHOVIAN_IMDB_MAP_REPO', 'AllSeeingOwl/Trivial-Things').strip()
    if not path and not token:
        STATE['status'] = 'off (no WHOVIAN_IMDB_MAP_GITHUB_TOKEN or WHOVIAN_IMDB_MAP_FILE)'
        log(f'IMDb map {STATE["status"]}; every search will ask the AI (Gemini or Claude)', flush=True)
        return None
    started = time.time()
    try:
        if path:
            with open(path, 'rb') as f:
                raw, where = f.read(MAX_DOWNLOAD + 1), path
            if len(raw) > MAX_DOWNLOAD:
                raise ValueError('map file too large')
        else:
            raw, built = _download_artifact(repo, token)
            where = f'GitHub artifact from {built}'
        loaded = ImdbMap(raw)
    except Exception as e:  # any failure leaves the app on the AI alone
        STATE['status'] = f'failed: {e!r}'
        log(f'IMDb map could not be loaded ({e!r}); every search will ask the AI (Gemini or Claude)', flush=True)
        return None
    with _LOCK:
        STATE['map'] = loaded
        STATE['status'] = 'loaded'
    log(f'IMDb map loaded from {where} in {time.time() - started:.1f}s: '
        f'{len(loaded.names):,} actors, built {loaded.info.get("built", "?")}', flush=True)
    return loaded


def start_loading():
    """Load in the background, so the app can answer (through the AI) straight away."""
    thread = threading.Thread(target=load, name='imdb-map-loader', daemon=True)
    thread.start()
    return thread
