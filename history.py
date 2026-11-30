"""Local advisory evidence history; no raw patches, prompts or credentials stored."""
import argparse
import json
from pathlib import Path
import re
import sqlite3

from toporepair import ACTIONS, canonical, digest, strict_json
from adapters import LIVE_PROVIDERS, model_allowed
from repair import BASELINE_FAILURE, GATES
from isolation import MODE
from collaboration import verify as verify_panel

ZERO = '0' * 64
REASONS = ('incorrect-evidence', 'security-finding', 'superseded', 'manual-review')
STEPS = ('baseline-regression', *GATES)
MAX_PACKET = 16 * 1024 * 1024


def is_hash(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def summarize(packet):
    if not isinstance(packet, dict) or set(packet) != {'report', 'sha256'}:
        raise ValueError('invalid evidence envelope')
    report, identity = packet['report'], packet['sha256']
    if (not isinstance(report, dict) or not is_hash(identity) or digest(canonical(report)) != identity
            or type(report.get('schema')) is not int or report['schema'] not in (1, 2, 3)
            or report.get('execution_authorized') is not False):
        raise ValueError('invalid evidence integrity or scope')
    if 'plan_sha256' in report:
        base = {'schema', 'plan_sha256', 'results', 'status', 'execution_authorized'}
        if report['schema'] == 3:
            base.add('execution_mode')
            if report.get('execution_mode') != MODE:
                raise ValueError('invalid required isolation mode')
        status = report['status']
        if status not in ('failed', 'candidate-review-required') or not is_hash(report['plan_sha256']):
            raise ValueError('invalid repair report')
        success = status == 'candidate-review-required'
        if set(report) != base | ({'patch', 'patch_sha256', 'candidate_sha256'} if success else set()):
            raise ValueError('unexpected repair fields')
        results = report['results']
        if not isinstance(results, dict) or set(results) != set(STEPS):
            raise ValueError('missing repair gate')
        states, failed = {}, False
        for step in STEPS:
            row = results[step]
            expected = (BASELINE_FAILURE if report['schema'] in (2, 3) else 1) if step == STEPS[0] else 0
            if not isinstance(row, dict):
                raise ValueError('invalid gate')
            state = row.get('status')
            if failed:
                if row != {'status': 'blocked'}:
                    raise ValueError('gate ran after failure')
            elif state in ('passed', 'failed'):
                if set(row) == {'status', 'exit_code', 'expected_exit_code'}:
                    if (type(row['exit_code']) is not int or type(row['expected_exit_code']) is not int
                            or row['expected_exit_code'] != expected
                            or (row['exit_code'] == expected) != (state == 'passed')):
                        raise ValueError('inconsistent exit code')
                elif not (state == 'failed' and set(row) == {'status', 'reason'} and
                          row['reason'] in ('workspace-mutated', 'runner-error-or-timeout')):
                    raise ValueError('invalid gate evidence')
                failed = state == 'failed'
            else:
                raise ValueError('invalid gate sequence')
            states[step] = state
        if success == failed:
            raise ValueError('inconsistent repair outcome')
        summary = {'kind': 'repair', 'evidence_sha256': identity, 'plan_sha256': report['plan_sha256'],
                   'status': status, 'gates': states}
        if report['schema'] in (2, 3):
            summary['repair_schema'] = report['schema']
        if report['schema'] == 3:
            summary['execution_mode'] = MODE
        if success:
            if (not isinstance(report['patch'], str) or not report['patch'] or
                    not is_hash(report['patch_sha256']) or digest(report['patch']) != report['patch_sha256'] or
                    not is_hash(report['candidate_sha256'])):
                raise ValueError('invalid patch evidence')
            summary.update(patch_sha256=report['patch_sha256'], candidate_sha256=report['candidate_sha256'])
        return summary
    if report['schema'] != 1 or set(report) != {'schema', 'provider', 'model', 'diagnostic_category', 'suggestion', 'status', 'execution_authorized'}:
        raise ValueError('unsupported report kind')
    if (not isinstance(report['provider'], str) or report['provider'] not in LIVE_PROVIDERS or report['diagnostic_category'] not in ACTIONS or
            report['suggestion'] not in ACTIONS or report['status'] != 'advisory-review-required' or
            not model_allowed(report['provider'], report['model'])):
        raise ValueError('invalid advisory report')
    return {'kind': 'advisory', 'evidence_sha256': identity, 'provider': report['provider'],
            'model_sha256': digest(report['model']), 'category': report['diagnostic_category'],
            'suggestion': report['suggestion'], 'status': report['status']}


def validate_summary(row):
    """Enforce the stored allowlist even when replaying existing events."""
    if not isinstance(row, dict) or not is_hash(row.get('evidence_sha256')):
        raise ValueError('invalid stored summary')
    common = {'kind', 'evidence_sha256', 'status'}
    kind, status = row.get('kind'), row.get('status')
    if kind == 'repair':
        success = status == 'candidate-review-required'
        fields = common | {'plan_sha256', 'gates'}
        if 'repair_schema' in row:
            if type(row['repair_schema']) is not int or row['repair_schema'] not in (2, 3):
                raise ValueError('invalid stored repair schema')
            fields.add('repair_schema')
            if row['repair_schema'] == 3:
                fields.add('execution_mode')
                if row.get('execution_mode') != MODE:
                    raise ValueError('invalid stored isolation mode')
        if success:
            fields |= {'patch_sha256', 'candidate_sha256'}
        if (status not in ('failed', 'candidate-review-required') or set(row) != fields
                or not is_hash(row['plan_sha256'])
                or (success and not all(is_hash(row[key]) for key in ('patch_sha256', 'candidate_sha256')))):
            raise ValueError('invalid stored repair')
        gates = row['gates']
        if not isinstance(gates, dict) or set(gates) != set(STEPS):
            raise ValueError('invalid stored gates')
        failed = False
        for step in STEPS:
            state = gates[step]
            if state not in (('blocked',) if failed else ('passed', 'failed')):
                raise ValueError('invalid stored gate sequence')
            failed = failed or state == 'failed'
        if success == failed:
            raise ValueError('invalid stored outcome')
    elif kind == 'advisory':
        if (set(row) != common | {'provider', 'model_sha256', 'category', 'suggestion'}
                or not isinstance(row['provider'], str) or row['provider'] not in LIVE_PROVIDERS
                or not is_hash(row['model_sha256']) or row['category'] not in ACTIONS
                or row['suggestion'] not in ACTIONS or status != 'advisory-review-required'):
            raise ValueError('invalid stored advisory')
    elif kind == 'panel':
        if (set(row) != common | {'incident_sha256', 'request_sha256'}
                or not is_hash(row['incident_sha256']) or not is_hash(row['request_sha256'])
                or status not in ('aligned-review-required', 'disagreement-review-required', 'incomplete-review-required')):
            raise ValueError('invalid stored panel')
    else:
        raise ValueError('unknown stored summary kind')
    return row


def panel_summary(request, packet):
    verify_panel(request, packet)
    report = packet['report']
    return validate_summary({'kind': 'panel', 'evidence_sha256': packet['sha256'],
                             'incident_sha256': report['incident_sha256'],
                             'request_sha256': report['request_sha256'], 'status': report['status']})


class Ledger:
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=10, isolation_level=None)
        self.db.execute('CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY, body TEXT NOT NULL, hash TEXT NOT NULL UNIQUE)')

    def close(self):
        self.db.close()

    def verify(self, expected_head=None):
        head, records, revoked = ZERO, {}, {}
        for index, (seq, body, checksum) in enumerate(self.db.execute('SELECT seq,body,hash FROM events ORDER BY seq')):
            event = strict_json(body)
            if (not isinstance(event, dict) or set(event) != {'sequence', 'previous', 'operation', 'payload'} or
                    seq != index or type(event['sequence']) is not int or event['sequence'] != seq or
                    event['previous'] != head or canonical(event) != body or digest(body) != checksum):
                raise ValueError('ledger chain mismatch')
            payload = event['payload']
            if not isinstance(payload, dict) or not is_hash(payload.get('evidence_sha256')):
                raise ValueError('invalid event payload')
            identity = payload['evidence_sha256']
            if event['operation'] == 'record' and identity not in records:
                records[identity] = validate_summary(payload)
            elif (event['operation'] == 'revoke' and set(payload) == {'evidence_sha256', 'reason'} and
                  identity in records and identity not in revoked and payload['reason'] in REASONS):
                revoked[identity] = payload['reason']
            else:
                raise ValueError('invalid event sequence')
            head = checksum
        if expected_head is not None and (not is_hash(expected_head) or expected_head != head):
            raise ValueError('external checkpoint mismatch')
        return {'head': head, 'records': [{**row, 'revoked': key in revoked,
                 'revocation_reason': revoked.get(key)} for key, row in records.items()],
                'fresh_validation_required': True, 'execution_authorized': False}

    def _append(self, operation, payload, expected_head):
        if not is_hash(expected_head):
            raise ValueError('explicit prior checkpoint required')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            current = self.verify(expected_head)
            records = {row['evidence_sha256']: row for row in current['records']}
            identity = payload['evidence_sha256']
            if operation == 'record' and identity in records:
                raise ValueError('duplicate evidence')
            if operation == 'revoke' and (identity not in records or records[identity]['revoked']):
                raise ValueError('unknown or already revoked evidence')
            seq = self.db.execute('SELECT COUNT(*) FROM events').fetchone()[0]
            body = canonical({'sequence': seq, 'previous': expected_head, 'operation': operation, 'payload': payload})
            head = digest(body)
            self.db.execute('INSERT INTO events VALUES (?,?,?)', (seq, body, head))
            self.db.execute('COMMIT')
            return head
        except BaseException:
            self.db.execute('ROLLBACK')
            raise

    def record(self, packet, expected_head):
        return self._append('record', validate_summary(summarize(packet)), expected_head)

    def record_panel(self, request, packet, expected_head):
        return self._append('record', panel_summary(request, packet), expected_head)

    def revoke(self, identity, reason, expected_head):
        if not is_hash(identity) or reason not in REASONS:
            raise ValueError('invalid revocation')
        return self._append('revoke', {'evidence_sha256': identity, 'reason': reason}, expected_head)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ledger', required=True, type=Path)
    parser.add_argument('--head', required=True, help='Independently retained checkpoint; 64 zeroes for empty ledger')
    sub = parser.add_subparsers(dest='operation', required=True)
    sub.add_parser('verify')
    record = sub.add_parser('record')
    record.add_argument('packet', type=Path)
    panel = sub.add_parser('record-panel')
    panel.add_argument('request', type=Path)
    panel.add_argument('packet', type=Path)
    revoke = sub.add_parser('revoke')
    revoke.add_argument('evidence_sha256')
    revoke.add_argument('reason', choices=REASONS)
    args = parser.parse_args()
    location = args.ledger.resolve()
    root = Path(__file__).resolve().parent
    if location == root or root in location.parents or not is_hash(args.head):
        parser.error('use a private ledger outside the source directory and a valid checkpoint')
    try:
        ledger = Ledger(location)
        try:
            if args.operation == 'record':
                with args.packet.open('rb') as stream:
                    data = stream.read(MAX_PACKET + 1)
                if len(data) > MAX_PACKET:
                    raise ValueError('packet exceeds limit')
                result = {'head': ledger.record(strict_json(data), args.head)}
            elif args.operation == 'record-panel':
                from collaboration import read_json
                result = {'head': ledger.record_panel(read_json(args.request), read_json(args.packet), args.head)}
            elif args.operation == 'revoke':
                result = {'head': ledger.revoke(args.evidence_sha256, args.reason, args.head)}
            else:
                result = ledger.verify(args.head)
            print(json.dumps(result, indent=2))
        finally:
            ledger.close()
    except (OSError, ValueError, KeyError, TypeError, RecursionError, sqlite3.Error):
        parser.exit(1, 'history operation rejected\n')


if __name__ == '__main__':
    main()
