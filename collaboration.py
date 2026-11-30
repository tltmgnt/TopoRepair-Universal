"""Offline cross-provider advisory review; unanimity is not proof."""
import argparse
from collections import Counter
import json
from pathlib import Path

from toporepair import ACTIONS, PROFILES, analyze, canonical, digest, proposal, strict_json

MAX_INPUT = 1024 * 1024


def review(request):
    if not isinstance(request, dict) or set(request) != {"incident", "providers", "submissions"}:
        raise ValueError("invalid panel request")
    incident, providers, submissions = (request[k] for k in ("incident", "providers", "submissions"))
    if not isinstance(incident, dict) or set(incident) != {"graph", "changed", "diagnostic"}:
        raise ValueError("invalid incident")
    if (not isinstance(providers, list) or not 2 <= len(providers) <= len(PROFILES)
            or any(not isinstance(p, str) or p not in PROFILES for p in providers)
            or len(set(providers)) != len(providers)):
        raise ValueError("require distinct known provider profiles")
    if not isinstance(submissions, dict) or not set(submissions) <= set(providers):
        raise ValueError("unexpected submission profile")
    context = digest(canonical(incident))
    local = analyze(incident)["report"]["recommended_action"]
    votes = {}
    for provider in sorted(providers):
        if provider not in submissions:
            votes[provider] = {"status": "missing"}
            continue
        submission = submissions[provider]
        if (not isinstance(submission, dict) or set(submission) != {"incident_sha256", "response"}
                or submission["incident_sha256"] != context):
            votes[provider] = {"status": "rejected", "reason": "context-or-envelope-mismatch"}
            continue
        try:
            action = proposal(provider, submission["response"])
            fingerprint = digest(canonical(submission["response"]))
        except (ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError):
            votes[provider] = {"status": "rejected", "reason": "invalid-response"}
            continue
        votes[provider] = {"status": "accepted", "action": action, "response_sha256": fingerprint}
    counts = Counter(v["action"] for v in votes.values() if v["status"] == "accepted")
    complete = sum(counts.values()) == len(providers)
    consensus = next(iter(counts)) if complete and len(counts) == 1 else None
    status = ("incomplete-review-required" if not complete else
              "aligned-review-required" if consensus == local else "disagreement-review-required")
    report = {"schema": 1, "kind": "cross-model-review", "incident_sha256": context,
              "request_sha256": digest(canonical(request)), "votes": votes,
              "counts": {action: counts[action] for action in ACTIONS},
              "consensus": consensus, "deterministic_action": local, "status": status,
              "required_validation": ["regression", "security", "independent-review"],
              "fresh_validation_required": True, "execution_authorized": False}
    return {"report": report, "sha256": digest(canonical(report))}


def verify(request, packet):
    """Replay all input normalization and compare exact canonical JSON types."""
    if canonical(review(request)) != canonical(packet):
        raise ValueError("panel replay mismatch")
    return True


def read_json(path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_INPUT + 1)
    if len(raw) > MAX_INPUT:
        raise ValueError("input exceeds limit")
    return strict_json(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    parser.add_argument("--verify", type=Path, help="Replay a previously generated report")
    args = parser.parse_args()
    try:
        request = read_json(args.request)
        result = review(request) if args.verify is None else {"replayed": verify(request, read_json(args.verify))}
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        parser.exit(1, "panel review rejected\n")


if __name__ == "__main__":
    main()
