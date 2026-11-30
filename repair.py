"""Validate an operator-approved literal repair in fresh staged workspaces."""
import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from toporepair import canonical, candidate, digest, strict_json
import isolation

GATES = ("regression", "security", "independent-check")
BASELINE_FAILURE = 42
MAX_FILE = 1024 * 1024
MAX_TOTAL = 8 * MAX_FILE
TIMEOUT = 20


def sha(data):
    return hashlib.sha256(data).hexdigest()


def valid_path(name):
    return isinstance(name, str) and len(name) <= 200 and all(
        re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", part)
        for part in name.split("/"))


def load_plan(root, plan):
    if not isinstance(plan, dict) or set(plan) != {"files", "target", "old", "new", "gates"}:
        raise ValueError("invalid repair plan")
    files, gates = plan["files"], plan["gates"]
    if not isinstance(files, dict) or not 1 <= len(files) <= 64:
        raise ValueError("invalid source manifest")
    if any(not valid_path(p) or not isinstance(h, str) or not re.fullmatch(r"[0-9a-f]{64}", h)
           for p, h in files.items()):
        raise ValueError("invalid path or digest")
    if not isinstance(gates, dict) or set(gates) != set(GATES):
        raise ValueError("all validation gates are required")
    target = plan["target"]
    if (not valid_path(target) or target not in files or
            any(not valid_path(p) or p not in files or not p.endswith(".py") or p == target
                for p in gates.values()) or len(set(gates.values())) != len(GATES)):
        raise ValueError("invalid target or gate scripts")
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("source must be a directory")
    baseline = {}
    for name, expected in sorted(files.items()):
        path = root
        for part in name.split("/"):
            path = path / part
            if path.is_symlink():
                raise ValueError("symlink source rejected")
        if not path.is_file():
            raise ValueError("nonregular source rejected")
        with path.open("rb") as stream:
            data = stream.read(MAX_FILE + 1)
        if len(data) > MAX_FILE or sha(data) != expected:
            raise ValueError("source size or fingerprint mismatch")
        baseline[name] = data
    if sum(map(len, baseline.values())) > MAX_TOTAL:
        raise ValueError("source size limit exceeded")
    original = baseline[target].decode("utf-8")
    revised = candidate(original, files[target], plan["old"], plan["new"])["candidate_text"]
    if any("\r" in text or "\0" in text or not text.endswith("\n") for text in (original, revised)):
        raise ValueError("target must be LF-terminated UTF-8 text")
    updated = revised.encode("utf-8")
    if len(updated) > MAX_FILE or sum(map(len, baseline.values())) - len(baseline[target]) + len(updated) > MAX_TOTAL:
        raise ValueError("candidate size limit exceeded")
    patch = "".join(difflib.unified_diff([line + "\n" for line in original.split("\n")[:-1]],
                    [line + "\n" for line in revised.split("\n")[:-1]], "a/" + target, "b/" + target))
    return baseline, {**baseline, target: updated}, patch


def run_gate(snapshot, script, expected, *, require_isolation=False):
    with tempfile.TemporaryDirectory(prefix="tru-repair-") as tmp:
        root = Path(tmp) / "source"
        root.mkdir()
        home = Path(tmp) / "home"
        home.mkdir()
        for name, data in snapshot.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        env = {"PATH": os.defpath, "HOME": str(home), "TMPDIR": str(home),
               "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        try:
            if require_isolation:
                exit_code = isolation.execute(root, script, TIMEOUT)
            else:
                exit_code = subprocess.run([sys.executable, "-B", script], cwd=root, env=env,
                                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                           stderr=subprocess.DEVNULL, timeout=TIMEOUT, check=False).returncode
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return {"status": "failed", "reason": "runner-error-or-timeout"}
        observed = {}
        for path in root.rglob("*"):
            if path.is_symlink() or (not path.is_dir() and not path.is_file()):
                return {"status": "failed", "reason": "workspace-mutated"}
            if path.is_file():
                name = path.relative_to(root).as_posix()
                if name not in snapshot or path.stat().st_size != len(snapshot[name]):
                    return {"status": "failed", "reason": "workspace-mutated"}
                observed[name] = path.read_bytes()
        if observed != snapshot:
            return {"status": "failed", "reason": "workspace-mutated"}
        return {"status": "passed" if exit_code == expected else "failed",
                "exit_code": exit_code, "expected_exit_code": expected}


def repair(root, plan, approved_sha256, *, allow_run=False, require_isolation=False):
    if type(require_isolation) is not bool:
        raise ValueError("explicit isolation policy required")
    if allow_run is not True or digest(canonical(plan)) != approved_sha256:
        raise ValueError("explicit approval of exact plan required")
    baseline, updated, patch = load_plan(root, plan)
    steps = [("baseline-regression", baseline, plan["gates"]["regression"], BASELINE_FAILURE)]
    steps += [(gate, updated, plan["gates"][gate], 0) for gate in GATES]
    results = {}
    for gate, snapshot, script, expected in steps:
        results[gate] = (run_gate(snapshot, script, expected, require_isolation=require_isolation) if all(
            row["status"] == "passed" for row in results.values()) else {"status": "blocked"})
    passed = all(row["status"] == "passed" for row in results.values())
    report = {"schema": 2, "plan_sha256": approved_sha256, "results": results,
              "status": "candidate-review-required" if passed else "failed",
              "execution_authorized": False}
    if require_isolation:
        report.update(schema=3, execution_mode=isolation.MODE)
    if passed:
        report.update(patch=patch, patch_sha256=digest(patch),
                      candidate_sha256=sha(updated[plan["target"]]))
    return {"report": report, "sha256": digest(canonical(report))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--approve-sha256", required=True)
    parser.add_argument("--allow-run", action="store_true")
    parser.add_argument("--require-isolation", action="store_true", help="Require Linux Bubblewrap; never fall back")
    args = parser.parse_args()
    try:
        with args.plan.open("rb") as stream:
            raw = stream.read(MAX_FILE + 1)
        if len(raw) > MAX_FILE:
            raise ValueError("plan too large")
        result = repair(args.source, strict_json(raw), args.approve_sha256, allow_run=args.allow_run, require_isolation=args.require_isolation)
        print(json.dumps(result, indent=2))
        return 0 if result["report"]["status"] == "candidate-review-required" else 1
    except (OSError, ValueError, TypeError, RecursionError):
        parser.exit(1, "repair rejected; no patch published\n")


if __name__ == "__main__":
    raise SystemExit(main())
