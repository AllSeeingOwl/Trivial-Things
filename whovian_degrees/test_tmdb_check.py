import io
import json
import unittest
import urllib.error
import urllib.parse
from unittest.mock import patch, MagicMock

import tmdb_check
import whovian_degrees_app as whovian_app

# A tiny fake TMDB: people and their acting credits.
PEOPLE = {
    'Claire Foy': (1, [('tv', 100, 'The Crown'), ('movie', 200, 'First Man')]),
    'Matt Smith': (2, [('tv', 100, 'The Crown'), ('tv', 57243, 'Doctor Who')]),
    'David Tennant': (3, [('tv', 57243, 'Doctor Who'), ('movie', 300, 'Harry Potter and the Goblet of Fire')]),
    'Ryan Gosling': (4, [('movie', 200, 'First Man')]),
}


def fake_urlopen(req, timeout=None):
    url = urllib.parse.urlparse(req.full_url)
    query = urllib.parse.parse_qs(url.query)
    if url.path == '/3/search/person':
        name = query['query'][0]
        results = [{'id': PEOPLE[name][0], 'name': name}] if name in PEOPLE else []
        body = {'results': results}
    elif url.path.endswith('/combined_credits'):
        pid = int(url.path.split('/')[3])
        credits = next(c for i, c in PEOPLE.values() if i == pid)
        body = {'cast': [{'media_type': m, 'id': i, ('title' if m == 'movie' else 'name'): t, 'popularity': 1}
                         for m, i, t in credits]}
    else:
        raise AssertionError(url.path)
    response = MagicMock()
    response.read.return_value = json.dumps(body).encode('utf-8')
    response.__enter__.return_value = response
    return response


def result(doctor, steps):
    return {'doctor': doctor, 'found': bool(steps), 'degrees': len(steps) or None,
            'steps': [dict(zip(('actor', 'project', 'coStar'), s)) for s in steps]}


class TestNormalize(unittest.TestCase):
    def test_titles_match(self):
        self.assertTrue(tmdb_check.titles_match('The Crown', 'Crown'))
        self.assertTrue(tmdb_check.titles_match('Doctor Who (2005)', 'Doctor Who'))
        self.assertTrue(tmdb_check.titles_match('Harry Potter and the Goblet of Fire', 'Harry Potter & the Goblet of Fire'))
        self.assertFalse(tmdb_check.titles_match('Doctor Who', 'Broadchurch'))
        self.assertFalse(tmdb_check.titles_match('', 'Broadchurch'))


@patch('urllib.request.urlopen', side_effect=fake_urlopen)
class TestVerifyResults(unittest.TestCase):
    def test_verified_corrected_and_unverified(self, _):
        results = [
            result('David Tennant', [('Claire Foy', 'The Crown', 'Matt Smith'),
                                     ('Matt Smith', 'Doctor Who', 'David Tennant')]),
            # Real shared credit is "The Crown", not "Broadchurch".
            result('Matt Smith', [('Claire Foy', 'Broadchurch', 'Matt Smith')]),
            # No shared credit at all.
            result('Peter Capaldi', [('Claire Foy', 'Made Up', 'Ryan Gosling'),
                                     ('Ryan Gosling', 'Fake', 'Peter Capaldi')]),
            result('Tom Baker', []),
        ]
        self.assertIsNone(tmdb_check.verify_results(results, 'Claire Foy', 'v3key'))

        tennant, smith, capaldi, baker = results
        self.assertEqual(tennant['verification'], 'verified')
        self.assertEqual([s['check']['status'] for s in tennant['steps']], ['verified', 'verified'])
        self.assertEqual(tennant['steps'][1]['check']['tmdbUrl'], 'https://www.themoviedb.org/tv/57243')

        self.assertEqual(smith['verification'], 'verified')
        self.assertEqual(smith['steps'][0]['check']['status'], 'corrected')
        self.assertEqual(smith['steps'][0]['project'], 'The Crown')
        self.assertEqual(smith['steps'][0]['check']['claimedProject'], 'Broadchurch')

        self.assertEqual(capaldi['verification'], 'unverified')
        self.assertEqual(capaldi['steps'][0]['check']['status'], 'corrected')  # really First Man
        self.assertEqual(capaldi['steps'][1]['check']['status'], 'unverified')  # Capaldi not on fake TMDB
        self.assertIn('Peter Capaldi', capaldi['steps'][1]['check']['note'])

        self.assertEqual(baker['verification'], 'unchecked')

    def test_path_that_does_not_join_up(self, _):
        results = [result('David Tennant', [('Claire Foy', 'The Crown', 'Matt Smith'),
                                            ('Ryan Gosling', 'First Man', 'David Tennant')])]
        tmdb_check.verify_results(results, 'Claire Foy', 'v3key')
        self.assertEqual(results[0]['verification'], 'unverified')
        self.assertIn('join up', results[0]['note'])

    def test_people_and_credits_looked_up_once(self, mock_urlopen):
        results = [result('David Tennant', [('Claire Foy', 'The Crown', 'Matt Smith'),
                                            ('Matt Smith', 'Doctor Who', 'David Tennant')]),
                   result('Matt Smith', [('Claire Foy', 'The Crown', 'Matt Smith')])]
        tmdb_check.verify_results(results, 'Claire Foy', 'v3key')
        urls = [c[0][0].full_url for c in mock_urlopen.call_args_list]
        self.assertEqual(len(urls), len(set(urls)))
        self.assertEqual(len(urls), 6)  # 3 people x (search + credits)

    def test_auth_styles(self, mock_urlopen):
        tmdb_check.TmdbClient('v3key').find_person('Claire Foy')
        req = mock_urlopen.call_args[0][0]
        self.assertIn('api_key=v3key', req.full_url)
        self.assertIsNone(req.get_header('Authorization'))

        tmdb_check.TmdbClient('eyJtoken').find_person('Claire Foy')
        req = mock_urlopen.call_args[0][0]
        self.assertNotIn('api_key', req.full_url)
        self.assertEqual(req.get_header('Authorization'), 'Bearer eyJtoken')


