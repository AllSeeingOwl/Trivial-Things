"""Claude as an alternative to Gemini. The Anthropic client is replaced by a fake, so
these tests make no network requests and cost nothing."""
import io
import json
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import anthropic
import httpx2

import whovian_degrees_app as whovian_app

BOTH_KEYS = {'GEMINI_API_KEY': 'g-secret', 'ANTHROPIC_API_KEY': 'a-secret'}


def claude_reply(results, stop_reason='end_turn', model='claude-opus-5-6', stop_details=None):
    usage = SimpleNamespace(input_tokens=400, output_tokens=1600,
                            cache_read_input_tokens=0, cache_creation_input_tokens=0)
    content = [SimpleNamespace(type='thinking', thinking=''),
               SimpleNamespace(type='text', text=json.dumps({'results': results}))]
    return SimpleNamespace(model=model, stop_reason=stop_reason, stop_details=stop_details,
                           usage=usage, content=content)


def path_to(doctor):
    return {'doctor': doctor, 'found': True,
            'steps': [{'actor': 'Claire Foy', 'project': 'The Crown', 'coStar': doctor}]}


def api_error(cls, status):
    request = httpx2.Request('POST', 'https://api.anthropic.com/v1/messages')
    response = httpx2.Response(status, request=request)
    return cls('error from test', response=response, body=None)


class TestAiOptions(unittest.TestCase):
    def setUp(self):
        self.client = whovian_app.app.test_client()

    @patch.dict('os.environ', {'GEMINI_API_KEY': 'g'}, clear=True)
    def test_gemini_only(self):
        body = self.client.get('/api/ai-options').json
        self.assertEqual([p['id'] for p in body['providers']], ['gemini'])
        self.assertEqual(body['default'], 'gemini')

    @patch.dict('os.environ', BOTH_KEYS, clear=True)
    def test_both(self):
        body = self.client.get('/api/ai-options').json
        self.assertEqual([p['id'] for p in body['providers']], ['gemini', 'claude'])
        self.assertEqual(body['providers'][1]['name'], 'Claude (Anthropic)')
        self.assertNotIn('secret', json.dumps(body))  # no keys leak

    @patch.dict('os.environ', dict(BOTH_KEYS, WHOVIAN_AI_PROVIDER='claude'), clear=True)
    def test_server_default_comes_first(self):
        body = self.client.get('/api/ai-options').json
        self.assertEqual(body['default'], 'claude')

    @patch.dict('os.environ', BOTH_KEYS, clear=True)
    def test_claude_not_offered_without_sdk(self):
        with patch.object(whovian_app, 'anthropic', None):
            self.assertEqual(whovian_app.available_providers(), ['gemini'])


