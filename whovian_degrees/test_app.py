import unittest
import json
from unittest.mock import patch, MagicMock

import whovian_degrees_app as whovian_app


def _one_path_reply(doctor, steps):
    """Gemini's JSON reply for a single Doctor."""
    return json.dumps({'results': [{'doctor': doctor, 'found': bool(steps), 'steps': steps}]})

class TestWhovianBackend(unittest.TestCase):
    def test_connect_actors_invalid_type(self):
        whovian_app.IP_REQUESTS.clear()
        client = whovian_app.app.test_client()
        response = client.post('/api/connect', json={
            'startActor': ['Not', 'A', 'String'],
            'targetDoctor': 'David Tennant'
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn('error', response.json)

    @patch('os.environ.get')
    def test_connect_actors_missing_key(self, mock_env_get):
        mock_env_get.return_value = None
        whovian_app.IP_REQUESTS.clear()
        client = whovian_app.app.test_client()
        response = client.post('/api/connect', json={'startActor': 'Tom Hanks', 'targetDoctor': 'David Tennant'})
        self.assertEqual(response.status_code, 500)
        self.assertIn('error', response.json)

    def test_connect_actors_invalid_target_doctor(self):
        whovian_app.IP_REQUESTS.clear()
        client = whovian_app.app.test_client()
        response = client.post('/api/connect', json={
            'startActor': 'Tom Hanks',
            'targetDoctor': 'Not A Real Doctor'
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn('error', response.json)
        self.assertEqual(response.json['error'], 'Invalid targetDoctor. Must be a valid Doctor Who actor')

    @patch('os.environ.get')
    def test_connect_actors_rate_limit(self, mock_env_get):
        mock_env_get.return_value = 'fake_api_key'
        whovian_app.IP_REQUESTS.clear()
        client = whovian_app.app.test_client()

        with patch('urllib.request.urlopen') as mock_urlopen:
            mock_response = MagicMock()
            path = _one_path_reply('David Tennant', [{'actor': 'Tom Hanks', 'project': 'P', 'coStar': 'David Tennant'}])
            mock_response.read.return_value = json.dumps({'candidates': [{'content': {'parts': [{'text': path}]}}]}).encode('utf-8')
            mock_response.__enter__.return_value = mock_response
            mock_urlopen.return_value = mock_response

            for _ in range(5):
                response = client.post('/api/connect', json={'startActor': 'Tom Hanks', 'targetDoctor': 'David Tennant'})
                self.assertEqual(response.status_code, 200)
                self.assertNotIn('error', response.json)

            response = client.post('/api/connect', json={'startActor': 'Tom Hanks', 'targetDoctor': 'David Tennant'})
            self.assertEqual(response.status_code, 429)
            self.assertEqual(response.json['error'], 'Rate limit exceeded. Please try again later.')

    @patch('os.environ.get')
    @patch('urllib.request.urlopen')
    def test_connect_actors_success(self, mock_urlopen, mock_env_get):
        mock_env_get.return_value = 'fake_api_key'
        whovian_app.IP_REQUESTS.clear()

        mock_response = MagicMock()
        mock_response.read.return_value = json.dumps({
            'candidates': [{
                'content': {
                    'parts': [{'text': _one_path_reply('David Tennant', [
                        {'actor': 'Tom Hanks', 'project': 'Cloud Atlas', 'coStar': 'David Tennant'}])}]
                }
            }]
        }).encode('utf-8')
        mock_response.__enter__.return_value = mock_response
        mock_urlopen.return_value = mock_response

        client = whovian_app.app.test_client()
        response = client.post('/api/connect', json={
            'startActor': 'Tom Hanks',
            'targetDoctor': 'David Tennant'
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['connectionPath'], 'Tom Hanks was in "Cloud Atlas" with David Tennant.')
        self.assertEqual(response.json['result']['degrees'], 1)

        # Verify that API key is passed securely via x-goog-api-key header and not in query parameters
        req = mock_urlopen.call_args_list[0][0][0]
        self.assertEqual(req.get_header('X-goog-api-key'), 'fake_api_key')
        self.assertNotIn('key=', req.full_url)

    def test_connect_actors_too_long(self):
        whovian_app.IP_REQUESTS.clear()
        client = whovian_app.app.test_client()
        response = client.post('/api/connect', json={
            'startActor': 'A' * 101,
            'targetDoctor': 'David Tennant'
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn('error', response.json)

    def test_security_headers(self):
        client = whovian_app.app.test_client()
        response = client.get('/')
        csp = response.headers.get('Content-Security-Policy', '')
        self.assertTrue(csp)
        self.assertNotIn("'unsafe-eval'", csp)
        self.assertIn("script-src 'self'", csp)

    @patch.dict('os.environ', {'GEMINI_API_KEY': 'fake_api_key'})
    @patch('urllib.request.urlopen')
    def test_connect_actors_timeout(self, mock_urlopen):
        """A slow Gemini reply returns a clear 504, not a generic 500."""
        import socket
        import urllib.error
        for exc in (TimeoutError('timed out'), socket.timeout('timed out'),
                    urllib.error.URLError(TimeoutError('timed out'))):
            whovian_app.IP_REQUESTS.clear()
            mock_urlopen.side_effect = exc
            client = whovian_app.app.test_client()
            response = client.post('/api/connect', json={
                'startActor': 'Claire Foy',
                'targetDoctor': 'Sylvester McCoy'
            })
            self.assertEqual(response.status_code, 504)
            self.assertIn('too long', response.json['error'])
        self.assertEqual(mock_urlopen.call_args[1]['timeout'], whovian_app.GEMINI_TIMEOUT)

    @patch.dict('os.environ', {'GEMINI_API_KEY': 'fake_api_key'})
    @patch('urllib.request.urlopen')
    def test_connect_actors_sets_low_thinking_level(self, mock_urlopen):
        """Requests ask Gemini for a low thinking level so replies stay fast."""
        whovian_app.IP_REQUESTS.clear()
        mock_response = MagicMock()
        mock_response.read.return_value = json.dumps({
            'candidates': [{'content': {'parts': [{'text': _one_path_reply('Sylvester McCoy', [])}]}}]
        }).encode('utf-8')
        mock_urlopen.return_value.__enter__.return_value = mock_response
        client = whovian_app.app.test_client()
        response = client.post('/api/connect', json={
            'startActor': 'Claire Foy',
            'targetDoctor': 'Sylvester McCoy'
        })
        self.assertEqual(response.status_code, 200)
        sent = json.loads(mock_urlopen.call_args[0][0].data.decode('utf-8'))
        self.assertEqual(sent['generationConfig']['thinkingConfig']['thinkingLevel'], 'LOW')

    def test_default_gemini_model(self):
        """Without GEMINI_MODEL set, the app uses gemini-3.6-flash."""
        import importlib
        with patch.dict('os.environ', {}, clear=False):
            import os
            os.environ.pop('GEMINI_MODEL', None)
            reloaded = importlib.reload(whovian_app)
            self.assertEqual(reloaded.GEMINI_MODEL, 'gemini-3.6-flash')

def _gemini_reply(text):
    mock_response = MagicMock()
    mock_response.read.return_value = json.dumps({
        'candidates': [{'content': {'parts': [{'text': text}]}}]
    }).encode('utf-8')
    mock_response.__enter__.return_value = mock_response
    return mock_response


class TestConnectAllDoctors(unittest.TestCase):
    def setUp(self):
        whovian_app.IP_REQUESTS.clear()
        self.client = whovian_app.app.test_client()

    def test_rejects_bad_input(self):
        for body in ({'startActor': ['x']}, {'startActor': 'A' * 101}, {'startActor': '   '}, {}):
            whovian_app.IP_REQUESTS.clear()
            response = self.client.post('/api/connect-all', json=body)
            self.assertEqual(response.status_code, 400, body)

    @patch.dict('os.environ', {'GEMINI_API_KEY': 'fake_api_key'})
    @patch('urllib.request.urlopen')
    def test_returns_result_for_every_doctor(self, mock_urlopen):
        reply = {'results': [
            {'doctor': 'David Tennant', 'found': True, 'steps': [
                {'actor': 'Claire Foy', 'project': 'The Crown', 'coStar': 'Matt Smith'},
                {'actor': 'Matt Smith', 'project': 'Doctor Who', 'coStar': 'David Tennant'},
            ]},
            {'doctor': 'Matt Smith', 'found': True, 'steps': [
                {'actor': 'Claire Foy', 'project': 'The Crown', 'coStar': 'Matt Smith'},
            ]},
            {'doctor': 'Tom Baker', 'found': False, 'steps': []},
            # Not a Doctor: ignored.
            {'doctor': 'Tom Hanks', 'found': True, 'steps': [
                {'actor': 'Claire Foy', 'project': 'X', 'coStar': 'Tom Hanks'},
            ]},
            # Claims found but path too long: treated as not linked.
            {'doctor': 'Jon Pertwee', 'found': True, 'steps': [
                {'actor': 'a', 'project': 'p', 'coStar': 'b'}] * 7},
        ]}
        mock_urlopen.return_value = _gemini_reply(json.dumps(reply))

        response = self.client.post('/api/connect-all', json={'startActor': 'Claire Foy'})
        self.assertEqual(response.status_code, 200)
        body = response.json
        self.assertEqual([r['doctor'] for r in body['results']], whovian_app.DOCTOR_ACTORS)
        by_doctor = {r['doctor']: r for r in body['results']}
        self.assertEqual(by_doctor['David Tennant']['degrees'], 2)
        self.assertEqual(by_doctor['Matt Smith']['degrees'], 1)
        self.assertFalse(by_doctor['Tom Baker']['found'])
        self.assertIsNone(by_doctor['Tom Baker']['degrees'])
        self.assertFalse(by_doctor['Jon Pertwee']['found'])
        self.assertFalse(by_doctor['Ncuti Gatwa']['found'])  # left out by Gemini
        self.assertEqual(body['linkedCount'], 2)
        self.assertEqual(body['totalDoctors'], 14)
        self.assertFalse(body['allLinked'])
        self.assertEqual(body['totalDegrees'], 3)

        sent = json.loads(mock_urlopen.call_args[0][0].data.decode('utf-8'))
        self.assertEqual(sent['generationConfig']['responseMimeType'], 'application/json')
        self.assertIn('responseSchema', sent['generationConfig'])
        self.assertEqual(mock_urlopen.call_args[1]['timeout'], whovian_app.GEMINI_ALL_TIMEOUT)

    @patch.dict('os.environ', {'GEMINI_API_KEY': 'fake_api_key'})
    @patch('urllib.request.urlopen')
    def test_all_linked(self, mock_urlopen):
        reply = {'results': [
            {'doctor': d, 'found': True, 'steps': [{'actor': 'X', 'project': 'P', 'coStar': d}]}
            for d in whovian_app.DOCTOR_ACTORS
        ]}
        mock_urlopen.return_value = _gemini_reply(json.dumps(reply))
        response = self.client.post('/api/connect-all', json={'startActor': 'X'})
        self.assertTrue(response.json['allLinked'])
        self.assertEqual(response.json['totalDegrees'], 14)

    @patch.dict('os.environ', {'GEMINI_API_KEY': 'fake_api_key'})
    @patch('urllib.request.urlopen')
    def test_unparseable_reply(self, mock_urlopen):
        mock_urlopen.return_value = _gemini_reply('not json')
        response = self.client.post('/api/connect-all', json={'startActor': 'Claire Foy'})
        self.assertEqual(response.status_code, 502)

    @patch.dict('os.environ', {'GEMINI_API_KEY': 'fake_api_key'})
    @patch('urllib.request.urlopen')
    def test_timeout(self, mock_urlopen):
        mock_urlopen.side_effect = TimeoutError('timed out')
        response = self.client.post('/api/connect-all', json={'startActor': 'Claire Foy'})
        self.assertEqual(response.status_code, 504)


if __name__ == '__main__':
    unittest.main()
