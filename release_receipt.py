"""Authenticate an independently reviewed HOLD report with an operator-held key.

This symmetric MAC is not a public signature, CI provenance, or release approval.
"""
import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import stat

from toporepair import canonical, digest, strict_json

REPOSITORY = "tltmgnt/TopoRepair-Universal"
DOMAIN = b"TopoRepair-Universal/release-receipt/v1\0"
LIMIT = 1024 * 1024


def is_hex(value, length):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{%d}" % length, value) is not None


def reviewed_body(packet, subject_commit, expected_report_sha256):
    if not is_hex(subject_commit, 40) or not is_hex(expected_report_sha256, 64):
        raise ValueError("explicit reviewed commit and digest required")
    if not isinstance(packet, dict) or set(packet) != {"report", "sha256"}:
        raise ValueError("invalid release packet")
    report = packet["report"]
    if (not isinstance(report, dict) or type(report.get("schema")) is not int
            or report["schema"] != 2 or report.get("execution_authorized") is not False
            or report.get("release_disposition") != "HOLD"
            or not is_hex(report.get("source_commit"), 40)
            or type(report.get("passed")) is not int or report["passed"] <= 0
            or type(report.get("skipped")) is not int or report["skipped"] != 0):
        raise ValueError("unsupported or non-advisory release report")
    checksum = digest(canonical(report))
    if packet["sha256"] != checksum or checksum != expected_report_sha256:
        raise ValueError("release report differs from reviewed digest")
    return {"schema": 1, "kind": "release-evidence-receipt", "repository": REPOSITORY,
            "subject_commit": subject_commit, "source_commit": report["source_commit"],
            "report_sha256": checksum, "release_disposition": "HOLD",
            "execution_authorized": False}


def seal(packet, key, *, subject_commit, expected_report_sha256):
    if type(key) is not bytes or len(key) != 32:
        raise ValueError("32-byte operator-held key required")
    body = reviewed_body(packet, subject_commit, expected_report_sha256)
    tag = hmac.new(key, DOMAIN + canonical(body).encode("utf-8"), hashlib.sha256).hexdigest()
    return {"receipt": body, "hmac_sha256": tag}


def verify(packet, receipt, key, *, subject_commit, expected_report_sha256):
    expected = seal(packet, key, subject_commit=subject_commit,
                    expected_report_sha256=expected_report_sha256)
    if (not isinstance(receipt, dict) or set(receipt) != {"receipt", "hmac_sha256"}
            or not is_hex(receipt["hmac_sha256"], 64)
            or canonical(receipt["receipt"]) != canonical(expected["receipt"])
            or not hmac.compare_digest(receipt["hmac_sha256"], expected["hmac_sha256"])):
        raise ValueError("receipt authentication rejected")
    return True


def read_json(path):
    with path.open("rb") as stream:
        data = stream.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("receipt input exceeds limit")
    return strict_json(data)


def read_key(path):
    # A trusted private directory is required; this is not a hostile-filesystem sandbox.
    if path.is_symlink():
        raise ValueError("symlink key rejected")
    path = path.resolve(strict=True)
    root = Path(__file__).resolve().parent
    if root == path or root in path.parents:
        raise ValueError("key must be kept outside repository")
    if not path.is_file():
        raise ValueError("regular key file required")
    with path.open("rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("regular key file required")
        if os.name == "posix" and (info.st_uid != os.getuid() or info.st_mode & 0o077):
            raise ValueError("key must be owned by operator and private")
        key = stream.read(33)
    if len(key) != 32:
        raise ValueError("invalid key length")
    return key


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("seal", "verify"))
    parser.add_argument("packet", type=Path)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--key-file", required=True, type=Path)
    parser.add_argument("--subject-commit", required=True)
    parser.add_argument("--expected-report-sha256", required=True)
    args = parser.parse_args()
    try:
        if (args.operation == "verify") != (args.receipt is not None):
            raise ValueError("receipt required only for verification")
        key = read_key(args.key_file)
        packet = read_json(args.packet)
        scope = dict(subject_commit=args.subject_commit,
                     expected_report_sha256=args.expected_report_sha256)
        if args.operation == "seal":
            result = seal(packet, key, **scope)
        else:
            verify(packet, read_json(args.receipt), key, **scope)
            result = {"authenticated": True, "release_disposition": "HOLD",
                      "execution_authorized": False}
        print(json.dumps(result, indent=2, sort_keys=True))
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        parser.exit(1, "release evidence receipt rejected\n")


if __name__ == "__main__":
    main()
