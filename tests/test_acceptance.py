import itertools
import unittest

from acceptance import assess, CONCLUSIONS, PENDING, REQUIRED
from toporepair import canonical, digest

COMMIT = "a" * 40
GREEN = dict.fromkeys(REQUIRED, "success")


class AcceptanceTests(unittest.TestCase):
    def test_all_conclusion_combinations(self):
        for values in itertools.product(CONCLUSIONS, repeat=len(REQUIRED)):
            conclusions = dict(zip(REQUIRED, values))
            report = assess(COMMIT, 123, 1, conclusions)["report"]
            self.assertEqual(report["engineering_gate"],
                             "passed" if all(v == "success" for v in values) else "blocked")
            self.assertEqual(report["release_disposition"], "HOLD")
            self.assertIs(report["execution_authorized"], False)
            self.assertIs(report["publication_authorized"], False)
            self.assertEqual(report["pending"], list(PENDING))

    def test_exact_required_groups(self):
        for conclusions in ({}, {"offline-validation": "success"},
                            {**GREEN, "unexpected": "success"}, None):
            with self.subTest(conclusions=conclusions), self.assertRaises(ValueError):
                assess(COMMIT, 123, 1, conclusions)

    def test_reject_unsupported_or_nonstring_conclusions(self):
        for value in ("neutral", "pending", True, None, [], "SUCCESS"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                assess(COMMIT, 123, 1, {**GREEN, "sandbox-acceptance": value})

    def test_exact_commit_and_positive_integer_identity(self):
        for commit in ("main", "a" * 39, "A" * 40, None):
            with self.assertRaises(ValueError):
                assess(commit, 123, 1, GREEN)
        for run, attempt in ((True, 1), (1, False), (0, 1), (1, 0), ("123", 1)):
            with self.assertRaises(ValueError):
                assess(COMMIT, run, attempt, GREEN)

    def test_deterministic_digest_and_run_binding(self):
        packet = assess(COMMIT, 123, 1, GREEN)
        self.assertEqual(packet["sha256"], digest(canonical(packet["report"])))
        self.assertEqual(packet, assess(COMMIT, 123, 1, dict(reversed(list(GREEN.items())))))
        for changed in (assess("b" * 40, 123, 1, GREEN), assess(COMMIT, 124, 1, GREEN),
                        assess(COMMIT, 123, 2, GREEN)):
            self.assertNotEqual(changed["sha256"], packet["sha256"])

    def test_input_not_mutated_or_shared(self):
        conclusions = dict(GREEN)
        packet = assess(COMMIT, 123, 1, conclusions)
        self.assertEqual(conclusions, GREEN)
        conclusions["offline-validation"] = "failure"
        self.assertEqual(packet["report"]["required_job_groups"], GREEN)


if __name__ == "__main__":
    unittest.main()
