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

SOURCE_COMMIT = '2afca6f353eb01b8d05d3c82adc3100906969808'
PINS = dict(line.split() for line in '''
adapters.py 5501c824a10e7fef266c667acf7156bdfe153d08
collaboration.py 7deaf1eb302f164b5d9924d8b81feb4aa724af05
history.py 6cff1aa4c8b3d00d3e4acd8c6efb9a3cbf28b534
repair.py b12d47ebc683d23737c1d59835fe8f5db4b39cfb
resolver.py 206c6ef419cce2006693abbba599adb845429ffe
toporepair.py be0eb13336571fc8cca02f1e1762e3dc0447034b
tests/test_adapters.py 01f880bb24b31993c6ccb6625d4d34cbde4e0b39
tests/test_collaboration.py 0489b70bd1f15dacc32e40a87959160aa736ea6c
tests/test_hardening.py ff20cf94d418450ff3382529f0d9e0f157a99f7a
tests/test_history.py 2ccc9f9ae18e656d801c4600e40cbedac3cf2b4b
tests/test_integrity.py 724c4cec91fc2d87872a4e6fc61d0fd4d5ed4e69
tests/test_repair.py bbf7afd5dc3e23c7a5879b1506941961904d1a03
tests/test_resolver.py 0cda86551a6b4725a3ad6ce86045da7a46374606
tests/test_toporepair.py d6fac4464ff58cf99e835868d82d840ccd7079e5
'''.strip().splitlines())
SUITES = {'test_adapters.py': 8, 'test_collaboration.py': 8,
          'test_hardening.py': 4, 'test_history.py': 8, 'test_integrity.py': 8, 'test_repair.py': 8,
          'test_resolver.py': 7, 'test_toporepair.py': 7}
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


def run_suites():
    # Executed only in the staged source directory using an explicit import path.
    root = Path.cwd()
    sys.path.insert(0, str(root))
    rows = {}
    for filename, expected in SUITES.items():
        suite = unittest.TestLoader().discover(str(root / 'tests'), pattern=filename)
        result = unittest.TextTestRunner(stream=sys.stderr, verbosity=1).run(suite)
        require_pass(result, expected)
        rows[filename] = result.testsRun
    print(json.dumps(rows, sort_keys=True))


def audit(root):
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
        result = subprocess.run([sys.executable, '-I', '-B', str(runner), '--worker'],
                                cwd=dest, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, timeout=120, check=False)
        if result.returncode != 0:
            raise ValueError('release test subprocess failed')
        rows = json.loads(result.stdout)
        if (not isinstance(rows, dict) or set(rows) != set(SUITES) or
                any(type(rows[k]) is not int or rows[k] != v for k, v in SUITES.items())):
            raise ValueError('release suite count mismatch')
    report = {'schema': 1, 'source_commit': SOURCE_COMMIT, 'source_sha256': hashes,
              'python': sys.version.split()[0], 'platform': sys.platform,
              'suites': rows, 'passed': sum(rows.values()), 'skipped': 0,
              'scope': 'pinned offline source slice; trusted code, not a sandbox',
              'pending': ['cross-version-runtime', 'live-provider-compatibility',
                          'security-audit', 'external-isolation', 'independent-review'],
              'release_disposition': 'HOLD', 'execution_authorized': False}
    encoded = json.dumps(report, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return {'report': report, 'sha256': hashlib.sha256(encoded.encode()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        if args.worker:
            run_suites()
        else:
            print(json.dumps(audit(args.source), indent=2, sort_keys=True))
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        parser.exit(1, 'release validation rejected; no release authorized\n')


if __name__ == '__main__':
    main()
