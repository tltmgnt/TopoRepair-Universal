import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import native_containment as n


class NativeContainmentTests(unittest.TestCase):
    def fixture(self, root):
        h, m = root / "h", root / "m"
        h.mkdir()
        m.mkdir()
        profiles = {}
        for name, (pins, filename, count) in n.PROFILES.items():
            mock_pins = {}
            for relative in pins:
                owner, rel = relative.split("/", 1)
                path = (h if owner == "hedgeops" else m) / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                data = ("# " + relative + "\n").encode()
                path.write_bytes(data)
                mock_pins[relative] = hashlib.sha256(data).hexdigest()
            profiles[name] = (mock_pins, filename, count)
        return h, m, profiles

    def test_fixed_profile_rosters(self):
        self.assertEqual(len(n.PILOT), 7)
        self.assertEqual(len(n.WORKBENCH), 16)
        self.assertEqual(len(n.HTTP), 17)
        self.assertEqual(len(set().union(*(set(row[0]) for row in n.PROFILES.values()))), 25)
        self.assertEqual(sum(row[2] for row in n.PROFILES.values()), 19)
        for pins, filename, count in n.PROFILES.values():
            self.assertIn("hedgeops/tests/" + filename, pins)
            compile(n.gate_source(filename, count), "check.py", "exec")
            self.assertTrue(all(len(x) == 64 for x in pins.values()))

    def test_requires_explicit_consent_before_reads_or_probe(self):
        with patch.object(n, "read_sources") as read, patch.object(n.isolation, "probe") as probe:
            for value in (False, 1, None):
                with self.assertRaises(ValueError):
                    n.assess("unused", "unused", allow_run=value)
            read.assert_not_called()
            probe.assert_not_called()

    def test_entire_roster_verified_before_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            h, m, profiles = self.fixture(Path(tmp))
            (m / "mathos/tga_theorem.py").write_text("# modified")
            with patch.object(n, "PROFILES", profiles), patch.object(n.isolation, "probe") as probe, patch.object(n.isolation, "execute") as run:
                with self.assertRaisesRegex(ValueError, "fingerprint mismatch"):
                    n.assess(h, m, allow_run=True)
                probe.assert_not_called()
                run.assert_not_called()

    def test_symlink_rejected_even_for_identical_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            h, m, profiles = self.fixture(Path(tmp))
            p = h / "market_regime_policy.py"
            real = h / "copy.py"
            p.rename(real)
            p.symlink_to(real)
            with self.assertRaisesRegex(ValueError, "symlink"):
                n.read_sources(h, m, profiles["commercial-pilot"][0])

    def test_separate_exact_stages_and_advisory_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            h, m, profiles = self.fixture(Path(tmp))
            stages = []
            def execute(root, script, timeout):
                index = len(stages)
                pins, filename, count = list(profiles.values())[index]
                self.assertEqual({p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()},
                                 set(pins) | {"check.py"})
                self.assertEqual((root / script).read_text(), n.gate_source(filename, count))
                self.assertEqual(timeout, 20)
                stages.append(root)
                return 0
            with patch.object(n, "PROFILES", profiles), patch.object(n.isolation, "probe", return_value=True), patch.object(n.isolation, "execute", side_effect=execute):
                report = n.assess(h, m, allow_run=True)
            self.assertEqual(len(set(stages)), 3)
            self.assertTrue(all(not p.exists() for p in stages))
            self.assertEqual(report["release_disposition"], "HOLD")
            self.assertIs(report["execution_authorized"], False)

    def test_probe_or_first_profile_failure_stops_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            h, m, profiles = self.fixture(Path(tmp))
            with patch.object(n, "PROFILES", profiles), patch.object(n.isolation, "probe", return_value=False), patch.object(n.isolation, "execute") as run:
                with self.assertRaisesRegex(ValueError, "probe failed"):
                    n.assess(h, m, allow_run=True)
                run.assert_not_called()
            with patch.object(n, "PROFILES", profiles), patch.object(n.isolation, "probe", return_value=True), patch.object(n.isolation, "execute", return_value=1) as run:
                with self.assertRaisesRegex(ValueError, "profile failed"):
                    n.assess(h, m, allow_run=True)
                run.assert_called_once()


    def test_direct_operations_have_fixed_source_rosters(self):
        self.assertEqual(set(n.DIRECT), {"pilot-replay", "workbench-presets"})
        self.assertEqual(len(n.DIRECT["pilot-replay"][0]), 6)
        self.assertEqual(len(n.DIRECT["workbench-presets"][0]), 15)
        for pins, script in n.DIRECT.values():
            self.assertFalse(any("/tests/" in name for name in pins))
            compile(script, "check.py", "exec")

    def test_direct_operation_rejects_missing_consent_or_unknown_operation(self):
        with patch.object(n, "read_sources") as read, patch.object(n.isolation, "probe") as probe:
            for value in (False, 1, None):
                with self.assertRaises(ValueError):
                    n.direct_review("h", "m", "pilot-replay", allow_run=value)
            for operation in ("arbitrary-script", [], None):
                with self.assertRaises(ValueError):
                    n.direct_review("h", "m", operation, allow_run=True)
            read.assert_not_called()
            probe.assert_not_called()

    def test_direct_operation_fails_closed(self):
        with patch.object(n, "read_sources", return_value={}), patch.object(n.isolation, "probe", return_value=False), patch.object(n.isolation, "execute") as run:
            with self.assertRaisesRegex(ValueError, "probe failed"):
                n.direct_review("h", "m", "pilot-replay", allow_run=True)
            run.assert_not_called()
        with patch.object(n, "read_sources", return_value={}), patch.object(n.isolation, "probe", return_value=True), patch.object(n.isolation, "execute", return_value=1) as run:
            with self.assertRaisesRegex(ValueError, "direct review failed"):
                n.direct_review("h", "m", "pilot-replay", allow_run=True)
            run.assert_called_once()

    def test_direct_operation_stages_only_reviewed_inputs(self):
        for operation, (pins, script) in n.DIRECT.items():
            data = {name: name.encode() for name in pins}
            def execute(root, filename, timeout):
                self.assertEqual({p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()},
                                 set(pins) | {"check.py"})
                self.assertEqual((root / filename).read_text(), script)
                self.assertEqual(timeout, 20)
                return 0
            with patch.object(n, "read_sources", return_value=data) as read, patch.object(n.isolation, "probe", return_value=True), patch.object(n.isolation, "execute", side_effect=execute):
                report = n.direct_review("h", "m", operation, allow_run=True)
                read.assert_called_once_with("h", "m", pins)
                self.assertEqual(report["operation"], operation)
                self.assertEqual(report["release_disposition"], "HOLD")
                self.assertIs(report["execution_authorized"], False)


if __name__ == "__main__":
    unittest.main()