class TestVerifyFailures(unittest.TestCase):
    def test_no_key(self):
        results = [result('Matt Smith', [('Claire Foy', 'The Crown', 'Matt Smith')])]
        self.assertTrue(tmdb_check.verify_results(results, 'Claire Foy', None))
        self.assertEqual(results[0]['verification'], 'unchecked')
        self.assertNotIn('check', results[0]['steps'][0])

    @patch('urllib.request.urlopen')
    def test_bad_key(self, mock_urlopen):
        mock_urlopen.side_effect = urllib.error.HTTPError('u', 401, 'no', {}, io.BytesIO(b''))
        results = [result('Matt Smith', [('Claire Foy', 'The Crown', 'Matt Smith')])]
        self.assertIn('refused', tmdb_check.verify_results(results, 'Claire Foy', 'bad'))
        self.assertEqual(results[0]['verification'], 'unchecked')

    @patch('urllib.request.urlopen')
    def test_timeout(self, mock_urlopen):
        mock_urlopen.side_effect = TimeoutError('slow')
        results = [result('Matt Smith', [('Claire Foy', 'The Crown', 'Matt Smith')])]
        self.assertTrue(tmdb_check.verify_results(results, 'Claire Foy', 'k'))
        self.assertEqual(results[0]['verification'], 'unchecked')


class TestEndpointsWithTmdb(unittest.TestCase):
    def setUp(self):
        whovian_app.IP_REQUESTS.clear()
        self.client = whovian_app.app.test_client()

    def _route(self, gemini_text):
        def route(req, timeout=None):
            if 'generativelanguage' in req.full_url:
                response = MagicMock()
                response.read.return_value = json.dumps(
                    {'candidates': [{'content': {'parts': [{'text': gemini_text}]}}]}).encode('utf-8')
                response.__enter__.return_value = response
                return response
            return fake_urlopen(req, timeout)
        return route

    @patch.dict('os.environ', {'GEMINI_API_KEY': 'g', 'TMDB_API_KEY': 't'})
    @patch('urllib.request.urlopen')
    def test_connect_all_counts_verified(self, mock_urlopen):
        gemini = json.dumps({'results': [
            {'doctor': 'Matt Smith', 'found': True,
             'steps': [{'actor': 'Claire Foy', 'project': 'The Crown', 'coStar': 'Matt Smith'}]},
            {'doctor': 'Peter Capaldi', 'found': True,
             'steps': [{'actor': 'Claire Foy', 'project': 'Nope', 'coStar': 'Peter Capaldi'}]},
        ]})
        mock_urlopen.side_effect = self._route(gemini)
        body = self.client.post('/api/connect-all', json={'startActor': 'Claire Foy'}).json
        self.assertEqual(body['linkedCount'], 2)
        self.assertEqual(body['verifiedCount'], 1)
        self.assertTrue(body['tmdbChecked'])
        self.assertFalse(body['allVerified'])

    @patch.dict('os.environ', {'GEMINI_API_KEY': 'g', 'TMDB_API_KEY': 't'})
    @patch('urllib.request.urlopen')
    def test_connect_one_uses_corrected_title(self, mock_urlopen):
        gemini = json.dumps({'results': [
            {'doctor': 'Matt Smith', 'found': True,
             'steps': [{'actor': 'Claire Foy', 'project': 'Broadchurch', 'coStar': 'Matt Smith'}]}]})
        mock_urlopen.side_effect = self._route(gemini)
        body = self.client.post('/api/connect', json={'startActor': 'Claire Foy', 'targetDoctor': 'Matt Smith'}).json
        self.assertEqual(body['result']['verification'], 'verified')
        self.assertEqual(body['connectionPath'], 'Claire Foy was in "The Crown" with Matt Smith.')

    @patch.dict('os.environ', {'GEMINI_API_KEY': 'g'}, clear=True)
    @patch('urllib.request.urlopen')
    def test_works_without_tmdb_key(self, mock_urlopen):
        gemini = json.dumps({'results': [
            {'doctor': 'Matt Smith', 'found': True,
             'steps': [{'actor': 'Claire Foy', 'project': 'The Crown', 'coStar': 'Matt Smith'}]}]})
        mock_urlopen.side_effect = self._route(gemini)
        body = self.client.post('/api/connect-all', json={'startActor': 'Claire Foy'}).json
        self.assertFalse(body['tmdbChecked'])
        self.assertEqual(body['linkedCount'], 1)
        self.assertEqual(mock_urlopen.call_count, 1)  # Gemini only


