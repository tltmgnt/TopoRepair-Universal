import json
import unittest
from unittest.mock import Mock, patch

from adapters import ENDPOINTS, MAX_RESPONSE, advisory, https_post, request_for
from toporepair import canonical, digest

CATEGORY = "resolve-dependencies"
TEXT = json.dumps({"action": "review-api-contract"})
FIXTURES = {
    "openai": {"status": "completed", "output": [{"type": "message", "role": "assistant", "status": "completed", "content": [{"type": "output_text", "text": TEXT}]}]},
    "xai": {"choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": TEXT}}]},
    "anthropic": {"role": "assistant", "stop_reason": "end_turn", "content": [{"type": "text", "text": TEXT}]},
    "google": {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": TEXT}]}}]},
}


class AdapterTests(unittest.TestCase):
    def test_default_no_transport(self):
        transport = Mock()
        with self.assertRaisesRegex(ValueError, "opt-in"):
            advisory("openai", "model", CATEGORY, transport=transport)
        transport.assert_not_called()

    def test_all_seven_requests_and_responses(self):
        for provider, (host, path, env) in ENDPOINTS.items():
            with self.subTest(provider=provider), patch.dict("os.environ", {env: "fixture-key"}, clear=True):
                transport = Mock(return_value=json.dumps(FIXTURES.get(provider, FIXTURES["xai"])).encode())
                result = advisory(provider, "model-1", CATEGORY, allow_live=True, transport=transport)
                transport.assert_called_once()
                actual_host, actual_path, headers, raw = transport.call_args.args
                self.assertEqual((actual_host, actual_path), (host, path.format(model="model-1")))
                self.assertIn("fixture-key", str(headers))
                self.assertNotIn("fixture-key", str(raw))
                self.assertIn(CATEGORY, raw.decode())
                self.assertFalse(result["report"]["execution_authorized"])
                self.assertEqual(result["sha256"], digest(canonical(result["report"])))
                self.assertNotIn("fixture-key", str(result))
                self.assertEqual(result["report"]["suggestion"], "review-api-contract")

    def test_credential_isolation_and_input_rejection(self):
        transport = Mock()
        with patch.dict("os.environ", {"XAI_API_KEY": "other-key"}, clear=True):
            with self.assertRaises(ValueError):
                advisory("openai", "model", CATEGORY, allow_live=True, transport=transport)
        for model, category in (("../escape", CATEGORY), ("model", "raw secret log")):
            with self.assertRaises(ValueError):
                request_for("google", model, category, "fixture-key")
        with self.assertRaises(ValueError):
            request_for("local", "model", CATEGORY, "fixture-key")
        transport.assert_not_called()

    def test_openai_privacy_and_no_tools(self):
        body = json.loads(request_for("openai", "model", CATEGORY, "key")[3])
        self.assertEqual(body["tools"], [])
        for field in ("store", "background", "stream"):
            self.assertIs(body[field], False)
        self.assertEqual(body["max_output_tokens"], 512)

    def test_malformed_and_oversized_responses(self):
        for raw in (b"x" * (MAX_RESPONSE + 1), b"not json", b'{"status":"incomplete"}', b'{"status":1,"status":2}'):
            with self.subTest(raw=raw[:30]), patch.dict("os.environ", {"OPENAI_API_KEY": "key"}, clear=True):
                with self.assertRaises(ValueError):
                    advisory("openai", "model", CATEGORY, allow_live=True, transport=Mock(return_value=raw))

    def test_transport_error_is_sanitized_and_not_retried(self):
        transport = Mock(side_effect=OSError("SECRET"))
        with patch.dict("os.environ", {"OPENAI_API_KEY": "key"}, clear=True):
            with self.assertRaisesRegex(ValueError, "transport failed") as error:
                advisory("openai", "model", CATEGORY, allow_live=True, transport=transport)
        self.assertNotIn("SECRET", str(error.exception))
        transport.assert_called_once()

    def test_https_rejects_redirect_and_closes(self):
        with patch("adapters.http.client.HTTPSConnection") as factory:
            connection = factory.return_value
            connection.getresponse.return_value.status = 302
            with self.assertRaises(ValueError):
                https_post("api.openai.com", "/v1/responses", {}, b"{}")
            connection.request.assert_called_once()
            connection.close.assert_called_once()

    def test_https_bounded_read_and_content_type(self):
        with patch("adapters.http.client.HTTPSConnection") as factory:
            connection = factory.return_value
            response = connection.getresponse.return_value
            response.status = 200
            response.getheader.return_value = "application/json; charset=utf-8"
            response.read.return_value = b"{}"
            self.assertEqual(https_post("api.openai.com", "/v1/responses", {}, b"{}"), b"{}")
            response.read.assert_called_once_with(MAX_RESPONSE + 1)
            response.getheader.return_value = "text/html"
            with self.assertRaises(ValueError):
                https_post("api.openai.com", "/v1/responses", {}, b"{}")

    def test_new_provider_contracts_and_credential_separation(self):
        expected = {
            "deepseek": ("api.deepseek.com", "/chat/completions", "DEEPSEEK_API_KEY"),
            "mistral": ("api.mistral.ai", "/v1/chat/completions", "MISTRAL_API_KEY"),
            "qwen": ("dashscope-intl.aliyuncs.com", "/compatible-mode/v1/chat/completions", "DASHSCOPE_INTL_API_KEY"),
        }
        self.assertEqual(len(ENDPOINTS), 7)
        for provider, endpoint in expected.items():
            with self.subTest(provider=provider):
                self.assertEqual(ENDPOINTS[provider], endpoint)
                host, path, headers, raw = request_for(provider, "test-model", CATEGORY, "provider-key")
                self.assertEqual((host, path), endpoint[:2])
                self.assertEqual(headers["Authorization"], "Bearer provider-key")
                body = json.loads(raw)
                self.assertEqual(body["model"], "test-model")
                self.assertEqual(body["max_tokens"], 512)
                self.assertIs(body["stream"], False)
                self.assertNotIn("tools", body)
                transport = Mock()
                with patch.dict("os.environ", {"OPENAI_API_KEY": "wrong-key"}, clear=True):
                    with self.assertRaises(ValueError):
                        advisory(provider, "test-model", CATEGORY, allow_live=True, transport=transport)
                transport.assert_not_called()

    def test_unapproved_destinations_rejected_before_connection(self):
        with patch("adapters.http.client.HTTPSConnection") as connect:
            for host, path in (
                ("attacker.invalid", "/chat/completions"),
                ("api.deepseek.com", "/v1/responses"),
                ("generativelanguage.googleapis.com", "/v1beta/models/../evil:generateContent"),
                ("api.mistral.ai", "/v1/chat/completions?key=secret"),
            ):
                with self.subTest(host=host, path=path), self.assertRaises(ValueError):
                    https_post(host, path, {}, b"{}")
            connect.assert_not_called()

    def test_live_advice_remains_ledger_compatible(self):
        from history import summarize
        for provider in ("deepseek", "mistral", "qwen"):
            with self.subTest(provider=provider), patch.dict("os.environ", {ENDPOINTS[provider][2]: "fixture-key"}, clear=True):
                packet = advisory(provider, "test-model", CATEGORY, allow_live=True,
                                  transport=Mock(return_value=json.dumps(FIXTURES["xai"]).encode()))
                row = summarize(packet)
                self.assertEqual(row["provider"], provider)
                self.assertEqual(row["model_sha256"], digest("test-model"))
                self.assertNotIn("fixture-key", canonical(row))


if __name__ == "__main__":
    unittest.main()
