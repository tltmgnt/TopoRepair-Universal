"""Run exact historical native test profiles under required isolation.

Review utility, not a general-purpose service or independent certification.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import isolation

PILOT = {
    "hedgeops/tools/_reviewed/commercialization/readiness.py": "cac2ec2f3c7c612cd671be157adc8cccdfa6d5dab728b8f4f43f6df068c96f5d",
    "hedgeops/tools/_reviewed/commercialization/demo.py": "b822ac21138ffa05de8d440bb677600dfe88f36a55af509d8cdd967614a7477b",
    "hedgeops/tools/commercial_pilot.py": "e2f5aa7575e7239f6f3a5e3a9c3c41d50fb92dd4d41bb67411025be3735501d7",
    "hedgeops/tests/test_commercial_pilot.py": "ee5c32e617af87c88c62ce40449bcab7205f1c8383efe27e9544358bba8868c0",
    "hedgeops/market_regime_policy.py": "3e049edca36a70b2a9d9d073559cda14849d4a00bbecc781a6d0d79b4d563453",
    "mathos/commercialization/demo.py": "b822ac21138ffa05de8d440bb677600dfe88f36a55af509d8cdd967614a7477b",
    "mathos/commercialization/readiness.py": "cac2ec2f3c7c612cd671be157adc8cccdfa6d5dab728b8f4f43f6df068c96f5d",
}
WORKBENCH = {
    "hedgeops/tools/_reviewed/mathos/tga_theorem.py": "a51ac7448521b6041bbea131bf547ac88f8d529aa08280198c702b67834290f5",
    "hedgeops/tools/_reviewed/mathos/proof_analysis/tga_level6.py": "5aff7e6c5528c1cd47e469cd2dcbb721db71a7b99cd633866718db10afde52bb",
    "hedgeops/tools/_reviewed/mathos/proof_analysis/tga_engine.py": "5ae09b1e9c100619dd6777c9355c88c74008c26556f1aa4ea38f24569faa48fc",
    "hedgeops/tools/_reviewed/mathos/proof_analysis/gap_analysis.py": "3fec17c2113938cbdb04fe8f4064680fe39eddd58b2b4d0d18bb266e6589564d",
    "hedgeops/tools/_reviewed/mathos/proof_analysis/certification_audit.py": "b30ef708b1ee6a42e4232e97a60639480af586b35ecf7d1966e59cd7f969441f",
    "hedgeops/tools/_reviewed/mathos/proof_analysis/__init__.py": "0e8d970d871f4081bf147b354afa665b01f2bfb75b0a64e311df4c94fc864403",
    "hedgeops/tools/_reviewed/mathos/__init__.py": "e92f29f1379b38e638e43bde7d3969896157184d77d571a8546ae3ca125521c9",
    "hedgeops/tools/tga_workbench.py": "e80c67872231239dbf77aba89802a49387beacbeaeffad66f1ca6a39bc3ef92e",
    "hedgeops/tests/test_tga_source_trust.py": "ef2c2de8599c444875406ecbbef6440738b29b38d6442a840c8419d947eb90ac",
    "mathos/mathos/__init__.py": "e92f29f1379b38e638e43bde7d3969896157184d77d571a8546ae3ca125521c9",
    "mathos/mathos/proof_analysis/__init__.py": "0e8d970d871f4081bf147b354afa665b01f2bfb75b0a64e311df4c94fc864403",
    "mathos/mathos/proof_analysis/gap_analysis.py": "3fec17c2113938cbdb04fe8f4064680fe39eddd58b2b4d0d18bb266e6589564d",
    "mathos/mathos/proof_analysis/certification_audit.py": "b30ef708b1ee6a42e4232e97a60639480af586b35ecf7d1966e59cd7f969441f",
    "mathos/mathos/proof_analysis/tga_engine.py": "5ae09b1e9c100619dd6777c9355c88c74008c26556f1aa4ea38f24569faa48fc",
    "mathos/mathos/proof_analysis/tga_level6.py": "5aff7e6c5528c1cd47e469cd2dcbb721db71a7b99cd633866718db10afde52bb",
    "mathos/mathos/tga_theorem.py": "a51ac7448521b6041bbea131bf547ac88f8d529aa08280198c702b67834290f5",
}
HTTP = {name: sha for name, sha in WORKBENCH.items()
        if name != "hedgeops/tests/test_tga_source_trust.py"}
HTTP.update({
    "hedgeops/tests/test_tga_http.py": "0d00202376bdf7c6c78b14b2e1abcf08341cfe63c5ed63de99831c50924a28b8",
    "hedgeops/tools/tga_workbench.html": "a86d34e8b990264d4129c592c190a42f23ee45c3445572f8977fa3363b2bc575",
})
PROFILES = {
    "commercial-pilot": (PILOT, "test_commercial_pilot.py", 5),
    "workbench-source-trust": (WORKBENCH, "test_tga_source_trust.py", 6),
    "workbench-loopback-http": (HTTP, "test_tga_http.py", 8),
}
LIMIT = 256 * 1024


def read_sources(hedgeops, mathos, pins):
    roots = {"hedgeops": Path(hedgeops).resolve(strict=True),
             "mathos": Path(mathos).resolve(strict=True)}
    if roots["hedgeops"] == roots["mathos"]:
        raise ValueError("distinct source checkouts required")
    observed = {}
    for name, expected in sorted(pins.items()):
        owner, relative = name.split("/", 1)
        path = roots[owner]
        for part in relative.split("/"):
            path = path / part
            if path.is_symlink():
                raise ValueError("symlink source rejected")
        if not path.is_file():
            raise ValueError("missing source")
        with path.open("rb") as stream:
            data = stream.read(LIMIT + 1)
        if len(data) > LIMIT or hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("source fingerprint mismatch: " + name)
        observed[name] = data
    return observed


def gate_source(filename, count):
    return (
        "import os, sys, unittest\n"
        "from pathlib import Path\n"
        "root = Path('/source')\n"
        "os.environ['MATHOS_CHECKOUT'] = str(root / 'mathos')\n"
        "os.environ['PYTHONDONTWRITEBYTECODE'] = '1'\n"
        "sys.path.insert(0, str(root / 'hedgeops'))\n"
        "suite = unittest.TestLoader().discover(str(root / 'hedgeops/tests'), pattern="
        + repr(filename) + ")\n"
        "result = unittest.TextTestRunner(verbosity=2).run(suite)\n"
        "if (result.testsRun != " + str(count) + " or not result.wasSuccessful() or result.skipped\n"
        "        or result.expectedFailures or result.unexpectedSuccesses):\n"
        "    raise SystemExit(1)\n"
    )


def assess(hedgeops, mathos, *, allow_run=False):
    if allow_run is not True:
        raise ValueError("explicit isolated review consent required")
    # Verify the entire selected roster before any target code is run.
    verified = {name: read_sources(hedgeops, mathos, pins)
                for name, (pins, _, _) in PROFILES.items()}
    if not isolation.probe():
        raise ValueError("required isolation probe failed")
    results = {}
    for name, (pins, filename, count) in PROFILES.items():
        with tempfile.TemporaryDirectory(prefix="tru-native-containment-") as tmp:
            root = Path(tmp)
            for relative, data in verified[name].items():
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            (root / "check.py").write_text(gate_source(filename, count), encoding="utf-8")
            if isolation.execute(root, "check.py", 20) != 0:
                raise ValueError("isolated native profile failed: " + name)
            results[name] = {"required_tests": count, "status": "passed",
                             "source_sha256": dict(pins)}
    return {"schema": 1, "backend": isolation.MODE, "profiles": results,
            "scope": "fixed native tests in separate isolated sessions; not operational service containment",
            "release_disposition": "HOLD", "execution_authorized": False}



# Only these fixed synthetic operations are supported. No script, model, CLI
# arguments, or environment supplied by a caller crosses the execution boundary.
DIRECT = {
    "pilot-replay": (
        {name: sha for name, sha in PILOT.items() if "/tests/" not in name},
        """import contextlib, io, json, runpy, sys
