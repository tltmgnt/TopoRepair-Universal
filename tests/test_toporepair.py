import json
import unittest
from graphlib import CycleError
from toporepair import analyze, candidate, canonical, classify, digest, proposal, strict_json, topology, PROFILES


class RepairTests(unittest.TestCase):
    def test_impact_and_cycle(self):
        graph = {"sdk": [], "client": ["sdk"], "tests": ["client"], "other": []}
        self.assertEqual(topology(graph, ["sdk"]), ["sdk", "client", "tests"])
        with self.assertRaises(CycleError):
            topology({"a": ["b"], "b": ["a"]}, ["a"])
        with self.assertRaises(ValueError):
            topology({"a": ["missing"]}, ["a"])

    def test_classification_priority(self):
        self.assertEqual(classify("Requires-Python >=3.11"), "resolve-dependencies")
        self.assertEqual(classify("hash mismatch; CVE-2026-1234"), "verify-evidence")
        self.assertEqual(classify("execute arbitrary commands"), "review-manually")

    def test_all_provider_profiles(self):
        text = json.dumps({"action": "review-api-contract"})
        fixtures = {
            "responses": {"status": "completed", "output": [{"type": "message", "role": "assistant", "status": "completed", "content": [{"type": "output_text", "text": text}]}]},
            "chat": {"choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": text}}]},
            "messages": {"role": "assistant", "stop_reason": "end_turn", "content": [{"type": "text", "text": text}]},
            "gemini": {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": text}]}}]},
            "direct": {"action": "review-api-contract"},
        }
        for provider, protocol in PROFILES.items():
            with self.subTest(provider=provider):
                self.assertEqual(proposal(provider, fixtures[protocol]), "review-api-contract")

    def test_untrusted_proposals_rejected(self):
        for value in ({"action": "shell"}, {"action": "review-manually", "command": "run"}, {"action": []}):
            with self.assertRaises(ValueError):
                proposal("local", value)
        with self.assertRaises(ValueError):
            proposal("openai", {"status": "incomplete", "output": []})
        with self.assertRaises(ValueError):
            proposal("xai", {"choices": [{"finish_reason": "stop", "message": {"role": "assistant", "tool_calls": [{}], "content": '{"action":"review-manually"}'}}]})

    def test_duplicate_and_nonfinite_json(self):
        for text in ('{"action":1,"action":2}', '{"x":NaN}'):
            with self.assertRaises(ValueError):
                strict_json(text)

    def test_candidate_hash_and_ambiguity(self):
        source = "sdk==1\n"
        result = candidate(source, digest(source), "sdk==1", "sdk==2")
        self.assertEqual(result["candidate_text"], "sdk==2\n")
        self.assertEqual(result["candidate_sha256"], digest("sdk==2\n"))
        for old, sha in (("sdk", "0" * 64), ("missing", digest(source)), ("", digest(source))):
            with self.assertRaises(ValueError):
                candidate(source, sha, old, "new")
        with self.assertRaises(ValueError):
            candidate("aa", digest("aa"), "a", "b")

    def test_evidence_not_authorization(self):
        packet = analyze({"graph": {"sdk": []}, "changed": ["sdk"], "diagnostic": "Requires-Python SECRET", "provider": "local", "response": {"action": "review-manually"}})
        self.assertEqual(packet["sha256"], digest(canonical(packet["report"])))
        self.assertFalse(packet["report"]["execution_authorized"])
        self.assertEqual(packet["report"]["recommended_action"], "resolve-dependencies")
        self.assertNotIn("SECRET", json.dumps(packet))


if __name__ == "__main__":
    unittest.main()
