import copy
import os
from pathlib import Path
import tempfile
import unittest

from release_receipt import read_key, seal, verify
from toporepair import canonical, digest

KEY = b"\x01" * 32  # Test fixture only; never an operational key.
COMMIT = "a" * 40


def packet():
    report = {"schema": 2, "source_commit": "b" * 40, "passed": 73, "skipped": 0,
              "pending": ["security-audit"], "release_disposition": "HOLD",
              "execution_authorized": False}
    return {"report": report, "sha256": digest(canonical(report))}


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.packet = packet()
        self.scope = {"subject_commit": COMMIT, "expected_report_sha256": self.packet["sha256"]}
        self.receipt = seal(self.packet, KEY, **self.scope)

    def test_roundtrip_deterministic_advisory(self):
        self.assertEqual(self.receipt, seal(self.packet, KEY, **self.scope))
        self.assertTrue(verify(self.packet, self.receipt, KEY, **self.scope))
        self.assertIs(self.receipt["receipt"]["execution_authorized"], False)
        self.assertEqual(self.receipt["receipt"]["release_disposition"], "HOLD")
        self.assertNotIn(KEY.hex(), canonical(self.receipt))

    def test_wrong_key_or_tag_rejected(self):
        with self.assertRaises(ValueError):
            verify(self.packet, self.receipt, b"\x02" * 32, **self.scope)
        forged = copy.deepcopy(self.receipt)
        forged["hmac_sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            verify(self.packet, forged, KEY, **self.scope)

    def test_rehashed_report_rejected_against_reviewed_digest(self):
        altered = copy.deepcopy(self.packet)
        altered["report"]["passed"] = 999
        altered["sha256"] = digest(canonical(altered["report"]))
        with self.assertRaises(ValueError):
            seal(altered, KEY, **self.scope)
        with self.assertRaises(ValueError):
            verify(altered, self.receipt, KEY, subject_commit=COMMIT,
                   expected_report_sha256=altered["sha256"])

    def test_cross_commit_replay_and_receipt_substitution_rejected(self):
        with self.assertRaises(ValueError):
            verify(self.packet, self.receipt, KEY, **{**self.scope, "subject_commit": "c" * 40})
        for field, value in (("repository", "other/repo"), ("execution_authorized", 0),
                             ("source_commit", "d" * 40), ("schema", True)):
            modified = copy.deepcopy(self.receipt)
            modified["receipt"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                verify(self.packet, modified, KEY, **self.scope)

    def test_non_advisory_and_invalid_counts_rejected(self):
        for field, value in (("execution_authorized", True), ("execution_authorized", 0),
                             ("release_disposition", "APPROVED"), ("schema", 2.0),
                             ("skipped", False), ("skipped", 1), ("passed", True)):
            altered = copy.deepcopy(self.packet)
            altered["report"][field] = value
            altered["sha256"] = digest(canonical(altered["report"]))
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                seal(altered, KEY, subject_commit=COMMIT, expected_report_sha256=altered["sha256"])

    def test_explicit_scope_and_key_length_required(self):
        for key in (b"", b"x" * 31, b"x" * 33, "x" * 32):
            with self.assertRaises(ValueError):
                seal(self.packet, key, **self.scope)
        for scope in ({"subject_commit": "main"}, {"expected_report_sha256": "latest"}):
            with self.assertRaises(ValueError):
                seal(self.packet, KEY, **{**self.scope, **scope})

    def test_private_key_file_and_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "key"
            path.write_bytes(KEY)
            path.chmod(0o600)
            self.assertEqual(read_key(path), KEY)
            link = Path(tmp) / "link"
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                read_key(link)
            if os.name == "posix":
                path.chmod(0o644)
                with self.assertRaises(ValueError):
                    read_key(path)
                path.chmod(0o600)
            path.write_bytes(KEY + b"x")
            with self.assertRaises(ValueError):
                read_key(path)


if __name__ == "__main__":
    unittest.main()
