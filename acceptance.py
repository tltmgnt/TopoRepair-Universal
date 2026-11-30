"""Aggregate CI job conclusions; never grant release or execution authority."""
import argparse
import json
import re

from toporepair import canonical, digest

REPOSITORY = "tltmgnt/TopoRepair-Universal"
REQUIRED = ("offline-validation", "sandbox-acceptance")
CONCLUSIONS = ("success", "failure", "cancelled", "skipped")
PENDING = ("independent-security-review", "hostile-workload-containment",
           "live-provider-compatibility", "native-target-acceptance",
           "licensing-and-redistribution", "maintainer-release-approval")


def assess(subject_commit, run_id, attempt, conclusions):
    if not isinstance(subject_commit, str) or not re.fullmatch(r"[0-9a-f]{40}", subject_commit):
        raise ValueError("full subject commit required")
    if (type(run_id) is not int or run_id <= 0 or
            type(attempt) is not int or attempt <= 0):
        raise ValueError("positive CI run and attempt required")
    if not isinstance(conclusions, dict) or set(conclusions) != set(REQUIRED):
        raise ValueError("exact required job groups must be supplied")
    if any(not isinstance(value, str) or value not in CONCLUSIONS
           for value in conclusions.values()):
        raise ValueError("unsupported job conclusion")
    passed = all(conclusions[name] == "success" for name in REQUIRED)
    report = {"schema": 1, "kind": "ci-acceptance-summary", "repository": REPOSITORY,
              "subject_commit": subject_commit, "run_id": run_id, "run_attempt": attempt,
              "required_job_groups": dict(conclusions),
              "engineering_gate": "passed" if passed else "blocked",
              "pending": list(PENDING), "release_disposition": "HOLD",
              "execution_authorized": False, "publication_authorized": False,
              "scope": "supplied CI conclusions; not authenticated provenance"}
    return {"report": report, "sha256": digest(canonical(report))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--run-id", required=True, type=int)
    parser.add_argument("--attempt", required=True, type=int)
    for name in REQUIRED:
        parser.add_argument("--" + name, required=True, choices=CONCLUSIONS)
    args = parser.parse_args()
    try:
        packet = assess(args.commit, args.run_id, args.attempt,
                        {name: getattr(args, name.replace("-", "_")) for name in REQUIRED})
        print(json.dumps(packet, indent=2, sort_keys=True))
        return 0 if packet["report"]["engineering_gate"] == "passed" else 1
    except (ValueError, TypeError):
        parser.exit(1, "acceptance rejected; release not authorized\n")


if __name__ == "__main__":
    raise SystemExit(main())
