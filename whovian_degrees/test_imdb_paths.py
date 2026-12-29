import io
import json
import os
import tempfile
import unittest
import zipfile
from unittest.mock import MagicMock, patch

import imdb_paths
import whovian_degrees_app as whovian_app

# A tiny map: two people called Claire Foy (the one with more credits is meant),
# links to William Hartnell and Matt Smith, and no other Doctors.
NAMES = ['Claire Foy', 'Jean Marsh', 'William Hartnell', 'Matt Smith', 'Claire Foy', 'Toshirō Mifune']
CREDITS = [50, 40, 185, 137, 2, 120]
LABELS = ['Upstairs Downstairs (2010)', 'Doctor Who (1965)', 'The Crown (2016)', 'Red Beard (1965)']
DOCTOR_NODES = {'William Hartnell': 2, 'Matt Smith': 3}
NEXT_TITLES = {'William Hartnell': [0, 1, -1, -1, -1, 3], 'Matt Smith': [2, -1, -1, -1, -1, -1]}
NEXT_ACTORS = {'William Hartnell': [1, 2, -1, -1, -1, 2], 'Matt Smith': [3, -1, -1, -1, -1, -1]}


def tiny_map_bytes():
    return imdb_paths.encode_map(NAMES, CREDITS, LABELS, DOCTOR_NODES, NEXT_TITLES, NEXT_ACTORS,
                                 info={'built': '2026-12-29'})


def gemini_reply(results):
    body = {'candidates': [{'content': {'parts': [{'text': json.dumps({'results': results})}]}}]}
    response = MagicMock()
    response.read.return_value = json.dumps(body).encode('utf-8')
    response.__enter__.return_value = response
    return response


def ai_path(doctor):
    return {'doctor': doctor, 'found': True,
            'steps': [{'actor': 'Claire Foy', 'project': 'Some Film', 'coStar': doctor}]}


class TestMapFile(unittest.TestCase):
    def setUp(self):
        self.map = imdb_paths.ImdbMap(tiny_map_bytes())

    def test_round_trip(self):
        self.assertEqual(self.map.names, NAMES)
        self.assertEqual(self.map.labels, LABELS)
        self.assertEqual(self.map.info['built'], '2026-12-29')
        self.assertEqual(self.map.doctor_nodes, DOCTOR_NODES)

    def test_name_lookup_ignores_case_spacing_and_accents(self):
        self.assertEqual(self.map.actor_index('  claire   FOY '), 0)
        self.assertEqual(self.map.actor_index('Toshiro Mifune'), 5)
        self.assertIsNone(self.map.actor_index('Nobody At All'))
        self.assertIsNone(self.map.actor_index('   '))

    def test_shared_name_picks_most_credits(self):
        self.assertEqual(self.map.actor_index('Claire Foy'), 0)

    def test_path(self):
        self.assertEqual(self.map.path(0, 'William Hartnell', 6), [
            {'actor': 'Claire Foy', 'project': 'Upstairs Downstairs (2010)', 'coStar': 'Jean Marsh'},
            {'actor': 'Jean Marsh', 'project': 'Doctor Who (1965)', 'coStar': 'William Hartnell'},
        ])

    def test_path_limits(self):
        self.assertIsNone(self.map.path(0, 'William Hartnell', 1))  # longer than allowed
        self.assertIsNone(self.map.path(4, 'William Hartnell', 6))  # not linked
        self.assertIsNone(self.map.path(0, 'Tom Baker', 6))         # Doctor not in the map
        self.assertEqual(self.map.path(3, 'Matt Smith', 6), [])     # is the Doctor

    def test_find(self):
        results = self.map.find('claire foy', ['William Hartnell', 'Matt Smith', 'Tom Baker'], 6)
        self.assertEqual([r['degrees'] for r in results], [2, 1, None])
        self.assertEqual([r['found'] for r in results], [True, True, False])
        self.assertTrue(all(r['source'] == 'imdb' for r in results))
        self.assertIsNone(self.map.find('Nobody At All', ['Matt Smith'], 6))

    def test_doctor_is_not_linked_to_themself(self):
        self.assertFalse(self.map.find('Matt Smith', ['Matt Smith'], 6)[0]['found'])

    def test_rejects_bad_files(self):
        with self.assertRaises(Exception):
            imdb_paths.ImdbMap(b'not gzip')
        import gzip
        with self.assertRaises(ValueError):
            imdb_paths.ImdbMap(gzip.compress(b'something else entirely'))
        with self.assertRaises(Exception):
            imdb_paths.ImdbMap(gzip.compress(gzip.decompress(tiny_map_bytes())[:-10]))


