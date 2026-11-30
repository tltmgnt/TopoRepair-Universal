import itertools
import json
from pathlib import Path
import subprocess
import sys
import unittest

from acceptance import assess, assess_operational, CONCLUSIONS, PENDING, REQUIRED, OPERATIONAL_REQUIRED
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


class OperationalAcceptanceTests(unittest.TestCase):
    def test_every_required_group_independently_blocks(self):
        green = dict.fromkeys(OPERATIONAL_REQUIRED, "success")
        self.assertEqual(len(green), 8)
        for name in OPERATIONAL_REQUIRED:
            for status in ("failure", "cancelled", "skipped"):
                with self.subTest(name=name, status=status):
                    report = assess_operational(COMMIT, 123, 1, {**green, name: status})["report"]
                    self.assertEqual(report["operational_gate"], "blocked")
                    self.assertEqual(report["blocked_job_groups"], [name])
                    self.assertEqual(report["release_disposition"], "HOLD")
                    self.assertIs(report["execution_authorized"], False)
                    self.assertIs(report["publication_authorized"], False)

    def test_engineering_can_pass_while_native_security_blocks(self):
        green = dict.fromkeys(OPERATIONAL_REQUIRED, "success")
        green["native-hedgeops-candidate"] = "failure"
        report = assess_operational(COMMIT, 123, 1, green)["report"]
        self.assertEqual(report["engineering_gate"], "passed")
        self.assertEqual(report["operational_gate"], "blocked")

    def test_exact_operational_roster_and_conclusions(self):
        green = dict.fromkeys(OPERATIONAL_REQUIRED, "success")
        for candidate in ({}, GREEN, {**green, "extra": "success"},
                          {**green, "native-mathos": "neutral"},
                          {**green, "native-mathos": True}):
            with self.assertRaises(ValueError):
                assess_operational(COMMIT, 123, 1, candidate)

    def test_green_is_advisory_and_digest_bound(self):
        green = dict.fromkeys(OPERATIONAL_REQUIRED, "success")
        packet = assess_operational(COMMIT, 123, 1, green)
        report = packet["report"]
        self.assertEqual(report["operational_gate"], "passed")
        self.assertEqual(report["blocked_job_groups"], [])
        self.assertEqual(report["pending"], list(PENDING))
        self.assertEqual(report["release_disposition"], "HOLD")
        self.assertIs(report["publication_authorized"], False)
        self.assertIs(report["execution_authorized"], False)
        self.assertEqual(packet["sha256"], digest(canonical(report)))
        self.assertEqual(packet, assess_operational(COMMIT, 123, 1, dict(reversed(list(green.items())))))
        self.assertNotEqual(packet["sha256"], assess_operational(COMMIT, 123, 2, green)["sha256"])
        self.assertNotEqual(packet["sha256"], assess(COMMIT, 123, 1, GREEN)["sha256"])



class AcceptanceProcessTests(unittest.TestCase):
    def invoke(self, groups, operational=False):
        root = Path(__file__).resolve().parents[1]
        args = [sys.executable, "-I", "-B", "-c",
                'import sys; sys.path.insert(0, "."); from acceptance import main; raise SystemExit(main())',
                "--commit", COMMIT, "--run-id", "123", "--attempt", "1"]
        if operational:
            args.append("--operational")
        for name, status in groups.items():
            args.extend(["--" + name, status])
        return subprocess.run(args, cwd=root, capture_output=True, text=True, timeout=15)

    def test_engineering_cli_exit_status_matches_report(self):
        for status in CONCLUSIONS:
            result = self.invoke({**GREEN, "sandbox-acceptance": status})
            report = json.loads(result.stdout)["report"]
            self.assertEqual(result.returncode, 0 if status == "success" else 1)
            self.assertEqual(report["engineering_gate"], "passed" if status == "success" else "blocked")

    def test_operational_cli_exit_status_matches_report_and_missing_group_fails(self):
        green = dict.fromkeys(OPERATIONAL_REQUIRED, "success")
        for status in CONCLUSIONS:
            result = self.invoke({**green, "native-hedgeops-candidate": status}, operational=True)
            report = json.loads(result.stdout)["report"]
            self.assertEqual(result.returncode, 0 if status == "success" else 1)
            self.assertEqual(report["operational_gate"], "passed" if status == "success" else "blocked")
            self.assertEqual(report["engineering_gate"], "passed")
        del green["native-mathos"]
        result = self.invoke(green, operational=True)
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
