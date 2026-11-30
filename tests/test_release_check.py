import hashlib
import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import release_check as release


class ReleaseTests(unittest.TestCase):
    def test_scope_and_expected_counts(self):
        self.assertEqual(len(release.PINS), 24)
        self.assertEqual(sum(release.SUITES.values()), 106)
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
            with self.subTest(code=code), patch.object(release, 'stage', return_value={}), patch.object(release.subprocess, 'run') as run:
                run.return_value.returncode = code
                run.return_value.stdout = output
                with self.assertRaises(ValueError):
                    release.audit(root)
                run.assert_called_once()

    def test_target_pair_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a, b = root / 'a', root / 'b'
            a.mkdir()
            b.mkdir()
            self.assertEqual(release.target_paths(), {})
            self.assertEqual(release.target_paths(a, b), {'hedgeops': a.resolve(), 'mathos': b.resolve()})
            for pair in ((a, None), (None, b), (a, a)):
                with self.assertRaises(ValueError):
                    release.target_paths(*pair)

    def test_worker_requires_complete_bound_advisory_packets(self):
        def packet(profile):
            report = {'profile': profile, 'kind': 'repository-onboarding',
                      'release_disposition': 'HOLD', 'execution_authorized': False}
            return {'report': report, 'sha256': hashlib.sha256(json.dumps(
                report, sort_keys=True, separators=(',', ':')).encode()).hexdigest()}
        targets = {'hedgeops': Path('/a'), 'mathos': Path('/b')}
        result = {'suites': dict(release.SUITES), 'onboarding': {p: packet(p) for p in targets}}
        self.assertEqual(release.verify_worker(result, targets)[1], result['onboarding'])
        with self.assertRaises(ValueError):
            release.verify_worker(result, {})
        result['onboarding']['mathos']['sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'digest'):
            release.verify_worker(result, targets)
        result['onboarding']['mathos'] = packet('hedgeops')
        with self.assertRaisesRegex(ValueError, 'report'):
            release.verify_worker(result, targets)

    def test_audit_without_targets_explicitly_pending(self):
        output = {'suites': dict(release.SUITES), 'onboarding': {}}
        with tempfile.TemporaryDirectory() as tmp, patch.object(release, 'stage', return_value={}), patch.object(release.subprocess, 'run') as run:
            run.return_value.returncode = 0
            run.return_value.stdout = json.dumps(output)
            report = release.audit(Path(tmp))['report']
            self.assertEqual(report['passed'], 106)
            self.assertEqual(report['target_scope'], 'not run')
            self.assertEqual(report['release_disposition'], 'HOLD')
            self.assertFalse(report['execution_authorized'])


if __name__ == '__main__':
    unittest.main()
