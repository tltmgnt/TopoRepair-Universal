import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import release_check as release


class ReleaseTests(unittest.TestCase):
    def test_scope_and_expected_counts(self):
        self.assertEqual(len(release.PINS), 14)
        self.assertEqual(sum(release.SUITES.values()), 58)
        self.assertEqual({p for p in release.PINS if p.startswith('tests/')},
                         {'tests/' + name for name in release.SUITES})

    def test_stage_only_pinned_files_and_reject_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'source'
            root.mkdir()
            (root / 'a.py').write_bytes(b'x')
            (root / 'extra.py').write_bytes(b'unreviewed')
            pins = {'a.py': release.blob_id(b'x')}
            dest = Path(tmp) / 'stage'
            self.assertEqual(set(release.stage(root, dest, pins)), {'a.py'})
            self.assertEqual(list(dest.iterdir()), [dest / 'a.py'])
            (root / 'a.py').write_bytes(b'y')
            with self.assertRaisesRegex(ValueError, 'pin mismatch'):
                release.stage(root, Path(tmp) / 'other', pins)

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'actual').write_bytes(b'x')
            (root / 'link').symlink_to(root / 'actual')
            with self.assertRaisesRegex(ValueError, 'symlink'):
                release.stage(root, root / 'stage', {'link': release.blob_id(b'x')})

    def test_require_pass_rejects_missing_skipped_or_failed(self):
        result = unittest.TestResult()
        result.testsRun = 1
        release.require_pass(result, 1)
        with self.assertRaises(ValueError):
            release.require_pass(result, 2)
        for field in ('skipped', 'expectedFailures', 'unexpectedSuccesses', 'failures', 'errors'):
            with self.subTest(field=field):
                result = unittest.TestResult()
                result.testsRun = 1
                getattr(result, field).append('injected')
                with self.assertRaises(ValueError):
                    release.require_pass(result, 1)

    def test_source_rejected_before_subprocess(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(release.subprocess, 'run') as run:
            with self.assertRaises(ValueError):
                release.audit(Path(tmp))
            run.assert_not_called()

    def test_bad_worker_counts_and_failure(self):
        root = Path(__file__).resolve().parents[1]
        for code, output in ((1, '{}'), (0, '{}')):
            with self.subTest(code=code), patch.object(release.subprocess, 'run') as run:
                run.return_value.returncode = code
                run.return_value.stdout = output
                with self.assertRaises(ValueError):
                    release.audit(root)


if __name__ == '__main__':
    unittest.main()
