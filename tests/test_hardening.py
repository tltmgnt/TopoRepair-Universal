"""Regression checks for explicit baseline signals and patch round-tripping."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from history import Ledger, ZERO, summarize
from repair import BASELINE_FAILURE, load_plan, repair, sha
from toporepair import canonical, digest
from test_history import packet, repair_packet


class HardeningTests(unittest.TestCase):
    def make_plan(self, root, source, regression, old, new):
        files = {'bug.py': source, 'regression.py': regression,
                 'security.py': b'pass\n', 'review.py': b'pass\n'}
        for name, data in files.items():
            (root / name).write_bytes(data)
        return {'files': {name: sha(data) for name, data in files.items()},
                'target': 'bug.py', 'old': old, 'new': new,
                'gates': {'regression': 'regression.py', 'security': 'security.py',
                          'independent-check': 'review.py'}}

    def test_generic_crash_does_not_reproduce_bug(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = self.make_plan(root, b'raise RuntimeError("oops")\n',
                                  b'import bug\n', 'raise RuntimeError("oops")', 'pass')
            report = repair(root, plan, digest(canonical(plan)), allow_run=True)['report']
            self.assertEqual(report['results']['baseline-regression']['exit_code'], 1)
            self.assertEqual(report['results']['baseline-regression']['expected_exit_code'], BASELINE_FAILURE)
            self.assertEqual(report['status'], 'failed')
            self.assertNotIn('patch', report)

    def test_explicit_baseline_signal_and_ledger_integration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = self.make_plan(root, b'value = 1\n',
                                  b'from bug import value\nraise SystemExit(42 if value == 1 else 0)\n',
                                  'value = 1', 'value = 2')
            result = repair(root, plan, digest(canonical(plan)), allow_run=True)
            self.assertEqual(result['report']['status'], 'candidate-review-required')
            self.assertEqual(result['report']['schema'], 2)
            ledger = Ledger(root / 'history.sqlite')
            try:
                head = ledger.record(result, ZERO)
                self.assertEqual(ledger.verify(head)['records'][0]['repair_schema'], 2)
            finally:
                ledger.close()

    def test_legacy_evidence_retained_but_not_upgraded(self):
        old = repair_packet()['report']
        self.assertNotIn('repair_schema', summarize(packet(old)))
        old['schema'] = 2
        with self.assertRaises(ValueError):
            summarize(packet(old))

    def test_patch_uses_only_lf_line_boundaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original = 'value = "a\u2028b"\n'.encode()
            plan = self.make_plan(root, original, b'pass\n', 'b"', 'c"')
            _, updated, diff = load_plan(root, plan)
            self.assertIn('@@ -1 +1 @@\n', diff)
            self.assertEqual(diff.count('\n'), 5)
            self.assertEqual(updated['bug.py'], 'value = "a\u2028c"\n'.encode())
            # Round-trip using Git where installed; no repository or network needed.
            git = shutil.which('git')
            if git:
                subprocess.run([git, 'apply', '--check', '-'], cwd=root,
                               input=diff.encode(), check=True, capture_output=True)
                subprocess.run([git, 'apply', '-'], cwd=root,
                               input=diff.encode(), check=True, capture_output=True)
                self.assertEqual((root / 'bug.py').read_bytes(), updated['bug.py'])
