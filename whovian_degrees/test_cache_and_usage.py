import json
import unittest
from unittest.mock import patch, MagicMock

import whovian_degrees_app as whovian_app


def gemini_reply(results, usage=None):
    body = {'candidates': [{'content': {'parts': [{'text': json.dumps({'results': results})}]}}]}
    if usage is not None:
        body['usageMetadata'] = usage
    response = MagicMock()
    response.read.return_value = json.dumps(body).encode('utf-8')
    response.__enter__.return_value = response
    return response


def path_to(doctor):
    return {'doctor': doctor, 'found': True,
            'steps': [{'actor': 'Claire Foy', 'project': 'The Crown', 'coStar': doctor}]}


@patch.dict('os.environ', {'GEMINI_API_KEY': 'g'}, clear=True)
@patch('urllib.request.urlopen')
class TestCache(unittest.TestCase):
    def setUp(self):
        whovian_app.IP_REQUESTS.clear()
        self.client = whovian_app.app.test_client()

    def one(self, actor='Claire Foy', doctor='Matt Smith'):
        return self.client.post('/api/connect', json={'startActor': actor, 'targetDoctor': doctor})

    def test_repeat_search_uses_cache(self, mock_urlopen):
        mock_urlopen.return_value = gemini_reply([path_to('Matt Smith')])
        first = self.one().json
        second = self.one(actor='  claire   FOY ').json  # case and spacing don't matter
        self.assertEqual(mock_urlopen.call_count, 1)
        self.assertEqual(first['result'], second['result'])

    def test_different_doctor_is_not_cached(self, mock_urlopen):
        mock_urlopen.side_effect = [gemini_reply([path_to('Matt Smith')]),
                                    gemini_reply([path_to('David Tennant')])]
        self.one(doctor='Matt Smith')
        self.one(doctor='David Tennant')
        self.assertEqual(mock_urlopen.call_count, 2)

    def test_all_doctors_search_answers_one_doctor_search(self, mock_urlopen):
        mock_urlopen.return_value = gemini_reply([path_to(d) for d in whovian_app.DOCTOR_ACTORS])
        self.client.post('/api/connect-all', json={'startActor': 'Claire Foy'})
        body = self.one(doctor='Peter Capaldi').json
        self.assertEqual(mock_urlopen.call_count, 1)
        self.assertEqual(body['result']['doctor'], 'Peter Capaldi')
        self.assertEqual(body['result']['steps'][0]['coStar'], 'Peter Capaldi')

    def test_cached_copy_cannot_be_changed_by_caller(self, mock_urlopen):
        mock_urlopen.return_value = gemini_reply([path_to('Matt Smith')])
        results, _ = whovian_app.find_paths('Claire Foy', ['Matt Smith'], 5)
        results[0]['steps'].clear()
        again, _ = whovian_app.find_paths('Claire Foy', ['Matt Smith'], 5)
        self.assertEqual(len(again[0]['steps']), 1)

    def test_entries_expire(self, mock_urlopen):
        mock_urlopen.return_value = gemini_reply([path_to('Matt Smith')])
        with patch('time.time', return_value=1000.0):
            self.one()
        with patch('time.time', return_value=1000.0 + whovian_app.CACHE_TTL + 1):
            self.one()
        self.assertEqual(mock_urlopen.call_count, 2)

    def test_cache_size_is_capped(self, mock_urlopen):
        with patch.object(whovian_app, 'CACHE_MAX_ENTRIES', 2):
            for name in ('A', 'B', 'C'):
                whovian_app.cache_put(name, ['Matt Smith'], [])
            self.assertEqual(len(whovian_app.RESULT_CACHE), 2)
            self.assertIsNone(whovian_app.cache_get('A', ['Matt Smith']))

    def test_errors_are_not_cached(self, mock_urlopen):
        mock_urlopen.side_effect = [TimeoutError('slow'), gemini_reply([path_to('Matt Smith')])]
        self.assertEqual(self.one().status_code, 504)
        self.assertEqual(self.one().status_code, 200)
        self.assertEqual(mock_urlopen.call_count, 2)

    @patch.dict('os.environ', {'GEMINI_API_KEY': 'g', 'TMDB_API_KEY': 't'})
    def test_not_cached_when_tmdb_check_fails(self, mock_urlopen):
        def route(req, timeout=None):
            if 'generativelanguage' in req.full_url:
                return gemini_reply([path_to('Matt Smith')])
            raise TimeoutError('TMDB slow')
        mock_urlopen.side_effect = route
        self.one()
        self.assertEqual(len(whovian_app.RESULT_CACHE), 0)


@patch.dict('os.environ', {'GEMINI_API_KEY': 'g'}, clear=True)
@patch('urllib.request.urlopen')
class TestUsageLogging(unittest.TestCase):
    def setUp(self):
        whovian_app.IP_REQUESTS.clear()
        self.client = whovian_app.app.test_client()

    def test_logs_tokens_and_cost(self, mock_urlopen):
        mock_urlopen.return_value = gemini_reply(
            [path_to('Matt Smith')],
            {'promptTokenCount': 400, 'candidatesTokenCount': 200, 'thoughtsTokenCount': 1800})
        with patch('builtins.print') as mock_print:
            self.client.post('/api/connect', json={'startActor': 'Claire Foy', 'targetDoctor': 'Matt Smith'})
        logged = ' '.join(str(c[0][0]) for c in mock_print.call_args_list)
        self.assertIn('400 in, 200 out, 1,800 thinking', logged)
        # 400 x $1.50/M + 2,000 x $7.50/M = $0.0006 + $0.015
        self.assertIn('$0.0156', logged)
        self.assertIn('since server start: 1 requests', logged)
        self.assertEqual(whovian_app.USAGE_TOTALS['input'], 400)
        self.assertEqual(whovian_app.USAGE_TOTALS['output'], 2000)

    def test_missing_usage_is_harmless(self, mock_urlopen):
        mock_urlopen.return_value = gemini_reply([path_to('Matt Smith')])
        response = self.client.post('/api/connect', json={'startActor': 'Claire Foy', 'targetDoctor': 'Matt Smith'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(whovian_app.USAGE_TOTALS['requests'], 1)
        self.assertEqual(whovian_app.USAGE_TOTALS['cost'], 0)

    def test_prices_can_be_changed(self, mock_urlopen):
        with patch.object(whovian_app, 'GEMINI_PRICE_INPUT_PER_M', 0.75), \
             patch.object(whovian_app, 'GEMINI_PRICE_OUTPUT_PER_M', 3.75):
            line = whovian_app.record_usage({'promptTokenCount': 1_000_000, 'candidatesTokenCount': 1_000_000})
        self.assertIn('$4.5000', line)


@patch.dict('os.environ', {'GEMINI_API_KEY': 'g'}, clear=True)
@patch('time.sleep')
@patch('urllib.request.urlopen')
class TestQuotaMessage(unittest.TestCase):
    def test_quota_exceeded_says_so(self, mock_urlopen, mock_sleep):
        import io
        import urllib.error
        body = json.dumps({'error': {'message': 'You exceeded your current quota'}}).encode('utf-8')
        mock_urlopen.side_effect = [urllib.error.HTTPError('u', 429, 'q', {}, io.BytesIO(body)) for _ in range(3)]
        whovian_app.IP_REQUESTS.clear()
        response = whovian_app.app.test_client().post(
            '/api/connect', json={'startActor': 'Claire Foy', 'targetDoctor': 'Matt Smith'})
        self.assertEqual(response.status_code, 503)
        self.assertIn('usage limit', response.json['error'])


if __name__ == '__main__':
    unittest.main()
