# TRU-21 — Operational acceptance register

This register accompanies the engineering release candidate. It is not
independent security certification, legal clearance, or production approval.

## Verified historical engineering baseline

TRU-20 PR #3 head 3246a511413d82af032cb541ac2e3a4d06b94e52:
[CI run 46527700124](https://github.com/tltmgnt/TopoRepair-Universal/actions/runs/46527700124)
completed successfully, including all three Python jobs (115 complete and
106 pinned tests per runtime), the Ubuntu 26.04 sandbox fixture, and the
aggregate engineering gate. Historical aggregate summary SHA-256:
1bc3fdb41f80309d9c0e65d9ad4b98a8650dd90b7feae63606d34a499e0f0aaf.
That digest is tied to the historical review commit and run; it is not
fresh TRU-21 evidence or an independent signature.

## Native target validation

Read-only GitHub inspection confirmed both target main branches still
matched the onboarding reference commits before this change. The new
CI jobs check out those exact commits without persisting credentials,
and do not modify target repositories, activate their paused workflows,
regenerate dependency locks or approve changes.

| Target | Reviewed commit | New CI scope |
|---|---|---|
| HedgeOps | fe0b73efd7573fad9428341ebe4cac963cd5047c | Native wheel-only hash-locked development environment, pip check, native dependency policy and offline release suite on Python 3.10/3.12/3.13; Bandit and pip-audit on 3.12 |
| MathOS | 6fd704460f6db1f028ce65cf4e56aea6961910b3 | Nine native Python symbolic evidence tests on Python 3.12; SAT/RUP and GF(2) evidence, affine recognition, equivalence-chain replay, portable bundle rejection and agenda recovery |

HedgeOps uses its own committed requirements-dev.txt and requirements.txt
rather than TopoRepair's finite synthetic resolver. No missing wheel,
hash discrepancy, failed native policy or failed scan is bypassed.
The dependency audit queries external vulnerability data; it is not a
frozen or exhaustive security assessment. The native policy checker
expects an active .github/workflows directory, while the project's
historical workflows have been paused; any mismatch must be reported,
not repaired by fabricating files in the target checkout. Later steps
may be skipped after failure.

MathOS uses the actual test_open_research.py suite and three original
engine files checked against their Git blob IDs. No SDK installation is
required for this scoped suite. The README and OPEN_RESEARCH.md distinguish
Python certificate replay from the separate Lean proof contract.
Lean, Mathlib, full MathOS regression and independent mathematical
review are not covered by this job. No open-conjecture proof is claimed.

These jobs are additional operational checks, separate from the existing
two-group engineering summary. A failing native job fails the overall
workflow; the engineering summary can still pass. Consult exact-commit
job logs to distinguish these results. Native tests run on disposable
hosted runners with reduced environments, not the Bubblewrap backend.
No model/broker secrets are supplied; network access is not prohibited
on these jobs. No paid model requests are authorized.

## License inventory (not rights clearance)

At the reviewed commits, LICENSE in all three repositories was accessible
through GitHub, contained Apache License Version 2.0 text and shared Git
blob 261eeb9e9f8b2b4b0d119366dda99c6fd7d35c64. This confirms the file identity
and declared license text, not authorship, chain of title, patent clearance,
third-party notices, or the intended release's redistribution rights.
The current ten-module candidate ZIP excludes LICENSE and notices by
design; it must not be distributed as a production package in that form.
Review the required notices and include applicable license materials
before any authorized distribution.

## Independent review handoff

Complete the following privately with attributable reviewer evidence.
Do not commit production secrets, personal details or private audit reports.
No entries are approved by this document.

| Gate | Evidence to retain | Decision |
|---|---|---|
| Independent security | Scope, exact commit, reviewer, findings, remediation and retest | Pending |
| Hostile-workload containment | Aggregate limits, external network/filesystem policy, approved independent tests | Pending |
| Live model compatibility | Operator-selected models, region, data policy, consent and cost cap, sanitized result | Pending |
| Native target acceptance | Exact native job results plus missing native checks and target maintainer review | Pending |
| Licensing and redistribution | Approved rights inventory, license/notice bundle, permitted distribution scope | Pending |
| Maintainer release | Exact commit and artifact digest, explicit final decision | Pending |

A live smoke test must use a separately approved credential and cost
ceiling. The operator must choose provider/model and review the provider's
data policy. No live smoke testing, independent approval, license change,
publication, branch protection change or deployment is performed by
TRU-21. Release disposition remains HOLD.
