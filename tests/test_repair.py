import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from repair import BASELINE_FAILURE, repair, sha
from toporepair import canonical, digest


class RepairTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = {"bug.py": b"value = 1\n",
                     "regression.py": b"from bug import value\nraise SystemExit(0 if value == 2 else 42)\n",
                     "security.py": b"from bug import value\nraise SystemExit(0 if value == 2 else 1)\n",
                     "review.py": b"from pathlib import Path\nassert Path('bug.py').read_text() == 'value = 2\\n'\n"}
        self.plan = {"files": {}, "target": "bug.py", "old": "value = 1", "new": "value = 2",
                     "gates": {"regression": "regression.py", "security": "security.py", "independent-check": "review.py"}}
        for name, data in self.data.items():
            self.write(name, data)

    def write(self, name, data):
        (self.root / name).write_bytes(data)
        self.plan["files"][name] = sha(data)

    def run_plan(self):
        return repair(self.root, self.plan, digest(canonical(self.plan)), allow_run=True)

    def test_reproduce_then_pass_and_preserve_source(self):
        packet = self.run_plan()
        report = packet["report"]
        self.assertEqual(report["status"], "candidate-review-required")
        self.assertEqual(report["schema"], 2)
        self.assertEqual(len(report["results"]), 4)
        self.assertEqual(report["results"]["baseline-regression"]["exit_code"], BASELINE_FAILURE)
        self.assertTrue(all(v["status"] == "passed" for v in report["results"].values()))
        self.assertEqual(report["patch_sha256"], digest(report["patch"]))
        self.assertEqual(packet["sha256"], digest(canonical(report)))
        self.assertFalse(report["execution_authorized"])
        self.assertEqual({p.name: p.read_bytes() for p in self.root.iterdir()}, self.data)

    def test_approval_required_and_stale_approval(self):
        with patch("repair.run_gate") as gate:
            with self.assertRaises(ValueError):
                repair(self.root, self.plan, digest(canonical(self.plan)))
            with self.assertRaises(ValueError):
                repair(self.root, self.plan, "0" * 64, allow_run=True)
            gate.assert_not_called()

    def test_baseline_must_fail(self):
        self.write("regression.py", b"raise SystemExit(0)\n")
        report = self.run_plan()["report"]
        self.assertEqual(report["results"]["baseline-regression"]["status"], "failed")
        self.assertEqual(report["results"]["regression"]["status"], "blocked")
        self.assertNotIn("patch", report)

    def test_security_failure_withholds_patch(self):
        self.write("security.py", b"raise SystemExit(1)\n")
        report = self.run_plan()["report"]
        self.assertEqual(report["results"]["security"]["status"], "failed")
        self.assertEqual(report["results"]["independent-check"]["status"], "blocked")
        self.assertNotIn("patch", report)

    def test_stale_source_and_symlink_rejected(self):
        (self.root / "bug.py").write_text("value = 3\n")
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            self.run_plan()
        (self.root / "bug.py").unlink()
        (self.root / "bug.py").symlink_to(self.root / "security.py")
        with self.assertRaisesRegex(ValueError, "symlink"):
            self.run_plan()

    def test_path_and_gate_policy(self):
        original = copy.deepcopy(self.plan)
        for edit in (lambda p: p["files"].update({"../escape": "a" * 64}),
                     lambda p: p["gates"].pop("security"),
                     lambda p: p["gates"].update({"security": "regression.py"})):
            self.plan = copy.deepcopy(original)
            edit(self.plan)
            with self.assertRaises(ValueError):
                self.run_plan()

    def test_workspace_mutation_withholds_patch(self):
        self.write("security.py", b"from pathlib import Path\nPath('unexpected').write_text('x')\n")
        report = self.run_plan()["report"]
        self.assertEqual(report["results"]["security"]["reason"], "workspace-mutated")
        self.assertNotIn("patch", report)

    def test_timeout_withholds_patch(self):
        self.write("regression.py", b"import time\ntime.sleep(2)\n")
        with patch("repair.TIMEOUT", 0.05):
            report = self.run_plan()["report"]
        self.assertEqual(report["results"]["baseline-regression"]["reason"], "runner-error-or-timeout")
        self.assertNotIn("patch", report)


if __name__ == "__main__":
    unittest.main()
