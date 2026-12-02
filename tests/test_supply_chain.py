import io
from pathlib import Path
import tempfile
import unittest
import warnings
import zipfile

from supply_chain import FILES, MANIFEST, build, encode_archive, manifest, sha, verify

COMMIT = "a" * 40


def sources():
    files = {name: b"# reviewed fixture\n" for name in FILES}
    files["LICENSE"] = (Path(__file__).resolve().parents[1] / "LICENSE").read_bytes()
    files["adapters.py"] = b"import json\nfrom toporepair import canonical\n"
    return files


class SupplyChainTests(unittest.TestCase):
    def test_deterministic_manifest_and_archive(self):
        files = sources()
        first = encode_archive(files, COMMIT)
        second = encode_archive(dict(reversed(list(files.items()))), COMMIT)
        self.assertEqual(first, second)
        result = verify(first, COMMIT, sha(first))
        self.assertIs(result["integrity_verified"], True)
        self.assertEqual(result["manifest"]["imports"]["stdlib_modules"], ["json"])
        self.assertEqual(result["manifest"]["imports"]["local_modules"], ["toporepair"])
        self.assertEqual(result["manifest"]["imports"]["third_party_direct_imports"], [])
        self.assertEqual(result["manifest"]["files"]["adapters.py"]["sha256"], sha(files["adapters.py"]))
        self.assertEqual(result["manifest"]["schema"], 2)
        self.assertEqual(result["manifest"]["license"]["declared"], "Apache-2.0")
        self.assertEqual(result["manifest"]["license"]["sha256"], sha(files["LICENSE"]))
        self.assertIs(result["manifest"]["license"]["rights_review_required"], True)
        self.assertIs(result["manifest"]["publication_authorized"], False)
        self.assertIs(result["manifest"]["execution_authorized"], False)

    def test_wrong_digest_or_commit_rejected(self):
        data = encode_archive(sources(), COMMIT)
        for commit, checksum in ((COMMIT, "0" * 64), ("b" * 40, sha(data)),
                                 (COMMIT, None), ("main", sha(data))):
            with self.subTest(commit=commit, checksum=checksum), self.assertRaises(ValueError):
                verify(data, commit, checksum)

    def test_tampered_bytes_and_trailing_data_rejected(self):
        data = encode_archive(sources(), COMMIT)
        with self.assertRaises(ValueError):
            verify(data + b"suffix", COMMIT, sha(data))
        with self.assertRaisesRegex(ValueError, "noncanonical"):
            verify(data + b"suffix", COMMIT, sha(data + b"suffix"))

    def test_duplicate_unexpected_and_traversal_members_rejected(self):
        for name in (FILES[0], "../outside.py", "secret.env"):
            out = io.BytesIO(encode_archive(sources(), COMMIT))
            with warnings.catch_warnings(), zipfile.ZipFile(out, "a") as archive:
                warnings.simplefilter("ignore", UserWarning)
                archive.writestr(name, b"unexpected")
            data = out.getvalue()
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "members"):
                verify(data, COMMIT, sha(data))

    def test_forged_manifest_rejected_even_with_rehashed_archive(self):
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as archive:
            for name, data in sorted({**sources(), MANIFEST: b'{"publication_authorized":true}'}.items()):
                archive.writestr(name, data)
        data = out.getvalue()
        with self.assertRaisesRegex(ValueError, "noncanonical"):
            verify(data, COMMIT, sha(data))

    def test_unknown_import_and_relative_import_rejected(self):
        for source in (b"import unreviewed_vendor\n", b"from . import secret\n"):
            files = sources()
            files["adapters.py"] = source
            with self.subTest(source=source), self.assertRaises(ValueError):
                encode_archive(files, COMMIT)

    def test_source_set_and_size_limits(self):
        files = sources()
        del files["adapters.py"]
        with self.assertRaises(ValueError):
            manifest(files, COMMIT)
        files = sources()
        files["adapters.py"] = b"x" * (1024 * 1024 + 1)
        with self.assertRaises(ValueError):
            manifest(files, COMMIT)

    def test_build_ignores_unlisted_files_and_rejects_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, data in sources().items():
                (root / name).write_bytes(data)
            (root / ".env").write_text("fixture secret")
            archive = build(root, COMMIT)
            with zipfile.ZipFile(io.BytesIO(archive)) as handle:
                self.assertEqual(handle.namelist(), sorted((*FILES, MANIFEST)))
            target = root / FILES[0]
            target.unlink()
            target.symlink_to(root / ".env")
            with self.assertRaises(ValueError):
                build(root, COMMIT)

    def test_missing_or_changed_license_rejected(self):
        files = sources()
        del files["LICENSE"]
        with self.assertRaisesRegex(ValueError, "file set"):
            encode_archive(files, COMMIT)
        files = sources()
        files["LICENSE"] += b"unreviewed change"
        with self.assertRaisesRegex(ValueError, "license bytes"):
            encode_archive(files, COMMIT)

    def test_notice_presence_requires_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, data in sources().items():
                (root / name).write_bytes(data)
            for name in ("NOTICE", "NOTICE.txt", "NOTICE.md"):
                notice = root / name
                notice.write_text("unreviewed notice")
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, "notice materials"):
                    build(root, COMMIT)
                notice.unlink()


if __name__ == "__main__":
    unittest.main()
