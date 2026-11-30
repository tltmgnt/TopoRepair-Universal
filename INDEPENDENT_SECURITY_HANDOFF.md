# TRU-29 — Independent security review handoff

Status: **OPEN — independent review not performed. Release disposition HOLD.**

## Exact evidence subject (historical TRU-28)

- TopoRepair: 86ec785848efcce8fa510616d381328fa7ded105
- HedgeOps candidate: cbbd305dd263843170d6f1ba903c354ef475113b
- MathOS baseline: 6fd704460f6db1f028ce65cf4e56aea6961910b3
- MathOS workbench source-trust fixture: 65f3925ea9c98acc8b54774c72d4300766ffdbf3
- [CI run 46535155504](https://github.com/tltmgnt/TopoRepair-Universal/actions/runs/46535155504), attempt 1, completed failure.
- [Engineering packet](evidence/tru-28/engineering.json), SHA-256 of canonical report: bfae3703c9092fa02e3b4c0629efea3a31ba14c765ba1fe5a420f3c4de49acc5.
- [Operational packet](evidence/tru-28/operational.json), SHA-256 of canonical report: 51266dc75def33bc0c4202b01dba6bf83876f715b8ca2aaa324853abf13c7d85.
- Reproduced schema-2 source candidate archive SHA-256: 2ace7753200a11e907afbd11ea2ab3e08a5a5cb0deb68dde8740dcb9e17014a3 (same across all three offline jobs; archive not published).

The two JSON packets preserve the exact report objects and digests
observed in the historical job logs. Their canonical digests were
independently recomputed during preparation. These are unsigned
historical copies, not attestations, proof of reviewer identity or
fresh evidence for the TRU-29 commit. A documentation change changes
the subject commit and therefore the candidate archive digest.

## Observed CI results

| Job | Job ID | Observed result |
|---|---:|---|
| Offline Python 3.10 | 142259267472 | 133 complete / 124 pinned tests; success |
| Offline Python 3.12 | 142259267327 | 133 complete / 124 pinned tests; success |
| Offline Python 3.13 | 142259266994 | 133 complete / 124 pinned tests; success |
| Sandbox acceptance | 142259267463 | Real probe and four-gate fixture passed |
| HedgeOps Python 3.10 | 142259267564 | 686 passed, 46 skipped; success |
| HedgeOps Python 3.12 | 142259267459 | 686 passed, 46 skipped; Bandit failed; pip-audit no known vulnerabilities |
| HedgeOps Python 3.13 | 142259267429 | 686 passed, 46 skipped; success |
| Native MathOS | 142259267441 | Nine scoped Python symbolic tests passed |
| Native compiler | 142259267511 | Exact uv 0.13.5 wheel and lock check succeeded |
| Source trust | 142259267355 | 38 pins, ten unified-runner and six source-trust tests passed |
| Native containment | 142259267436 | Nineteen tests and both direct review operations passed |
| Engineering aggregation | 142259472020 | Passed |
| Operational aggregation | 142259581482 | Blocked; process exit 1, job failure |

All job logs are accessible under the historical run link. The
operational job now actually fails when the report is blocked, unlike
TRU-27's erroneous successful job conclusion. The two failures are
the native static scan and its downstream operational gate, not two
independent runtime failures. Native skips are not included in the
pass count; the full skip inventory still needs review.

## Open findings and review questions

Both findings in job 142259267459 are Bandit B102, medium severity,
high confidence. The original source and scanner policy are unchanged.
Fingerprint verification establishes selected byte identity, not code
safety, origin authenticity or suitability for executing untrusted
inputs.

| Finding | Exact location | Tested mitigations | Required independent decision |
|---|---|---|---|
| SEC-01 | HedgeOps tools/commercial_pilot.py:55:8 | Exact SHA-256 before compile/exec; fixed synthetic build/replay inside separate Bubblewrap session | Verify complete dependency/import boundary, operator-approved source trust, rejection of modified inputs and inability of supported launcher to fall back; assess remaining direct host entrypoints |
| SEC-02 | HedgeOps tools/tga_workbench.py:74:12 | All seven native source pins verified before compilation, private module namespace without checkout search path; isolated source-trust, HTTP and preset replay | Verify import and module lifecycle, shadow package rejection, failure cleanup, actual server startup and external access policy; review unsupported direct invocation |

Exact finding source:
- https://github.com/tltmgnt/Grok-HedgeOps-DTI/blob/cbbd305dd263843170d6f1ba903c354ef475113b/tools/commercial_pilot.py#L55
- https://github.com/tltmgnt/Grok-HedgeOps-DTI/blob/cbbd305dd263843170d6f1ba903c354ef475113b/tools/tga_workbench.py#L74

Neither finding is resolved, waived or designated a false positive.
The previous B324 finding is absent in the observed scan after
independent SHA-256 checks were added to the unified runner. No
vulnerability scan establishes absence of all vulnerabilities.

## Reviewer scope and acceptance criteria

Review the exact historical sources first, then any proposed
remediation and its fresh evidence. The reviewer should be independent
of the implementation and authorized by the maintainer. Retain
attributable reviewer identity, scope, dates, findings, evidence and
decision privately, outside public logs. Do not commit credentials,
personal data or confidential audit reports.

1. Inspect the exact loaders, runtime/import dependencies, source
   manifests, generated gate programs and CI orchestration. Confirm
   read-only token scope and immutable action/target references.
2. Inspect the supported isolation backend and runner configuration:
   non-root trusted executables, namespaces, mounts, dropped
   capabilities, sanitized environment, timeouts and limits. Independently
   test allowed behavior and denial cases on a disposable approved host.
   Examine aggregate CPU/memory/process quotas, descendant termination,
   system-directory exposure, kernel/runtime trust, filesystem races,
   and egress restrictions. Per-process rlimits are not aggregate cgroups.
3. Verify that any intended deployment actually restricts access to the
   reviewed launcher; the two original host loaders remain callable.
   No production service or universal enforcement exists. Do not
   infer production server acceptance from the isolated HTTP tests
   (which inject pinned native modules) or from the direct preset
   replay (which omits the Git startup guard).
4. Review both B102 findings individually. Require a reviewed correction
   or explicit independently authorized disposition with residual-risk
   limits and exact scope. A scanner suppression, replacement spelling
   of exec, or green fixture alone is not remediation. No such disposition
   is granted here.
5. Examine the 46 native skips per runtime, identify which capabilities
   remain outside the validated profile, review MathOS proof scope and
   repeat relevant tests. Lean/kernel verification is not established.
6. Verify fresh exact-commit operational results, actual process exit
   codes, independent evidence integrity, licensing/notice completeness,
   authorized live-provider compatibility, and explicit maintainer
   release approval. Do not enable paid APIs or trading as part of
   this synthetic review. Keep the release blocked until applicable
   requirements are met.

## Reproduction and evidence integrity

On an approved disposable Ubuntu 26.04 host, inspect the historical
workflow and use the exact checked-out source revisions above. The
two direct review operations and the nineteen native tests are invoked
by the historical native-execution-containment job. See
[native_containment.py at the reviewed revision](https://github.com/tltmgnt/TopoRepair-Universal/blob/86ec785848efcce8fa510616d381328fa7ded105/native_containment.py)
for the fixed roster and explicit consent requirement. Never run
unreviewed scripts on a credentialed or production host.

For the copied JSON files, recompute SHA-256 of the report encoded
as UTF-8 canonical JSON (sorted keys, separators comma and colon,
nonfinite numbers rejected) and compare against the corresponding
digest retrieved independently from the exact job log. A match
demonstrates report content consistency only. The reports' commit,
run ID, attempt, actual job conclusions and verdict must also match
the external source. The existing operator-held receipt utility
has a different report schema and is not an independent signature
for these packets.

## Review decision register

| Requirement | Decision |
|---|---|
| SEC-01 independent disposition | Pending |
| SEC-02 independent disposition | Pending |
| Hostile-workload containment and actual deployment boundary | Pending |
| Native target and mathematical review | Pending |
| Live provider compatibility | Pending |
| Licensing and redistribution | Pending |
| Maintainer release approval | Pending |

Reviewer: unassigned. Independent approval: not obtained.
Execution and publication authorization: false. Release disposition HOLD.

TRU-29 is an evidence preservation and handoff cycle, not an additional
feature cycle. No runtime source, workflow, tests, scanner rules or
target repository changes are introduced. Core required counts remain
133 complete / 124 pinned. Fresh CI for the documentation/evidence
commit is separate from the preserved historical results.
