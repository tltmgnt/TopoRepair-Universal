"""Read-only onboarding of reviewed repository source slices; no code execution."""
import argparse
import hashlib
import json
from pathlib import Path

PROFILES = {
    'hedgeops': {
        'repository': 'tltmgnt/Grok-HedgeOps-DTI',
        'commit': 'fe0b73efd7573fad9428341ebe4cac963cd5047c',
        'pins': {
            'requirements.in': 'c08f645f5120c049ea1bcfabeb764c8a6e0edc86',
            'requirements-dev.in': '13f393eaeeed029ea5468da4a702979b9bda943f',
            'scripts/lock_dependencies.py': '63c1213b8ed08bfaae432ea1077da3a5df6e532e',
            'requirements-policy.md': '038bd6686ff1b7a8617be4c515be90c56e4a1944',
        },
        'gates': ['review-target-sdk', 'uv-0.13.5-universal-hash-locks',
                  'python-3.10-3.12-3.13', 'wheel-only-install',
                  'dependency-policy', 'regression-and-security', 'maintainer-review'],
    },
    'mathos': {
        'repository': 'tltmgnt/MathOS',
        'commit': '6fd704460f6db1f028ce65cf4e56aea6961910b3',
        'pins': {'README.md': 'b939ea2406d66e1d7865f4dc8cc1862500fad386',
                 'requirements.txt': 'f7333a2fc40118d029e062259726e8362aed5786'},
        'gates': ['review-target-sdk-within-native-constraints',
                  'native-regression-and-security', 'scoped-proof-evidence-replay',
                  'independent-mathematical-review', 'maintainer-review'],
    },
}
LIMIT = 1024 * 1024


def blob_id(data):
    return hashlib.sha1(b'blob %d\0' % len(data) + data, usedforsecurity=False).hexdigest()


def inspect_slice(root, profile):
    """Compare selected bytes against an explicit reference, not checkout provenance."""
    if not isinstance(profile, str) or profile not in PROFILES:
        raise ValueError('unknown repository profile')
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError('source must be a directory')
    spec = PROFILES[profile]
    observed = {}
    for name, expected in sorted(spec['pins'].items()):
        path = root
        for part in name.split('/'):
            path = path / part
            if path.is_symlink():
                raise ValueError('symlink source rejected')
        if not path.is_file():
            raise ValueError('missing reviewed source: ' + name)
        with path.open('rb') as stream:
            data = stream.read(LIMIT + 1)
        if len(data) > LIMIT or blob_id(data) != expected:
            raise ValueError('source pin mismatch: ' + name)
        observed[name] = hashlib.sha256(data).hexdigest()
    report = {'schema': 1, 'kind': 'repository-onboarding', 'profile': profile,
              'repository': spec['repository'], 'reference_commit': spec['commit'],
              'selected_source_sha256': observed, 'scope': 'selected source bytes only',
              'pending_gates': list(spec['gates']), 'release_disposition': 'HOLD',
              'execution_authorized': False}
    encoded = json.dumps(report, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return {'report': report, 'sha256': hashlib.sha256(encoded.encode('utf-8')).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile', choices=sorted(PROFILES))
    parser.add_argument('source', type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(inspect_slice(args.source, args.profile), indent=2, sort_keys=True))
    except (OSError, ValueError, TypeError):
        parser.exit(1, 'onboarding rejected; no changes authorized\n')


if __name__ == '__main__':
    main()
