"""Required-isolation policy and adversarial boundary regression tests."""
import copy
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

import isolation
from history import summarize, validate_summary
from repair import repair, run_gate, sha
from toporepair import canonical, digest


class IsolationTests(unittest.TestCase):
    def make_plan(self, root):
        files = {"bug.py": b"value = 1\n",
                 "regression.py": b"from bug import value\nraise SystemExit(42 if value == 1 else 0)\n",
                 "security.py": b"pass\n", "review.py": b"pass\n"}
        for name, data in files.items():
            (root / name).write_bytes(data)
        return {"files": {name: sha(data) for name, data in files.items()},
                "target": "bug.py", "old": "value = 1", "new": "value = 2",
                "gates": {"regression": "regression.py", "security": "security.py",
                          "independent-check": "review.py"}}

    def test_command_restricts_namespaces_and_mounts(self):
        with tempfile.TemporaryDirectory() as tmp:
            cmd = isolation.command(Path(tmp), "tests/gate.py")
        self.assertEqual(cmd[0], "/usr/bin/bwrap")
        for flag in ("--unshare-user", "--unshare-net", "--unshare-pid",
                     "--unshare-ipc", "--unshare-uts", "--disable-userns",
                     "--die-with-parent", "--new-session", "--clearenv",
                     "--remount-ro"):
            self.assertIn(flag, cmd)
        self.assertNotIn("--share-net", cmd)
        self.assertNotIn("--unshare-user-try", cmd)
        self.assertNotIn("--bind", cmd)
        self.assertEqual(cmd[cmd.index("--cap-drop") + 1], "ALL")
        self.assertEqual(cmd[cmd.index("--size") + 1], str(isolation.SCRATCH))
        self.assertIn("--as=536870912:536870912", cmd)
        self.assertIn("--core=0:0", cmd)
        self.assertEqual(cmd[-1], "/source/tests/gate.py")

    def test_path_and_non_linux_or_root_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("../gate.py", "/gate.py", "-gate.py", "gate.sh"):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    isolation.command(Path(tmp), name)
        with patch("isolation.sys.platform", "darwin"):
            with self.assertRaises(ValueError):
                isolation.check_runtime()
        with patch("isolation.sys.platform", "linux"), patch("isolation.os.geteuid", return_value=0):
            with self.assertRaises(ValueError):
                isolation.check_runtime()

    def test_backend_runs_with_clean_environment_and_timeout(self):
        with tempfile.TemporaryDirectory() as tmp, patch("isolation.check_runtime"), patch("isolation.subprocess.run") as run:
            run.return_value.returncode = 42
            self.assertEqual(isolation.execute(Path(tmp), "gate.py", 7), 42)
            args, kw = run.call_args
            self.assertEqual(args[0][0], isolation.BWRAP)
            self.assertEqual(kw["env"], {"PATH": "/usr/bin"})
            self.assertTrue(kw["close_fds"])
            self.assertEqual(kw["timeout"], 7)
            self.assertEqual(kw["stdout"], subprocess.DEVNULL)

    def test_missing_backend_fails_closed_without_host_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = self.make_plan(root)
            with patch("repair.isolation.execute", side_effect=FileNotFoundError), patch("repair.subprocess.run") as host:
                packet = repair(root, plan, digest(canonical(plan)), allow_run=True, require_isolation=True)
                host.assert_not_called()
            report = packet["report"]
            self.assertEqual(report["schema"], 3)
            self.assertEqual(report["execution_mode"], isolation.MODE)
            self.assertEqual(report["status"], "failed")
            self.assertEqual(report["results"]["baseline-regression"]["reason"], "runner-error-or-timeout")
            self.assertEqual(report["results"]["regression"]["status"], "blocked")
            self.assertNotIn("patch", report)
            self.assertEqual(validate_summary(summarize(packet))["execution_mode"], isolation.MODE)

    def test_backend_timeout_and_nonzero_exit_withhold_success(self):
        for failure in (subprocess.TimeoutExpired("bwrap", 1), ValueError("unsupported")):
            with patch("repair.isolation.execute", side_effect=failure), patch("repair.subprocess.run") as host:
                result = run_gate({"gate.py": b"pass\n"}, "gate.py", 0, require_isolation=True)
                self.assertEqual(result["status"], "failed")
                host.assert_not_called()
        with patch("repair.isolation.execute", return_value=1):
            self.assertEqual(run_gate({"gate.py": b"pass\n"}, "gate.py", 42,
                                      require_isolation=True)["status"], "failed")

    def test_isolated_report_binding_and_legacy_compatibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = self.make_plan(root)
            with patch("repair.isolation.execute", side_effect=[42, 0, 0, 0]) as backend, patch("repair.subprocess.run") as host:
                packet = repair(root, plan, digest(canonical(plan)), allow_run=True, require_isolation=True)
                self.assertEqual(backend.call_count, 4)
                host.assert_not_called()
            self.assertEqual(packet["report"]["status"], "candidate-review-required")
            row = validate_summary(summarize(packet))
            self.assertEqual(row["repair_schema"], 3)
            self.assertEqual(row["execution_mode"], isolation.MODE)
            forged = copy.deepcopy(packet)
            forged["report"]["execution_mode"] = "host"
            forged["sha256"] = digest(canonical(forged["report"]))
            with self.assertRaises(ValueError):
                summarize(forged)
            row["execution_mode"] = "host"
            with self.assertRaises(ValueError):
                validate_summary(row)

    def test_probe_never_converts_backend_failure_to_pass(self):
        with patch("isolation.check_runtime"), patch("isolation.execute", side_effect=OSError("unavailable")) as run:
            self.assertFalse(isolation.probe())
            run.assert_called_once()

    def test_probe_classifies_missing_and_rejected_runtime(self):
        for error, status in ((FileNotFoundError("fixture private path"), "runtime-missing"),
                              (ValueError("fixture private path"), "runtime-rejected"),
                              (PermissionError("fixture private path"), "runtime-rejected")):
            with self.subTest(status=status), patch("isolation.check_runtime", side_effect=error), patch("isolation.execute") as run:
                self.assertEqual(isolation.probe_status(), status)
                run.assert_not_called()

    def test_probe_classifies_execution_result(self):
        with patch("isolation.check_runtime"), patch("isolation.execute", side_effect=[0, 1, 42]) as run:
            self.assertEqual(isolation.probe_status(), "passed")
            self.assertEqual(isolation.probe_status(), "backend-or-probe-nonzero")
            self.assertEqual(isolation.probe_status(), "backend-or-probe-nonzero")
            self.assertEqual(run.call_count, 3)

    def test_probe_classifies_timeout_and_error(self):
        for error, status in ((subprocess.TimeoutExpired("fixture command", 20), "probe-timeout"),
                              (OSError("fixture private path"), "probe-error")):
            with self.subTest(status=status), patch("isolation.check_runtime"), patch("isolation.execute", side_effect=error) as run:
                self.assertEqual(isolation.probe_status(), status)
                run.assert_called_once()

    def test_probe_exit_status_distinguishes_control_failures(self):
        expected = {81: "namespace-check-failed", 82: "resource-limit-check-failed",
                    83: "source-write-check-failed", 84: "scratch-check-failed",
                    85: "host-home-check-failed", 86: "capability-check-failed"}
        self.assertEqual(isolation.probe_exit_status(0), "passed")
        for code, status in expected.items():
            with self.subTest(code=code):
                self.assertEqual(isolation.probe_exit_status(code), status)
        for code in (1, -9, 42, 87, False, None):
            self.assertEqual(isolation.probe_exit_status(code), "backend-or-probe-nonzero")

    def test_probe_program_is_valid_python_and_bound_to_host_namespaces(self):
        def capture(root, script, timeout):
            source = (root / script).read_text()
            compile(source, script, "exec")
            for name in ("net", "pid", "user", "mnt", "ipc", "uts"):
                self.assertIn(repr(name), source)
            self.assertIn("CapEff:", source)
            self.assertIn("RLIMIT_NPROC", source)
            self.assertIn("sys.exit(83)", source)
            self.assertEqual(timeout, 20)
            return 81
        with patch("isolation.check_runtime"), patch("isolation.execute", side_effect=capture):
            self.assertEqual(isolation.probe_status(), "namespace-check-failed")


if __name__ == "__main__":
    unittest.main()
