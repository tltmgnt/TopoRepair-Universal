"""Reproduce the pinned offline release candidate; never authorize deployment."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SOURCE_COMMIT = '3282b2cc38e0a06ef15aa69578e3ea123286f59d'
PINS = dict(line.split() for line in '''
LICENSE 261eeb9e9f8b2b4b0d119366dda99c6fd7d35c64
acceptance.py d3ef7d8dedcdc04c9e22917213b7097becd21796
adapters.py 7b292878155bb588469005295250d4b6d7f0ca75
collaboration.py 7deaf1eb302f164b5d9924d8b81feb4aa724af05
history.py a4958b92ddb22e29758296598a547cc550bc0d91
isolation.py 2c5309e3e9fa0bcdc24bafad87144b434a3ea137
native_containment.py e4e92fc042c93c0151a403319296d95ed6ab0d82
onboard.py cdc3aa6f8da3c93fca99a8431146746c944131b8
repair.py ef303f8df32fa09c05b21ac4c03dc5ef70c8a31e
release_receipt.py f077ec74ac7dc1770dfb45545d036e663097c270
resolver.py 206c6ef419cce2006693abbba599adb845429ffe
supply_chain.py 6b1642e0f609b4b6bb82aef7dfd9aab9160d7268
toporepair.py be0eb13336571fc8cca02f1e1762e3dc0447034b
tests/test_acceptance.py df0c2d53ccf17e3b924b4dde999517bc414ade99
tests/test_adapters.py b411bc0d988330f64fe5b9ef675b630d126ae85d
tests/test_collaboration.py 0489b70bd1f15dacc32e40a87959160aa736ea6c
tests/test_hardening.py ff20cf94d418450ff3382529f0d9e0f157a99f7a
tests/test_history.py 2ccc9f9ae18e656d801c4600e40cbedac3cf2b4b
tests/test_integrity.py 724c4cec91fc2d87872a4e6fc61d0fd4d5ed4e69
tests/test_isolation.py 24b22968f351705a02d29e0bf03add06c9906f58
tests/test_native_containment.py 3a2e39a4447dc6764485b30eac9c812ff55ef3b1
tests/test_onboard.py 245eaa6250ae25ac83b8fa05c413859e87f8a07a
tests/test_repair.py bbf7afd5dc3e23c7a5879b1506941961904d1a03
tests/test_release_receipt.py 2ac840f53159931a9d3530fac0afe6e11a6d911c
tests/test_resolver.py 0cda86551a6b4725a3ad6ce86045da7a46374606
tests/test_supply_chain.py 1116069c92e3d5d28fdb2eb1d2ee462ad80dc73e
tests/test_toporepair.py d6fac4464ff58cf99e835868d82d840ccd7079e5
'''.strip().splitlines())
SUITES = {'test_acceptance.py': 12, 'test_adapters.py': 16, 'test_collaboration.py': 8,
          'test_hardening.py': 4, 'test_history.py': 8, 'test_integrity.py': 8, 'test_isolation.py': 12, 'test_native_containment.py': 10, 'test_onboard.py': 7, 'test_repair.py': 8,
          'test_release_receipt.py': 7, 'test_resolver.py': 7, 'test_supply_chain.py': 10, 'test_toporepair.py': 7}
LIMIT = 1024 * 1024


def blob_id(data):
    return hashlib.sha1(b'blob %d\0' % len(data) + data, usedforsecurity=False).hexdigest()


def stage(root, dest, pins=PINS):
    root = root.resolve(strict=True)
    observed = {}
    for name, expected in sorted(pins.items()):
        rel = Path(name)
        if rel.is_absolute() or '..' in rel.parts:
            raise ValueError('invalid pinned path')
        path = root
        for part in rel.parts:
            path = path / part
            if path.is_symlink():
                raise ValueError('symlink source rejected')
        if not path.is_file():
            raise ValueError('missing pinned source')
        with path.open('rb') as stream:
            data = stream.read(LIMIT + 1)
        if len(data) > LIMIT or blob_id(data) != expected:
            raise ValueError('source pin mismatch: ' + name)
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        observed[name] = hashlib.sha256(data).hexdigest()
    return observed


def require_pass(result, expected):
    if (result.testsRun != expected or not result.wasSuccessful() or result.skipped
            or result.expectedFailures or result.unexpectedSuccesses):
        raise ValueError('required suite incomplete or failed')


def run_suites(targets=None):
    # Executed only in the staged source directory using an explicit import path.
    root = Path.cwd()
    sys.path.insert(0, str(root))
    rows = {}
    for filename, expected in SUITES.items():
        suite = unittest.TestLoader().discover(str(root / 'tests'), pattern=filename)
        result = unittest.TextTestRunner(stream=sys.stderr, verbosity=1).run(suite)
        require_pass(result, expected)
        rows[filename] = result.testsRun
    onboarding = {}
    if targets:
        from onboard import inspect_slice
        onboarding = {profile: inspect_slice(path, profile) for profile, path in sorted(targets.items())}
    print(json.dumps({'suites': rows, 'onboarding': onboarding}, sort_keys=True))


def target_paths(hedgeops=None, mathos=None):
    if (hedgeops is None) != (mathos is None):
        raise ValueError('supply both target source directories or neither')
    if hedgeops is None:
        return {}
    targets = {'hedgeops': Path(hedgeops).resolve(strict=True),
               'mathos': Path(mathos).resolve(strict=True)}
    if not all(path.is_dir() for path in targets.values()) or targets['hedgeops'] == targets['mathos']:
        raise ValueError('distinct target source directories required')
    return targets


def verify_worker(output, targets):
    if not isinstance(output, dict) or set(output) != {'suites', 'onboarding'}:
        raise ValueError('invalid worker envelope')
    rows, onboarding = output['suites'], output['onboarding']
    if (not isinstance(rows, dict) or set(rows) != set(SUITES) or
            any(type(rows[k]) is not int or rows[k] != v for k, v in SUITES.items())):
        raise ValueError('release suite count mismatch')
    if not isinstance(onboarding, dict) or set(onboarding) != set(targets):
        raise ValueError('onboarding result mismatch')
    for profile, packet in onboarding.items():
        if not isinstance(packet, dict) or set(packet) != {'report', 'sha256'}:
            raise ValueError('invalid onboarding envelope')
        report = packet['report']
        if not isinstance(report, dict) or report.get('profile') != profile or report.get('kind') != 'repository-onboarding' or report.get('release_disposition') != 'HOLD' or report.get('execution_authorized') is not False:
            raise ValueError('invalid onboarding report')
        encoded = json.dumps(report, sort_keys=True, separators=(',', ':'), allow_nan=False)
        if hashlib.sha256(encoded.encode()).hexdigest() != packet['sha256']:
            raise ValueError('onboarding digest mismatch')
    return rows, onboarding


def audit(root, *, hedgeops=None, mathos=None):
    targets = target_paths(hedgeops, mathos)
    with tempfile.TemporaryDirectory(prefix='tru-release-') as tmp:
        base = Path(tmp)
        dest = base / 'source'
        dest.mkdir()
        home = base / 'home'
        home.mkdir()
        hashes = stage(root, dest)
        # The release runner is trusted separately, not one of the pinned inputs.
        env = {'PATH': os.defpath, 'HOME': str(home), 'TMPDIR': str(home),
               'PYTHONNOUSERSITE': '1', 'PYTHONDONTWRITEBYTECODE': '1'}
        runner = Path(__file__).resolve()
        command = [sys.executable, '-I', '-B', str(runner), '--worker']
        for profile, path in sorted(targets.items()):
            command.extend(['--' + profile, str(path)])
        result = subprocess.run(command,
                                cwd=dest, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, timeout=120, check=False)
        if result.returncode != 0:
            raise ValueError('release test subprocess failed')
        rows, onboarding = verify_worker(json.loads(result.stdout), targets)
    report = {'schema': 2, 'source_commit': SOURCE_COMMIT, 'source_sha256': hashes,
              'python': sys.version.split()[0], 'platform': sys.platform,
              'suites': rows, 'passed': sum(rows.values()), 'skipped': 0,
              'onboarding': onboarding, 'target_scope': 'selected bytes only' if targets else 'not run',
              'scope': 'pinned offline source slice; trusted code, not a sandbox',
              'pending': ['cross-version-runtime', 'live-provider-compatibility',
                          'security-audit', 'external-isolation', 'independent-review',
                          'native-target-tests', 'licensing-review', 'full-checkout-ci'],
              'release_disposition': 'HOLD', 'execution_authorized': False}
    encoded = json.dumps(report, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return {'report': report, 'sha256': hashlib.sha256(encoded.encode()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--hedgeops', type=Path, help='Reviewed local HedgeOps source directory')
    parser.add_argument('--mathos', type=Path, help='Reviewed local MathOS source directory')
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        if args.worker:
            run_suites(target_paths(args.hedgeops, args.mathos))
        else:
            print(json.dumps(audit(args.source, hedgeops=args.hedgeops, mathos=args.mathos), indent=2, sort_keys=True))
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        parser.exit(1, 'release validation rejected; no release authorized\n')


if __name__ == '__main__':
    main()
