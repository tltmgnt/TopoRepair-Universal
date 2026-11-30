"""Adversarial schema, graph and integrated evidence regression tests."""
import itertools
from pathlib import Path
import tempfile
import unittest

from collaboration import review
from history import Ledger, ZERO
from toporepair import candidate, canonical, digest, strict_json, topology
from test_collaboration import fixture


class IntegrityTests(unittest.TestCase):
    def test_nonfinite_exponents_and_invalid_unicode(self):
        for raw in ('1e999', '-1e999', '"\\ud800"', '{"\\udfff":1}', b'\xff'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                strict_json(raw)

    def test_python_only_canonical_types(self):
        for value in ({1: 'x'}, ('x',), {'x': {1}}, float('inf')):
            with self.subTest(value=value), self.assertRaises(ValueError):
                canonical(value)
        self.assertNotEqual(canonical(False), canonical(0))
        self.assertNotEqual(canonical(1), canonical(1.0))

    def test_depth_limit(self):
        with self.assertRaisesRegex(ValueError, 'nesting'):
            strict_json('[' * 66 + '0' + ']' * 66)

    def test_overlapping_replacements_rejected(self):
        with self.assertRaisesRegex(ValueError, 'ambiguous'):
            candidate('aaa', digest('aaa'), 'aa', 'x')

    def test_exhaustive_four_node_dags(self):
        nodes = list('abcd')
        edges = list(itertools.combinations(nodes, 2))
        for mask in range(1 << len(edges)):
            graph = {n: [] for n in nodes}
            for i, (a, b) in enumerate(edges):
                if mask & (1 << i):
                    graph[b].append(a)
            for seed in range(1 << len(nodes)):
                changed = [n for i, n in enumerate(nodes) if seed & (1 << i)]
                reached = set(changed)
                while True:
                    next_reached = reached | {n for n in nodes if any(p in reached for p in graph[n])}
                    if next_reached == reached:
                        break
                    reached = next_reached
                ordered = topology(graph, changed)
                self.assertEqual(set(ordered), reached)
                self.assertEqual(len(ordered), len(reached))
                for n in ordered:
                    for parent in graph[n]:
                        if parent in reached:
                            self.assertLess(ordered.index(parent), ordered.index(n))

    def test_panel_ledger_roundtrip_and_revocation(self):
        request = fixture()
        packet = review(request)
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Ledger(Path(tmp) / 'history.sqlite')
            try:
                head = ledger.record_panel(request, packet, ZERO)
                record = ledger.verify(head)['records'][0]
                self.assertEqual(record['kind'], 'panel')
                self.assertNotIn('votes', record)
                self.assertNotIn('SECRET_FIXTURE', str(record))
                head = ledger.revoke(packet['sha256'], 'manual-review', head)
                self.assertTrue(ledger.verify(head)['records'][0]['revoked'])
            finally:
                ledger.close()

    def test_panel_rehashed_forgery_rejected_before_append(self):
        request = fixture()
        packet = review(request)
        packet['report']['fresh_validation_required'] = 1
        packet['sha256'] = digest(canonical(packet['report']))
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Ledger(Path(tmp) / 'history.sqlite')
            try:
                with self.assertRaises(ValueError):
                    ledger.record_panel(request, packet, ZERO)
                self.assertEqual(ledger.verify(ZERO)['records'], [])
            finally:
                ledger.close()

    def test_rehashed_stored_summary_with_unexpected_field_rejected(self):
        request = fixture()
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Ledger(Path(tmp) / 'history.sqlite')
            try:
                head = ledger.record_panel(request, review(request), ZERO)
                body = ledger.db.execute('SELECT body FROM events WHERE hash=?', (head,)).fetchone()[0]
                event = strict_json(body)
                event['payload']['raw_log'] = 'not allowed'
                forged = canonical(event)
                ledger.db.execute('UPDATE events SET body=?,hash=? WHERE seq=0', (forged, digest(forged)))
                with self.assertRaisesRegex(ValueError, 'stored panel'):
                    ledger.verify(digest(forged))
            finally:
                ledger.close()
