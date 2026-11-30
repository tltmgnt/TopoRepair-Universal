import json
import unittest
from unittest.mock import Mock, patch

from adapters import (ENDPOINTS, LIVE_PROVIDERS, MAX_RESPONSE, advisory, https_post,
                      local_advisory, loopback_post, request_for)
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

    def test_all_eight_requests_and_responses(self):
        for provider, (host, path, env) in ENDPOINTS.items():
            with self.subTest(provider=provider), patch.dict("os.environ", {env: "fixture-key"}, clear=True):
                transport = Mock(return_value=json.dumps(FIXTURES.get(provider, FIXTURES["xai"])).encode())
                model = "org/model-1:together" if provider == "huggingface" else "model-1"
                result = advisory(provider, model, CATEGORY, allow_live=True, transport=transport)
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
        self.assertEqual(len(ENDPOINTS), 8)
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

    def test_hf_explicit_route_and_credential(self):
        model = "meta-llama/Llama-test:together"
        host, path, headers, raw = request_for("huggingface", model, CATEGORY, "fixture-key")
        self.assertEqual((host, path), ("router.huggingface.co", "/v1/chat/completions"))
        self.assertEqual(headers["Authorization"], "Bearer fixture-key")
        self.assertEqual(json.loads(raw)["model"], model)
        self.assertNotIn("fixture-key", raw.decode())
        for invalid in ("org/model", "org/model:fastest", "org/model:cheapest",
                        "org/model:auto", "../model:together", "org/model:unknown"):
            with self.subTest(model=invalid), self.assertRaises(ValueError):
                request_for("huggingface", invalid, CATEGORY, "fixture-key")
        transport = Mock()
        with patch.dict("os.environ", {"OPENAI_API_KEY": "wrong"}, clear=True):
            with self.assertRaises(ValueError):
                advisory("huggingface", model, CATEGORY, allow_live=True, transport=transport)
        transport.assert_not_called()

    def test_local_requires_separate_consent_and_no_cloud_credentials(self):
        transport = Mock(return_value=json.dumps(FIXTURES["xai"]).encode())
        with patch.dict("os.environ", {"HF_TOKEN": "cloud-secret", "OPENAI_API_KEY": "another-secret"}, clear=True):
            with self.assertRaisesRegex(ValueError, "local opt-in"):
                local_advisory("llama:8b", CATEGORY, transport=transport)
            with self.assertRaises(ValueError):
                advisory("local", "llama:8b", CATEGORY, allow_live=True, transport=transport)
            transport.assert_not_called()
            result = local_advisory("llama:8b", CATEGORY, allow_local=True, transport=transport)
        transport.assert_called_once()
        self.assertEqual(json.loads(transport.call_args.args[0])["model"], "llama:8b")
        self.assertNotIn("secret", transport.call_args.args[0].decode())
        self.assertEqual(result["report"]["provider"], "local")
        self.assertFalse(result["report"]["execution_authorized"])
        self.assertEqual(len(LIVE_PROVIDERS), 9)

    def test_loopback_fixed_address_no_auth_redirect_or_cloud_transport(self):
        with patch("adapters.http.client.HTTPConnection") as factory, patch("adapters.http.client.HTTPSConnection") as https:
            conn = factory.return_value
            conn.getresponse.return_value.status = 302
            with self.assertRaises(ValueError):
                loopback_post(b"{}")
            factory.assert_called_once_with("127.0.0.1", 11434, timeout=30)
            conn.request.assert_called_once_with("POST", "/v1/chat/completions", body=b"{}",
                headers={"Content-Type": "application/json", "Accept": "application/json"})
            conn.close.assert_called_once()
            https.assert_not_called()

    def test_local_rejects_unapproved_models_and_invalid_responses(self):
        transport = Mock()
        for model in ("../model", "https://example.org", "model\ninjected"):
            with self.subTest(model=model), self.assertRaises(ValueError):
                local_advisory(model, CATEGORY, allow_local=True, transport=transport)
        transport.assert_not_called()
        for raw in (b"{}", b"x" * (MAX_RESPONSE + 1),
                    b'{"choices":[{"finish_reason":"tool_calls","message":{"role":"assistant","tool_calls":[{}]}}]}'):
            with self.subTest(raw=raw[:50]), self.assertRaises(ValueError):
                local_advisory("llama:8b", CATEGORY, allow_local=True, transport=Mock(return_value=raw))

    def test_new_routes_preserve_minimized_ledger_evidence(self):
        from history import summarize, validate_summary
        raw = json.dumps(FIXTURES["xai"]).encode()
        with patch.dict("os.environ", {"HF_TOKEN": "fixture-key"}, clear=True):
            hosted = advisory("huggingface", "meta-llama/Llama-test:together", CATEGORY,
                              allow_live=True, transport=Mock(return_value=raw))
        local = local_advisory("llama:8b", CATEGORY, allow_local=True, transport=Mock(return_value=raw))
        for packet in (hosted, local):
            row = validate_summary(summarize(packet))
            self.assertEqual(row["model_sha256"], digest(packet["report"]["model"]))
            self.assertNotIn(packet["report"]["model"], canonical(row))
            self.assertNotIn("fixture-key", canonical(row))


if __name__ == "__main__":
    unittest.main()
