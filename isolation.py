"""Opt-in Linux Bubblewrap gate runner; no unsandboxed fallback."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

BWRAP = "/usr/bin/bwrap"
PYTHON = "/usr/bin/python3"
PRLIMIT = "/usr/bin/prlimit"
MODE = "bubblewrap-required"
SCRATCH = 16 * 1024 * 1024
# Per-process limits (NPROC is per real UID on Linux, not a cgroup).
LIMITS = ("--as=536870912:536870912", "--cpu=10:10",
          "--fsize=1048576:1048576", "--nofile=64:64",
          "--nproc=128:128", "--core=0:0")


def check_runtime():
    if sys.platform != "linux" or os.geteuid() == 0:
        raise ValueError("unprivileged Linux runner required")
    for name in (BWRAP, PYTHON, PRLIMIT):
        path = Path(name)
        info = path.stat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
                or info.st_mode & (stat.S_ISUID | stat.S_ISGID | 0o022)
                or not os.access(path, os.X_OK)):
            raise ValueError("trusted non-setuid system runtime required")


def command(root, script):
    if (not isinstance(script, str) or len(script) > 200
            or not script.endswith(".py") or not all(
                re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", part)
                for part in script.split("/"))):
        raise ValueError("invalid gate script")
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("invalid staged directory")
    return [BWRAP, "--unshare-user", "--unshare-pid", "--unshare-net",
            "--unshare-ipc", "--unshare-uts", "--disable-userns",
            "--die-with-parent", "--new-session", "--cap-drop", "ALL",
            "--clearenv", "--ro-bind", "/usr", "/usr",
            "--ro-bind-try", "/lib", "/lib", "--ro-bind-try", "/lib64", "/lib64",
            "--proc", "/proc", "--dev", "/dev",
            "--size", str(SCRATCH), "--tmpfs", "/tmp",
            "--ro-bind", str(root), "/source", "--chdir", "/source",
            "--setenv", "PATH", "/usr/bin", "--setenv", "HOME", "/tmp",
            "--setenv", "TMPDIR", "/tmp", "--remount-ro", "/",
            "--", PRLIMIT, *LIMITS, "--", PYTHON, "-I", "-B", "-S", "-c",
            "import pathlib,runpy,sys; p=pathlib.Path(sys.argv[1]); "
            "sys.path.insert(0,str(p.parent)); runpy.run_path(str(p),run_name='__main__')",
            "/source/" + script]


def execute(root, script, timeout):
    """Return the actual backend exit status or raise; never run host Python."""
    check_runtime()
    return subprocess.run(command(root, script), env={"PATH": "/usr/bin"},
                          stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, close_fds=True,
                          timeout=timeout, check=False).returncode

PROBE_FAILURES = {
    81: "namespace-check-failed",
    82: "resource-limit-check-failed",
    83: "source-write-check-failed",
    84: "scratch-check-failed",
    85: "host-home-check-failed",
    86: "capability-check-failed",
}


def probe_exit_status(code):
    if type(code) is not int:
        return "backend-or-probe-nonzero"
    if code == 0:
        return "passed"
    return PROBE_FAILURES.get(code, "backend-or-probe-nonzero")


def probe_status():
    """Distinguish preflight and execution failures without leaking host details."""
    try:
        check_runtime()
    except FileNotFoundError:
        return "runtime-missing"
    except (OSError, ValueError):
        return "runtime-rejected"
    try:
        with tempfile.TemporaryDirectory(prefix="tru-isolation-probe-") as tmp:
            root = Path(tmp)
            namespaces = {name: os.readlink("/proc/self/ns/" + name)
                          for name in ("net", "pid", "user", "mnt", "ipc", "uts")}
            (root / "probe.py").write_text(
                "import os,pathlib,resource,sys\n"
                + "for name, original in " + repr(namespaces) + ".items():\n"
                + " if os.readlink('/proc/self/ns/' + name) == original: sys.exit(81)\n"
                + "for item, expected in ((resource.RLIMIT_CORE,0),(resource.RLIMIT_NOFILE,64),"
                + "(resource.RLIMIT_FSIZE,1048576),(resource.RLIMIT_AS,536870912),"
                + "(resource.RLIMIT_CPU,10),(resource.RLIMIT_NPROC,128)):\n"
                + " if resource.getrlimit(item) != (expected,expected): sys.exit(82)\n"
                + "try:\n pathlib.Path('/source/blocked').write_text('x')\n"
                + "except OSError:\n pass\nelse:\n sys.exit(83)\n"
                + "try:\n pathlib.Path('/tmp/scratch').write_text('ok')\n"
                + "except OSError:\n sys.exit(84)\n"
                + "if pathlib.Path('/home/runner').exists(): sys.exit(85)\n"
                + "status = pathlib.Path('/proc/self/status').read_text().splitlines()\n"
                + "if not any(line.startswith('CapEff:') and int(line.split()[1],16)==0 for line in status): sys.exit(86)\n",
                encoding="utf-8")
            code = execute(root, "probe.py", 20)
            return probe_exit_status(code)
    except subprocess.TimeoutExpired:
        return "probe-timeout"
    except (OSError, ValueError, subprocess.SubprocessError):
        return "probe-error"


def probe():
    return probe_status() == "passed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", action="store_true", required=True)
    parser.parse_args()
    status = probe_status()
    passed = status == "passed"
    print(json.dumps({"backend": MODE, "probe_passed": passed, "probe_status": status,
                      "execution_authorized": False}, sort_keys=True))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
