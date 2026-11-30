# Security assurance and release trust boundaries

TRU-15 engineering threat review — not an independent security audit.

## Assets and boundaries

Protect source and dependency locks, model credentials, repair evidence,
review decisions, release receipts, and target repository integrity.
Trust the reviewed checkout, operator, Python runtime, selected CI actions
and gate scripts separately. Treat diagnostics, model output, evidence
files, package metadata, network responses and unreviewed patches as
untrusted data. The local repair runner is not a sandbox.

| Threat | Current control | Residual risk / required acceptance |
|---|---|---|
| Prompt injection or arbitrary model actions | Fixed category prompt; strict action enum; no tools | Model advice may be wrong or correlated; independent gates remain mandatory |
| Credential exfiltration | Fixed hosted destinations; per-provider keys; no redirects; local path has no cloud credentials | Trusted DNS/TLS, host runtime, provider and daemon configuration; independent egress review |
| Local daemon forwarding | Fixed IPv4 loopback and explicit local consent | Loopback is not proof of offline inference; isolate daemon and disable cloud features |
| Untrusted gate script | Exact plan digest, explicit run consent, fresh temporary workspace, bounded wait | Script can access host resources, network or launch descendants; externally sandbox trusted code |
| Unsafe dependency update | Finite reviewed catalog, target policies and hash pins | Native resolver, artifact verification, vulnerability scan and target tests required |
| Forged release report | Canonical digest compared with independently reviewed digest; optional HMAC receipt | Shared-key holder can forge a receipt; no CI provenance or public signature |
| Stale evidence and ledger rewriting | Explicit checkpoint and revocation; receipt bound to expected subject commit and report digest | Same-scope replay is possible; trusted external checkpoint, key custody and current approval required |
| Workflow compromise | Read-only token, pinned action refs, fixed target commits, restricted PR branch | Actions/runtime and review process still trusted; review changes and independently validate runner |
| Unlicensed redistribution | No automatic package publication | Maintainer/legal licensing review remains pending |

## Operator-held receipt

The receipt authenticates a previously reviewed schema-2 HOLD report
under a symmetric HMAC-SHA-256 key, binding the repository, supplied
review commit, pinned source commit and expected report digest. The
commit and expected digest must come from separately reviewed evidence,
not from the untrusted packet alone. It does not check Git ancestry,
reexecute tests, authenticate GitHub, or establish truth of test claims.
The report's advisory fields are checked, but this is not a replacement
for full report schema validation or independent release acceptance.

Keep an independently generated random 32-byte key in a private directory
outside the repository. On POSIX the CLI rejects a key file not owned by
the operator or accessible by group/other; the directory must also be
trusted. Do not commit keys, pass them in command arguments, or use the
test fixture keys in production. Manage rotation, revocation and
retention separately. No operational key is provisioned by this PR.

Example (Linux, in a pre-existing trusted private directory; do not
overwrite an existing operational key):

    umask 077
    python -c 'import secrets; open("/private/tru.key","xb").write(secrets.token_bytes(32))'
    python release_receipt.py seal /private/report.json --key-file /private/tru.key --subject-commit REVIEWED_COMMIT --expected-report-sha256 REVIEWED_DIGEST > /private/receipt.json
    python release_receipt.py verify /private/report.json --receipt /private/receipt.json --key-file /private/tru.key --subject-commit REVIEWED_COMMIT --expected-report-sha256 REVIEWED_DIGEST

Replace both placeholders with independently verified full lowercase
hex digests. HMAC proves only possession of the same secret, not an
independent reviewer identity or nonrepudiation. Same-context replay
is allowed. Receipts are advisory and never authorize deployment.

## Outstanding release acceptance

- Fresh successful CI for exact review commit.
- Independent threat review, vulnerability assessment and external execution isolation.
- Separately authorized actual model compatibility tests (no credentials in CI).
- Native target-repository regression, dependency and scoped proof validation.
- License and redistribution review; explicit maintainer approval.

Until these are resolved, release disposition remains HOLD.


## TRU-17 optional Linux isolation backend

The legacy trusted-script runner remains available and is not a sandbox.
To require the separate backend, use `repair.py --allow-run
--require-isolation` with the existing source, plan and reviewed digest
arguments. Missing or rejected backend setup, nonmatching exit status
or timeout blocks later gates and withholds the patch; no fallback.
Schema 3 identifies the *requested* execution mode bubblewrap-required.
It does not independently attest that a trusted runtime enforced it.
Legacy schema-1 and schema-2 evidence remains valid under its own scope.

The fixed system executables are /usr/bin/bwrap, /usr/bin/prlimit and
/usr/bin/python3. The runner requires non-root Linux and checks that the
executables are root-owned, non-setuid/non-setgid, not group/other-writable,
and executable. The operator must verify system packages, runtime and
parent directory trust independently. The namespace request explicitly
requires user, network, PID, IPC and UTS separation, disables further
user namespaces, drops capabilities, creates a new session, and requests
termination with the parent. The source snapshot is read-only; no host
home, repository parent, or arbitrary host root is mounted. /usr and
available /lib and /lib64 are exposed read-only; they must not contain
sensitive host data or unsafe services. A small private /dev and /proc
are created. Environment is cleared except fixed PATH, HOME and TMPDIR.
A 16 MiB /tmp mount is requested and the sandbox root is remounted read-only.

prlimit sets 512 MiB address space, 10 CPU seconds, 1 MiB per file,
64 open files, NPROC 128 and no core dumps. Limits are per-process or
per-real-UID, not aggregate cgroup quotas. The existing 20-second
subprocess timeout remains. Actual termination/descendant containment
depends on a functioning trusted Bubblewrap PID namespace. External
cgroups, seccomp, patched kernel/runtime, monitored egress and an
isolated disposable machine remain required for hostile workloads.
The isolated system Python uses -I -B -S and only the gate directory
is explicitly added to its import path; no installed project packages
or native target environments are certified by this backend.

Run `python isolation.py --probe` to check distinct network/PID
namespace identities, read-only source, writable scratch and a subset
of resource limits. Exit 1 is unavailable or failed, never accepted.
CI reports this probe separately; a warning is not security acceptance.
The probe is not a comprehensive sandbox audit. Do not run untrusted
gate scripts solely on the basis of the probe or mocked unit tests.

Reference: https://manpages.debian.org/bookworm/bubblewrap/bwrap.1.en.html
