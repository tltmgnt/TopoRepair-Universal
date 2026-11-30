import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from onboard import PROFILES, blob_id, inspect_slice


class OnboardTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = b'openai>=1.68.0,<3\n'
        (self.root / 'requirements.txt').write_bytes(self.data)
        profiles = copy.deepcopy(PROFILES)
        profiles['mathos']['pins'] = {'requirements.txt': blob_id(self.data)}
        p = patch('onboard.PROFILES', profiles)
        p.start()
        self.addCleanup(p.stop)

    def test_deterministic_advisory_report(self):
        packet = inspect_slice(self.root, 'mathos')
        self.assertEqual(packet, inspect_slice(self.root, 'mathos'))
        report = packet['report']
        self.assertEqual(report['release_disposition'], 'HOLD')
        self.assertFalse(report['execution_authorized'])
        self.assertEqual(report['selected_source_sha256']['requirements.txt'], hashlib.sha256(self.data).hexdigest())
        self.assertEqual(packet['sha256'], hashlib.sha256(json.dumps(report, sort_keys=True, separators=(',', ':')).encode()).hexdigest())
        self.assertEqual((self.root / 'requirements.txt').read_bytes(), self.data)

    def test_changed_source_rejected(self):
        (self.root / 'requirements.txt').write_bytes(b'openai>=3\n')
        with self.assertRaisesRegex(ValueError, 'pin mismatch'):
            inspect_slice(self.root, 'mathos')

    def test_missing_source_rejected(self):
        (self.root / 'requirements.txt').unlink()
        with self.assertRaisesRegex(ValueError, 'missing'):
            inspect_slice(self.root, 'mathos')

    def test_symlink_rejected(self):
        (self.root / 'requirements.txt').rename(self.root / 'other')
        (self.root / 'requirements.txt').symlink_to(self.root / 'other')
        with self.assertRaisesRegex(ValueError, 'symlink'):
            inspect_slice(self.root, 'mathos')

    def test_unknown_profile_rejected(self):
        with self.assertRaises(ValueError):
            inspect_slice(self.root, 'unknown')

    def test_profiles_keep_native_policies(self):
        self.assertIn('uv-0.13.5-universal-hash-locks', PROFILES['hedgeops']['gates'])
        self.assertIn('scoped-proof-evidence-replay', PROFILES['mathos']['gates'])
        self.assertNotIn('uv-0.13.5-universal-hash-locks', PROFILES['mathos']['gates'])
        self.assertEqual(len(PROFILES['hedgeops']['pins']), 4)
        self.assertEqual(len(PROFILES['mathos']['pins']), 1)

    def test_ignores_unreviewed_code_without_executing(self):
        (self.root / 'setup.py').write_text('raise RuntimeError("must not run")\n')
        report = inspect_slice(self.root, 'mathos')['report']
        self.assertNotIn('setup.py', report['selected_source_sha256'])
        self.assertEqual(report['scope'], 'selected source bytes only')
