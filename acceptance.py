"""Aggregate CI job conclusions; never grant release or execution authority."""
import argparse
import json
import re

from toporepair import canonical, digest

REPOSITORY = "tltmgnt/TopoRepair-Universal"
REQUIRED = ("offline-validation", "sandbox-acceptance")
OPERATIONAL_REQUIRED = REQUIRED + (
    "release-candidate-acceptance", "native-hedgeops-candidate",
    "native-mathos", "native-hedgeops-compiler",
    "native-hedgeops-source-trust", "native-execution-containment",
)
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


def assess_operational(subject_commit, run_id, attempt, conclusions):
    if not isinstance(conclusions, dict) or set(conclusions) != set(OPERATIONAL_REQUIRED):
        raise ValueError("exact operational job groups must be supplied")
    if any(not isinstance(value, str) or value not in CONCLUSIONS
           for value in conclusions.values()):
        raise ValueError("unsupported job conclusion")
    base = assess(subject_commit, run_id, attempt,
                  {name: conclusions[name] for name in REQUIRED})["report"]
    blocked = [name for name in OPERATIONAL_REQUIRED if conclusions[name] != "success"]
    report = dict(base, schema=2, kind="ci-operational-acceptance-summary",
                  required_job_groups=dict(conclusions),
                  blocked_job_groups=blocked,
                  operational_gate="blocked" if blocked else "passed",
                  scope="supplied engineering and native CI conclusions; not authenticated provenance or production approval")
    return {"report": report, "sha256": digest(canonical(report))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--run-id", required=True, type=int)
    parser.add_argument("--attempt", required=True, type=int)
    parser.add_argument("--operational", action="store_true")
    for name in OPERATIONAL_REQUIRED:
        parser.add_argument("--" + name, choices=CONCLUSIONS)
    args = parser.parse_args()
    try:
        conclusions = {name: getattr(args, name.replace("-", "_")) for name in OPERATIONAL_REQUIRED
                       if getattr(args, name.replace("-", "_")) is not None}
        evaluate = assess_operational if args.operational else assess
        packet = evaluate(args.commit, args.run_id, args.attempt, conclusions)
        print(json.dumps(packet, indent=2, sort_keys=True))
        gate = "operational_gate" if args.operational else "engineering_gate"
        return 0 if packet["report"][gate] == "passed" else 1
    except (ValueError, TypeError):
        parser.exit(1, "acceptance rejected; release not authorized\n")


if __name__ == "__main__":
    raise SystemExit(main())