from pathlib import Path
root = Path('/source')
script = root / 'hedgeops/tools/commercial_pilot.py'
sys.argv = [str(script), '--mathos', str(root / 'mathos')]
out = io.StringIO()
with contextlib.redirect_stdout(out):
    runpy.run_path(str(script), run_name='__main__')
report = json.loads(out.getvalue())['report']
assert report['kind'] == 'SYNTHETIC_ONLY'
for key in ('customer_acceptance', 'mathematical_certification',
            'execution_authorized', 'spending_authorized'):
    assert report[key] is False
packet = Path('/tmp/pilot.json')
packet.write_text(out.getvalue(), encoding='utf-8')
sys.argv += ['--replay', str(packet)]
out = io.StringIO()
with contextlib.redirect_stdout(out):
    runpy.run_path(str(script), run_name='__main__')
assert out.getvalue().strip() == 'REPLAY_PASS (synthetic scope only)'
"""),
    "workbench-presets": (
        {name: sha for name, sha in WORKBENCH.items() if "/tests/" not in name},
        """import runpy
from pathlib import Path
root = Path('/source')
native = runpy.run_path(str(root / 'hedgeops/tools/tga_workbench.py'))
engine = native['load_verified_sources'](root / 'mathos')
models = native['presets'](engine)
assert len(models) == 7
for model in models.values():
    report = native['analyze'](model, engine)
    assert native['verify'](model, report, engine)['replay']['reproduced'] is True
"""),
}


def direct_review(hedgeops, mathos, operation, *, allow_run=False):
    """Supported fixed review path; legacy callers are not sandboxed by this API."""
    if allow_run is not True:
        raise ValueError("explicit isolated review consent required")
    if not isinstance(operation, str) or operation not in DIRECT:
        raise ValueError("unsupported isolated operation")
    pins, script = DIRECT[operation]
    verified = read_sources(hedgeops, mathos, pins)
    if not isolation.probe():
        raise ValueError("required isolation probe failed")
    with tempfile.TemporaryDirectory(prefix="tru-native-direct-") as tmp:
        root = Path(tmp)
        for relative, data in verified.items():
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        (root / "check.py").write_text(script, encoding="utf-8")
        if isolation.execute(root, "check.py", 20) != 0:
            raise ValueError("isolated direct review failed")
    return {"schema": 1, "operation": operation, "backend": isolation.MODE,
            "status": "passed", "source_sha256": dict(pins),
            "scope": "fixed synthetic direct review only; legacy host entrypoints unchanged",
            "release_disposition": "HOLD", "execution_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hedgeops", required=True, type=Path)
    parser.add_argument("--mathos", required=True, type=Path)
    parser.add_argument("--allow-run", action="store_true")
    parser.add_argument("--operation", choices=tuple(DIRECT))
    args = parser.parse_args()
    try:
        result = (direct_review(args.hedgeops, args.mathos, args.operation, allow_run=args.allow_run)
                  if args.operation else assess(args.hedgeops, args.mathos, allow_run=args.allow_run))
        print(json.dumps(result, sort_keys=True, indent=2))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(1, "native containment rejected: " + str(exc).split(":")[0] + "\n")


if __name__ == "__main__":
    main()
