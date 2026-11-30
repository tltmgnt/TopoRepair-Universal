"""Deterministic, source-only candidate archive; no publication or installation."""
import argparse
import ast
import hashlib
import hmac
import io
import json
from pathlib import Path
import re
import sys
import zipfile

from toporepair import canonical

MODULES = tuple(sorted(("adapters.py", "collaboration.py", "history.py", "isolation.py", "onboard.py",
                      "repair.py", "release_receipt.py", "resolver.py",
                      "supply_chain.py", "toporepair.py")))
LICENSE_BLOB = "261eeb9e9f8b2b4b0d119366dda99c6fd7d35c64"
FILES = tuple(sorted((*MODULES, "LICENSE")))
MANIFEST = "MANIFEST.json"
LIMIT = 1024 * 1024
ARCHIVE_LIMIT = 14 * LIMIT
REPOSITORY = "tltmgnt/TopoRepair-Universal"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_limited(path, limit):
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular nonsymlink file required")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("file exceeds limit")
    return data


def inventory(files):
    """Static direct import roots, not a transitive dependency or vulnerability scan."""
    local = {Path(name).stem for name in MODULES}
    roots = set()
    for name in MODULES:
        data = files[name]
        for node in ast.walk(ast.parse(data.decode("utf-8"))):
            if isinstance(node, ast.Import):
                roots.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.level or not node.module:
                    raise ValueError("relative import outside source bundle contract")
                roots.add(node.module.split(".")[0])
    unknown = roots - local - sys.stdlib_module_names
    if unknown:
        raise ValueError("unreviewed direct import")
    return {"scope": "static direct imports in selected Python files",
            "local_modules": sorted(roots & local),
            "stdlib_modules": sorted(roots - local),
            "third_party_direct_imports": []}


def manifest(files, commit):
    if not isinstance(commit, str) or re.fullmatch(r"[0-9a-f]{40}", commit) is None:
        raise ValueError("full reviewed source commit required")
    if set(files) != set(FILES):
        raise ValueError("source file set mismatch")
    if any(type(data) is not bytes or len(data) > LIMIT for data in files.values()):
        raise ValueError("invalid source bytes")
    license_data = files["LICENSE"]
    license_blob = hashlib.sha1(b"blob %d\0" % len(license_data) + license_data,
                                usedforsecurity=False).hexdigest()
    if license_blob != LICENSE_BLOB:
        raise ValueError("reviewed license bytes required")
    return {"schema": 2, "kind": "source-candidate-manifest", "repository": REPOSITORY,
            "subject_commit": commit, "scope": "selected source modules and reviewed license",
            "license": {"declared": "Apache-2.0", "path": "LICENSE",
                        "sha256": sha(license_data), "rights_review_required": True},
            "files": {name: {"sha256": sha(data), "bytes": len(data)}
                      for name, data in sorted(files.items())},
            "imports": inventory(files), "release_disposition": "HOLD",
            "execution_authorized": False, "publication_authorized": False}


def encode_archive(files, commit):
    report = manifest(files, commit)
    entries = {**files, MANIFEST: (canonical(report) + "\n").encode("utf-8")}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
        for name, data in sorted(entries.items()):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_STORED
            archive.writestr(info, data)
    return out.getvalue()


def build(root, commit):
    root = Path(root).resolve(strict=True)
    if any((root / name).exists() or (root / name).is_symlink()
           for name in ("NOTICE", "NOTICE.txt", "NOTICE.md")):
        raise ValueError("notice materials require explicit archive policy review")
    files = {name: read_limited(root / name, LIMIT) for name in FILES}
    return encode_archive(files, commit)


def verify(data, commit, expected_sha256):
    """Verify reviewed outer digest and exact canonical archive; never extract."""
    if (type(data) is not bytes or len(data) > ARCHIVE_LIMIT
            or not isinstance(expected_sha256, str)
            or re.fullmatch(r"[0-9a-f]{64}", expected_sha256) is None
            or not hmac.compare_digest(sha(data), expected_sha256)):
        raise ValueError("archive digest mismatch or invalid input")
    with zipfile.ZipFile(io.BytesIO(data), "r") as archive:
        infos = archive.infolist()
        if [item.filename for item in infos] != sorted((*FILES, MANIFEST)):
            raise ValueError("unexpected archive members")
        if any(item.compress_type != zipfile.ZIP_STORED or item.flag_bits
               or item.file_size > LIMIT or item.file_size != item.compress_size for item in infos):
            raise ValueError("unsupported archive member")
        files = {name: archive.read(name) for name in FILES}
    # Exact reconstruction also rejects altered metadata, manifests and trailing data.
    if not hmac.compare_digest(data, encode_archive(files, commit)):
        raise ValueError("noncanonical archive or wrong commit")
    return {"archive_sha256": expected_sha256, "manifest": manifest(files, commit),
            "integrity_verified": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("build", "verify"))
    parser.add_argument("archive", type=Path)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--expected-sha256")
    args = parser.parse_args()
    try:
        if args.operation == "build":
            if args.expected_sha256 is not None:
                raise ValueError("expected digest is for verification only")
            root = args.source.resolve(strict=True)
            target = args.archive.resolve()
            if root == target or root in target.parents:
                raise ValueError("archive output must be outside source directory")
            data = build(root, args.commit)
            result = verify(data, args.commit, sha(data))
            with args.archive.open("xb") as stream:
                stream.write(data)
        else:
            data = read_limited(args.archive, ARCHIVE_LIMIT)
            result = verify(data, args.commit, args.expected_sha256)
        print(json.dumps(result, indent=2, sort_keys=True))
    except (OSError, ValueError, TypeError, SyntaxError, zipfile.BadZipFile,
            RuntimeError, NotImplementedError):
        parser.exit(1, "source candidate rejected; publication not authorized\n")


if __name__ == "__main__":
    main()
