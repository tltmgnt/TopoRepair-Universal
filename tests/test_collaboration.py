import copy
import json
import unittest

from collaboration import review, verify
from toporepair import canonical, digest, PROFILES


def fixture(action="resolve-dependencies"):
    incident = {"graph": {"sdk": [], "client": ["sdk"]}, "changed": ["sdk"],
                "diagnostic": "Requires-Python SECRET_FIXTURE"}
    context = digest(canonical(incident))
    text = json.dumps({"action": action})
    shapes = {
        "direct": {"action": action},
        "chat": {"choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": text}}]},
        "responses": {"status": "completed", "output": [{"type": "message", "role": "assistant", "status": "completed", "content": [{"type": "output_text", "text": text}]}]},
        "messages": {"stop_reason": "end_turn", "role": "assistant", "content": [{"type": "text", "text": text}]},
        "gemini": {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": text}]}}]},
    }
    return {"incident": incident, "providers": list(PROFILES), "submissions": {
        provider: {"incident_sha256": context, "response": copy.deepcopy(shapes[protocol])}
        for provider, protocol in PROFILES.items()}}


class CollaborationTests(unittest.TestCase):
    def test_all_profiles_aligned_but_not_authorized(self):
        request = fixture()
        packet = review(request)
        report = packet["report"]
        self.assertEqual(report["counts"]["resolve-dependencies"], 10)
        self.assertEqual(report["status"], "aligned-review-required")
        self.assertFalse(report["execution_authorized"])
        self.assertTrue(report["fresh_validation_required"])
        self.assertNotIn("SECRET_FIXTURE", canonical(packet))
        self.assertTrue(verify(request, packet))

    def test_unanimous_wrong_advice_does_not_override_local(self):
        report = review(fixture("review-manually"))["report"]
        self.assertEqual(report["consensus"], "review-manually")
        self.assertEqual(report["deterministic_action"], "resolve-dependencies")
        self.assertEqual(report["status"], "disagreement-review-required")

    def test_majority_not_unanimous(self):
        request = fixture()
        request["submissions"]["local"]["response"] = {"action": "review-security"}
        report = review(request)["report"]
        self.assertIsNone(report["consensus"])
        self.assertEqual(report["counts"]["resolve-dependencies"], 9)
        self.assertEqual(report["status"], "disagreement-review-required")

    def test_missing_and_stale_votes(self):
        request = fixture()
        del request["submissions"]["google"]
        request["submissions"]["local"]["incident_sha256"] = "0" * 64
        report = review(request)["report"]
        self.assertEqual(report["votes"]["google"]["status"], "missing")
        self.assertEqual(report["votes"]["local"]["status"], "rejected")
        self.assertEqual(report["status"], "incomplete-review-required")
        self.assertIsNone(report["consensus"])

    def test_malformed_or_tool_response_rejected(self):
        request = fixture()
        request["submissions"]["openai"]["response"] = {"status": "incomplete"}
        request["submissions"]["xai"]["response"]["choices"][0]["message"]["tool_calls"] = [{}]
        report = review(request)["report"]
        for provider in ("openai", "xai"):
            self.assertEqual(report["votes"][provider]["reason"], "invalid-response")
        self.assertIsNone(report["consensus"])

    def test_invalid_roster_rejected(self):
        for roster in (["local"], ["local", "local"], ["local", "unknown"]):
            request = fixture()
            request["providers"] = roster
            with self.assertRaises(ValueError):
                review(request)

    def test_replay_rejects_rehashed_type_alias_and_changed_request(self):
        request = fixture()
        packet = review(request)
        packet["report"]["execution_authorized"] = 0
        packet["sha256"] = digest(canonical(packet["report"]))
        with self.assertRaises(ValueError):
            verify(request, packet)
        packet = review(request)
        request["incident"]["diagnostic"] += " changed"
        with self.assertRaises(ValueError):
            verify(request, packet)

    def test_deterministic_and_nonmutating(self):
        request = fixture()
        before = copy.deepcopy(request)
        self.assertEqual(review(request), review(request))
        self.assertEqual(request, before)


if __name__ == "__main__":
    unittest.main()