class TestLoading(unittest.TestCase):
    def setUp(self):
        imdb_paths.STATE.update(map=None, status='not loaded')

    def quiet(self, *args, **kwargs):
        pass

    @patch.dict('os.environ', {}, clear=True)
    def test_off_without_settings(self):
        self.assertIsNone(imdb_paths.load(log=self.quiet))
        self.assertIsNone(imdb_paths.current())
        self.assertIn('off', imdb_paths.STATE['status'])

    def test_loads_local_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, 'map.bin.gz')
            with open(path, 'wb') as f:
                f.write(tiny_map_bytes())
            with patch.dict('os.environ', {'WHOVIAN_IMDB_MAP_FILE': path}, clear=True):
                self.assertIsNotNone(imdb_paths.load(log=self.quiet))
        self.assertEqual(imdb_paths.current().names, NAMES)

    @patch.dict('os.environ', {'WHOVIAN_IMDB_MAP_FILE': '/no/such/file'}, clear=True)
    def test_bad_file_leaves_gemini_in_charge(self):
        self.assertIsNone(imdb_paths.load(log=self.quiet))
        self.assertIsNone(imdb_paths.current())
        self.assertIn('failed', imdb_paths.STATE['status'])

    @patch.dict('os.environ', {'WHOVIAN_IMDB_MAP_GITHUB_TOKEN': 'secret-token'}, clear=True)
    @patch('urllib.request.urlopen')
    def test_downloads_newest_github_artifact(self, mock_urlopen):
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, 'w') as zf:
            zf.writestr(imdb_paths.MAP_MEMBER, tiny_map_bytes())
        listing = {'artifacts': [
            {'expired': False, 'created_at': '2026-11-01T00:00:00Z',
             'archive_download_url': 'https://api.github.com/old/zip'},
            {'expired': False, 'created_at': '2026-12-01T00:00:00Z',
             'archive_download_url': 'https://api.github.com/new/zip'},
            {'expired': True, 'created_at': '2026-12-20T00:00:00Z',
             'archive_download_url': 'https://api.github.com/expired/zip'},
        ]}

        def reply(body):
            resp = MagicMock()
            resp.read.side_effect = lambda limit=-1: body
            resp.__enter__.return_value = resp
            return resp

        mock_urlopen.side_effect = [reply(json.dumps(listing).encode()), reply(archive.getvalue())]
        self.assertIsNotNone(imdb_paths.load(log=self.quiet))
        requests = [c.args[0] for c in mock_urlopen.call_args_list]
        self.assertIn('/repos/AllSeeingOwl/Trivial-Things/actions/artifacts?name=whovian-imdb-map',
                      requests[0].full_url)
        self.assertEqual(requests[1].full_url, 'https://api.github.com/new/zip')
        for req in requests:
            # Sent to GitHub, but not passed on when GitHub redirects to its storage host.
            self.assertEqual(req.unredirected_hdrs.get('Authorization'), 'Bearer secret-token')
            self.assertNotIn('Authorization', req.headers)


@patch.dict('os.environ', {'GEMINI_API_KEY': 'g'}, clear=True)
@patch('urllib.request.urlopen')
class TestSearchUsesMap(unittest.TestCase):
    def setUp(self):
        whovian_app.IP_REQUESTS.clear()
        imdb_paths.STATE['map'] = imdb_paths.ImdbMap(tiny_map_bytes())
        self.client = whovian_app.app.test_client()

    def tearDown(self):
        imdb_paths.STATE['map'] = None

    def test_one_doctor_from_map_needs_no_gemini(self, mock_urlopen):
        body = self.client.post('/api/connect', json={'startActor': 'Claire Foy',
                                                      'targetDoctor': 'William Hartnell'}).json
        mock_urlopen.assert_not_called()
        self.assertEqual(body['result']['degrees'], 2)
        self.assertEqual(body['result']['source'], 'imdb')
        self.assertIn('"Upstairs Downstairs (2010)"', body['connectionPath'])

    def test_gemini_asked_only_for_doctors_the_map_cannot_reach(self, mock_urlopen):
        others = [d for d in whovian_app.DOCTOR_ACTORS if d not in DOCTOR_NODES]
        mock_urlopen.return_value = gemini_reply([ai_path(d) for d in others])
        body = self.client.post('/api/connect-all', json={'startActor': 'Claire Foy'}).json
        self.assertEqual(mock_urlopen.call_count, 1)
        prompt = json.loads(mock_urlopen.call_args.args[0].data)['contents'][0]['parts'][0]['text']
        self.assertNotIn('William Hartnell', prompt)
        self.assertIn('Tom Baker', prompt)
        sources = {r['doctor']: r['source'] for r in body['results']}
        self.assertEqual(sources['William Hartnell'], 'imdb')
        self.assertEqual(sources['Tom Baker'], 'gemini')
        self.assertTrue(body['allLinked'])
        self.assertEqual([r['doctor'] for r in body['results']], whovian_app.DOCTOR_ACTORS)

    def test_map_paths_kept_when_gemini_fails(self, mock_urlopen):
        mock_urlopen.side_effect = TimeoutError()
        body = self.client.post('/api/connect-all', json={'startActor': 'Claire Foy'})
        self.assertEqual(body.status_code, 200)
        self.assertEqual(body.json['linkedCount'], 2)

    def test_unknown_actor_goes_to_gemini(self, mock_urlopen):
        mock_urlopen.return_value = gemini_reply([ai_path('Matt Smith')])
        body = self.client.post('/api/connect', json={'startActor': 'Someone Obscure',
                                                      'targetDoctor': 'Matt Smith'}).json
        self.assertEqual(mock_urlopen.call_count, 1)
        self.assertEqual(body['result']['source'], 'gemini')


if __name__ == '__main__':
    unittest.main()