def _http_error(code, message='busy'):
    body = json.dumps({'error': {'message': message}}).encode('utf-8')
    return urllib.error.HTTPError('u', code, 'err', {}, io.BytesIO(body))


def _ok(text):
    response = MagicMock()
    response.read.return_value = json.dumps(
        {'candidates': [{'content': {'parts': [{'text': text}]}}]}).encode('utf-8')
    response.__enter__.return_value = response
    return response


ONE_PATH = json.dumps({'results': [{'doctor': 'Matt Smith', 'found': True, 'steps': [
    {'actor': 'Claire Foy', 'project': 'The Crown', 'coStar': 'Matt Smith'}]}]})


@patch.dict('os.environ', {'GEMINI_API_KEY': 'g'}, clear=True)
@patch('time.sleep')
@patch('urllib.request.urlopen')
class TestGeminiRetries(unittest.TestCase):
    def setUp(self):
        whovian_app.IP_REQUESTS.clear()
        self.client = whovian_app.app.test_client()

    def post(self):
        return self.client.post('/api/connect', json={'startActor': 'Claire Foy', 'targetDoctor': 'Matt Smith'})

    def test_overloaded_then_ok(self, mock_urlopen, mock_sleep):
        mock_urlopen.side_effect = [_http_error(503), _ok(ONE_PATH)]
        response = self.post()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(mock_urlopen.call_count, 2)
        mock_sleep.assert_called_once_with(whovian_app.GEMINI_RETRY_DELAYS[0])

    def test_always_overloaded(self, mock_urlopen, mock_sleep):
        mock_urlopen.side_effect = [_http_error(503)] * 3
        response = self.post()
        self.assertEqual(response.status_code, 503)
        self.assertIn('busy', response.json['error'])
        self.assertEqual(mock_urlopen.call_count, 3)

    def test_fallback_model_on_last_try(self, mock_urlopen, mock_sleep):
        mock_urlopen.side_effect = [_http_error(503), _http_error(429), _ok(ONE_PATH)]
        with patch.object(whovian_app, 'GEMINI_FALLBACK_MODEL', 'other-model'):
            self.assertEqual(self.post().status_code, 200)
        urls = [c[0][0].full_url for c in mock_urlopen.call_args_list]
        self.assertIn(whovian_app.GEMINI_MODEL, urls[0])
        self.assertIn(whovian_app.GEMINI_MODEL, urls[1])
        self.assertIn('other-model', urls[2])

    def test_bad_request_not_retried(self, mock_urlopen, mock_sleep):
        mock_urlopen.side_effect = [_http_error(400, 'bad thing')]
        response = self.post()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json['error'], 'bad thing')
        self.assertEqual(mock_urlopen.call_count, 1)
        mock_sleep.assert_not_called()

    def test_timeout_not_retried(self, mock_urlopen, mock_sleep):
        mock_urlopen.side_effect = TimeoutError('slow')
        self.assertEqual(self.post().status_code, 504)
        self.assertEqual(mock_urlopen.call_count, 1)


if __name__ == '__main__':
    unittest.main()