@patch.dict('os.environ', BOTH_KEYS, clear=True)
class TestClaudeSearch(unittest.TestCase):
    def setUp(self):
        whovian_app.IP_REQUESTS.clear()
        self.client = whovian_app.app.test_client()
        self.fake = MagicMock()
        patcher = patch.object(whovian_app, '_claude_client', return_value=self.fake)
        self.make_client = patcher.start()
        self.addCleanup(patcher.stop)

    def one(self, ai='claude', doctor='Matt Smith'):
        return self.client.post('/api/connect', json={'startActor': 'Claire Foy', 'targetDoctor': doctor, 'ai': ai})

    def test_request_shape(self):
        self.fake.beta.messages.create.return_value = claude_reply([path_to('Matt Smith')])
        with redirect_stdout(io.StringIO()) as log:
            body = self.one().json
        self.assertEqual(body['result']['source'], 'claude')
        self.assertEqual(body['result']['degrees'], 1)
        kwargs = self.fake.beta.messages.create.call_args.kwargs
        self.assertEqual(kwargs['model'], 'claude-opus-5-6')
        self.assertEqual(kwargs['fallbacks'], 'default')
        self.assertEqual(kwargs['betas'], ['server-side-fallback-2026-07-01'])
        self.assertEqual(kwargs['output_config']['effort'], 'medium')
        self.assertEqual(kwargs['output_config']['format'],
                         {'type': 'json_schema', 'schema': whovian_app.CLAUDE_SCHEMA})
        self.assertIn('Matt Smith', kwargs['messages'][0]['content'])
        self.assertNotIn('thinking', kwargs)
        self.make_client.assert_called_with('a-secret', whovian_app.GEMINI_TIMEOUT)
        # 400 in at $4/M and 1,600 out at $20/M
        self.assertIn('about $0.0336', log.getvalue())

    def test_model_without_server_fallback_uses_plain_endpoint(self):
        self.fake.messages.create.return_value = claude_reply([path_to('Matt Smith')], model='claude-haiku-5-5')
        with patch.object(whovian_app, 'CLAUDE_MODEL', 'claude-haiku-5-5'), redirect_stdout(io.StringIO()):
            body = self.one().json
        self.fake.beta.messages.create.assert_not_called()
        self.assertNotIn('fallbacks', self.fake.messages.create.call_args.kwargs)
        self.assertEqual(body['result']['source'], 'claude')

    def test_refusal(self):
        self.fake.beta.messages.create.return_value = claude_reply(
            [], stop_reason='refusal', stop_details=SimpleNamespace(category='frontier_llm'))
        with redirect_stdout(io.StringIO()):
            response = self.one()
        self.assertEqual(response.status_code, 502)
        self.assertIn('declined', response.json['error'])

    def test_schema_failure_is_discarded(self):
        self.fake.beta.messages.create.return_value = claude_reply([], stop_reason='schema_enforcement_failed')
        with redirect_stdout(io.StringIO()):
            self.assertEqual(self.one().status_code, 502)

    def test_errors(self):
        cases = [
            (api_error(anthropic.RateLimitError, 429), 503, 'usage limit'),
            (api_error(anthropic.OverloadedError, 529), 503, 'busy'),
            (anthropic.APITimeoutError(request=httpx2.Request('POST', 'https://api.anthropic.com/v1/messages')),
             504, 'too long'),
            (api_error(anthropic.AuthenticationError, 401), 500, 'configuration'),
            (api_error(anthropic.BadRequestError, 400), 502, 'Unexpected'),
        ]
        for exc, status, words in cases:
            with self.subTest(exc=type(exc).__name__):
                whovian_app.RESULT_CACHE.clear()
                whovian_app.IP_REQUESTS.clear()
                self.fake.beta.messages.create.side_effect = exc
                with redirect_stdout(io.StringIO()):
                    response = self.one()
                self.assertEqual(response.status_code, status)
                self.assertIn(words, response.json['error'])

    @patch('urllib.request.urlopen')
    def test_default_is_gemini_and_cache_is_per_ai(self, mock_urlopen):
        gemini = MagicMock()
        gemini.read.return_value = json.dumps({'candidates': [{'content': {'parts': [
            {'text': json.dumps({'results': [path_to('Matt Smith')]})}]}}]}).encode()
        gemini.__enter__.return_value = gemini
        mock_urlopen.return_value = gemini
        self.fake.beta.messages.create.return_value = claude_reply([path_to('Matt Smith')])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(self.one(ai=None).json['result']['source'], 'gemini')
            self.assertEqual(self.one(ai='claude').json['result']['source'], 'claude')
            self.assertEqual(self.one(ai='claude').json['result']['source'], 'claude')
        self.assertEqual(mock_urlopen.call_count, 1)
        self.assertEqual(self.fake.beta.messages.create.call_count, 1)

    def test_invalid_choice(self):
        for bad in ['gpt', 5, ['claude']]:
            with self.subTest(bad=bad):
                self.assertEqual(self.one(ai=bad).status_code, 400)

    def test_all_doctors(self):
        self.fake.beta.messages.create.return_value = claude_reply(
            [path_to(d) for d in whovian_app.DOCTOR_ACTORS])
        with redirect_stdout(io.StringIO()):
            body = self.client.post('/api/connect-all', json={'startActor': 'Claire Foy', 'ai': 'claude'}).json
        self.assertTrue(body['allLinked'])
        self.assertEqual(self.make_client.call_args.args[1], whovian_app.GEMINI_ALL_TIMEOUT)


@patch.dict('os.environ', {'GEMINI_API_KEY': 'g'}, clear=True)
@patch('urllib.request.urlopen')
class TestClaudeNotSetUp(unittest.TestCase):
    def test_asking_for_claude_uses_gemini(self, mock_urlopen):
        gemini = MagicMock()
        gemini.read.return_value = json.dumps({'candidates': [{'content': {'parts': [
            {'text': json.dumps({'results': [path_to('Matt Smith')]})}]}}]}).encode()
        gemini.__enter__.return_value = gemini
        mock_urlopen.return_value = gemini
        whovian_app.IP_REQUESTS.clear()
        with redirect_stdout(io.StringIO()):
            body = whovian_app.app.test_client().post('/api/connect', json={
                'startActor': 'Claire Foy', 'targetDoctor': 'Matt Smith', 'ai': 'claude'}).json
        self.assertEqual(body['result']['source'], 'gemini')


if __name__ == '__main__':
    unittest.main()
