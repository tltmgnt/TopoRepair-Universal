import copy
from pathlib import Path
import tempfile
import unittest

from history import Ledger, ZERO, STEPS, summarize
from toporepair import canonical, digest


def packet(report):
    return {'report': report, 'sha256': digest(canonical(report))}


def repair_packet(success=True):
    rows = {step: {'status': 'passed', 'exit_code': int(i == 0),
                   'expected_exit_code': int(i == 0)} for i, step in enumerate(STEPS)}
    report = {'schema': 1, 'plan_sha256': 'a' * 64, 'results': rows,
              'status': 'candidate-review-required' if success else 'failed',
              'execution_authorized': False}
    if success:
        report.update(patch='SECRET_PATCH', patch_sha256=digest('SECRET_PATCH'), candidate_sha256='b' * 64)
    else:
        rows['security'] = {'status': 'failed', 'reason': 'workspace-mutated'}
        rows['independent-check'] = {'status': 'blocked'}
    return packet(report)


class HistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'history.sqlite'
        self.ledger = Ledger(self.path)
        self.addCleanup(self.ledger.close)

    def test_persistence_and_no_patch_retention(self):
        entry = repair_packet()
        head = self.ledger.record(entry, ZERO)
        second = Ledger(self.path)
        try:
            result = second.verify(head)
            self.assertEqual(result['records'][0]['patch_sha256'], digest('SECRET_PATCH'))
            self.assertNotIn('SECRET_PATCH', str(result))
            self.assertNotIn(b'SECRET_PATCH', self.path.read_bytes())
            self.assertTrue(result['fresh_validation_required'])
            self.assertFalse(result['execution_authorized'])
        finally:
            second.close()

    def test_failed_repair_preserved_without_patch(self):
        head = self.ledger.record(repair_packet(False), ZERO)
        row = self.ledger.verify(head)['records'][0]
        self.assertEqual(row['status'], 'failed')
        self.assertEqual(row['gates']['independent-check'], 'blocked')
        self.assertNotIn('patch_sha256', row)

    def test_revocation_and_duplicate(self):
        entry = repair_packet()
        head = self.ledger.record(entry, ZERO)
        with self.assertRaises(ValueError):
            self.ledger.record(entry, head)
        head = self.ledger.revoke(entry['sha256'], 'security-finding', head)
        row = self.ledger.verify(head)['records'][0]
        self.assertTrue(row['revoked'])
        self.assertEqual(row['revocation_reason'], 'security-finding')
        with self.assertRaises(ValueError):
            self.ledger.revoke(entry['sha256'], 'manual-review', head)
        self.assertEqual(self.ledger.verify(head)['head'], head)

    def test_stale_checkpoint_and_unknown_revocation(self):
        head = self.ledger.record(repair_packet(), ZERO)
        with self.assertRaises(ValueError):
            self.ledger.record(repair_packet(False), ZERO)
        with self.assertRaises(ValueError):
            self.ledger.revoke('f' * 64, 'manual-review', head)
        self.assertEqual(len(self.ledger.verify(head)['records']), 1)

    def test_tamper_and_truncation(self):
        head = self.ledger.record(repair_packet(), ZERO)
        self.ledger.db.execute("UPDATE events SET body = '{}' WHERE seq = 0")
        with self.assertRaises(ValueError):
            self.ledger.verify(head)
        self.ledger.db.execute('DELETE FROM events')
        with self.assertRaises(ValueError):
            self.ledger.verify(head)

    def test_report_and_patch_integrity(self):
        entry = repair_packet()
        entry['report']['patch'] = 'changed'
        with self.assertRaises(ValueError):
            summarize(entry)
        with self.assertRaises(ValueError):
            summarize(packet(entry['report']))

    def test_inconsistent_gates_and_authorization_rejected(self):
        for edit in (lambda r: r.update(execution_authorized=True),
                     lambda r: r.update(schema=True),
                     lambda r: r['results'].pop('security'),
                     lambda r: r['results']['security'].update(exit_code=1),
                     lambda r: r['results']['baseline-regression'].update(exit_code=True)):
            report = copy.deepcopy(repair_packet()['report'])
            edit(report)
            with self.assertRaises(ValueError):
                summarize(packet(report))
        report = repair_packet(False)['report']
        report['results']['independent-check'] = {'status': 'passed', 'exit_code': 0, 'expected_exit_code': 0}
        with self.assertRaises(ValueError):
            summarize(packet(report))

    def test_provider_advice_is_minimized(self):
        for provider in ('openai', 'xai', 'anthropic', 'google'):
            report = {'schema': 1, 'provider': provider, 'model': 'SECRET_MODEL',
                      'diagnostic_category': 'resolve-dependencies', 'suggestion': 'review-manually',
                      'status': 'advisory-review-required', 'execution_authorized': False}
            row = summarize(packet(report))
            self.assertEqual(row['provider'], provider)
            self.assertEqual(row['model_sha256'], digest('SECRET_MODEL'))
            self.assertNotIn('SECRET_MODEL', str(row))
            report['prompt'] = 'unexpected'
            with self.assertRaises(ValueError):
                summarize(packet(report))


if __name__ == '__main__':
    unittest.main()
