# v1.0 release candidate acceptance dossier (TRU-20)

Status: engineering review candidate only; release disposition HOLD.

## Historical baseline (not fresh TRU-20 evidence)

PR #2 was merged. GitHub compare reports no changed files between its
validated head bfbf06b3775aed8e5c758e181de4e1e10d947bb1 and main
65d04ec12495374a79572614496fec4020a3a27e (one merge commit ahead).
The historical GitHub Actions run
https://github.com/tltmgnt/TopoRepair-Universal/actions/runs/46525243418
completed successfully with the following scoped results:

| Job | Job ID | Result |
|---|---|---|
| Python 3.10 | 142224469370 | 109 complete / 100 pinned, zero skips |
| Python 3.12 | 142224469283 | 109 complete / 100 pinned, zero skips |
| Python 3.13 | 142224468754 | 109 complete / 100 pinned, zero skips |
| Sandbox acceptance | 142224469258 | Ubuntu 26.04, Bubblewrap 0.11.1, real probe and four-gate fixture passed |

The historical candidate archive SHA-256 matched across the three
offline jobs:
43bd59aacbdf8cbf178f96dfc46f6f40e73aab24e368f3ae150724b6fd1c5e2d.
This digest belongs to the historical PR head only. It is not a new
candidate archive digest or public signature. The source profiles for
HedgeOps and MathOS verified selected bytes, not native target suites.
The sandbox result is scoped to the benign fixture and tested runtime.

## Current engineering gate

TRU-20 adds acceptance.py and a required-in-workflow aggregate job
release-candidate-acceptance. For the trusted review branch, it waits
for both the complete offline-validation matrix and sandbox-acceptance
job, runs even when a dependency fails, and rejects every result other
than success for both groups. It checks out the exact subject commit
and records the GitHub run ID and attempt in a canonical hashed summary.
This is a summary of supplied CI conclusions, not independently
authenticated provenance; locally supplied values can be forged.
The hash is not a digital signature. It never grants execution or
publication authority. Repository branch protection is not modified.

The new offline profile requires 106 pinned tests across 13 suites and
24 source/test pins, plus nine separate release-runner tests (115 total
per Python environment). Six additional methods check all 16 job
conclusion combinations, exact group membership, types, scope and digest
binding. The aggregate utility is a release orchestration tool; the
ten-module runtime source candidate intentionally excludes it, tests,
workflows and other release tooling. Fresh exact-commit CI must be
reviewed before accepting the TRU-20 engineering gate.

## Open production acceptance requirements

| Gate | Required evidence | Status |
|---|---|---|
| Independent security review | Reviewer-approved scope and findings with resolution | Pending |
| Hostile-workload containment | Independently reviewed runtime, resource/egress isolation and abuse tests | Pending |
| Live provider compatibility | Separately consented model/version tests and data/billing review | Pending |
| Native target acceptance | HedgeOps native locks/regression/security; MathOS scoped proof evidence and review | Pending |
| Licensing and redistribution | Maintainer-confirmed rights and license terms for intended distribution | Pending |
| Maintainer release approval | Explicit authorization tied to reviewed commit and artifact | Pending |

No production key, live model request, tag, published release, deployment,
or approval is created by this change. Do not treat a green engineering
gate as independent certification. No automatic production release
transition exists. Any subsequent release decision requires fresh evidence
and explicit approval for the intended distribution and operating scope.
