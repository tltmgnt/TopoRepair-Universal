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


## TRU-22 — native failure resolution and distribution materials

Historical run 46528933411 at 94fcc2f915cc340dc506684a128079abaa37be8d
completed with a failed overall workflow. All five TopoRepair engineering
jobs passed, as did the actual nine-method MathOS symbolic replay.
The three HedgeOps native jobs failed:

| Runtime | Job ID | Observed blocker |
|---|---|---|
| Python 3.10 | 142237513957 | pip 23.0.1 rejected CacheControl[filecache]>=0.13.0, requested by pip-audit==2.10.1, under --require-hashes |
| Python 3.12 | 142237513924 | Locked install and pip check succeeded; native policy checker raised FileNotFoundError for .github/workflows |
| Python 3.13 | 142237513342 | Same missing workflow-directory failure after successful install |

The reviewed development lock contains cachecontrol==0.14.4, with
conditional filelock pins and a msgpack pin. The log establishes
a hash-mode resolution failure for the requested extra, not the exact
resolver root cause. Do not disable hash checking, invent hashes,
or silently upgrade pip. The next upstream correction should reproduce
the failure with the native compiler and installer, review the extras
and Python markers, regenerate both locks together if necessary, and
rerun the full wheel-only matrix. An installer compatibility change
also requires explicit toolchain review. No lockfile correction is
claimed in this cycle.

The policy checker assumes an active .github/workflows directory.
A reviewed upstream correction should distinguish an intentionally
paused workflow tree from an accidentally absent tree, retain immutable
action-pin checks against the appropriate files, and add tests for
active, paused, missing and invalid configurations. Do not create a
fake empty workflow directory or reactivate paused workflows merely to
obtain a pass. No upstream patch has been applied.

In TopoRepair's workflow, native dependency policy, offline regression,
Bandit and pip-audit now execute independently after a successful locked
installation (and unless cancelled). The scanners retain their Python
3.12 scope. Every failing check still fails its job and the workflow;
there is no continue-on-error, lock modification, or relaxed gate.
This improves failure evidence rather than resolving either upstream
defect. MathOS is still a scoped Python replay, not Lean certification.

## TRU-22 — source candidate license inclusion

The schema-2 candidate contains the ten runtime Python modules, the
exact reviewed LICENSE file (Git blob
261eeb9e9f8b2b4b0d119366dda99c6fd7d35c64), and MANIFEST.json.
The license is included in per-file byte counts and SHA-256 digests;
the static Python import inventory excludes it. The manifest records
Apache-2.0 as the declared license and rights_review_required=true.
Missing or changed license bytes are rejected. The build rejects
NOTICE, NOTICE.txt or NOTICE.md if present until a reviewed inclusion
policy exists; those three paths were absent at the inspected baseline.
Other notice locations, rights inventory and redistribution conditions
still require human review. No assertion of comprehensive license
compliance is made. Prior schema-1 archives are historical and no longer
accepted by the current verifier. No artifact is uploaded or published.

The pinned profile now requires 108 tests and 25 files including LICENSE.
The complete suite requires 117 tests per runtime. Two new regression
methods cover missing/modified licenses and unreviewed notice materials.
Consult fresh exact-commit CI for actual results. Native target approval,
independent security review, live provider validation and release rights
remain pending; release disposition HOLD.


## TRU-23 — cross-repository repair candidate

TRU-22 run 46529490208 completed: all five core engineering jobs and
the nine MathOS native symbolic tests passed. HedgeOps Python 3.10
again failed the hash-mode CacheControl extra install. On 3.12 and
3.13 the independent regression steps each reported 674 passed,
five failed and 46 skipped; all five failures reference paused
workflow definitions. The 3.12 native policy check also failed on
the absent active workflow directory. Bandit reported two B102
dynamic-execution findings in tools/commercial_pilot.py and
tools/tga_workbench.py, and one B324 SHA-1 finding in
tools/unified_verification.py. pip-audit reported no known
vulnerabilities at that time; this is not an exhaustive security audit.

The separate HedgeOps draft
[PR #116](https://github.com/tltmgnt/Grok-HedgeOps-DTI/pull/116)
contains a nine-commit candidate at
7f8b2ce1542ddb324564bd10d747f9bf390d6c10. The changes introduce a
read-only workflow layout resolver used by the native checker and
the three affected test modules, with four new regression methods.
The resolver rejects missing definitions, duplicate active/paused
names and symlinks. Existing workflow assertions remain in force.
No active or paused workflow YAML file changed. No schedules or
broker operations were enabled.

The development lock candidate changes only cachecontrol==0.14.4
to cachecontrol[filecache]==0.14.4; all 869 existing hash entries
and all other version/marker lines remain unchanged. The compiler
retains extras for the development lock, using --no-strip-extras
(https://docs.astral.sh/uv/pip/compatibility/). This is a targeted
test candidate, not a regenerated lock: compiler reproduction with
uv 0.13.5, review of any resulting changes and the full installation
matrix remain required. The production lock is unchanged.

The TopoRepair native HedgeOps job now checks out that exact candidate
commit, verifies the two lock blob IDs and policy checker blob ID,
and confirms the workflows remain paused before running the existing
wheel-only hash-checked install, policy, native regression and
security steps. The original main source-slice onboarding pins
remain unchanged and are distinct from candidate validation.
No security scanner finding is suppressed or declared resolved.
The core test counts remain 117 complete and 108 pinned.
Native test skips must be reviewed separately; a green pytest exit
does not certify skipped capabilities. Both draft PRs require
review; neither main branch is changed by this cycle. No live
API calls, production deployment, release approval or license
clearance. Release disposition remains HOLD.


### First candidate replay and corrective follow-up

Run 46530330927 demonstrated successful hash-locked installation and
native dependency-policy checks on all three Python runtimes. Native
pytest collection failed because its existing importlib-based policy
test loads the checker outside its normal package context; the first
candidate imported its new helper incorrectly in that context.
HedgeOps PR #116 now includes a corrective import change at
adff76e8ccdd80601145155274b1efc76a45cafc. The TRU workflow is repinned
to that exact commit and checker blob. Full regression results for
the corrected candidate require fresh CI. The original three Bandit
findings remain unresolved; no suppression was added. Lock compiler
reproduction remains pending. The initial twelve commits were
followed by this corrective upstream commit and two TRU commits.


## TRU-24 — regression closure and native security evidence

Run [46530540166](https://github.com/tltmgnt/TopoRepair-Universal/actions/runs/46530540166)
at TopoRepair commit 3ed64e5c3defa09016c20d08aaa7ea64f70a7b15 validated
HedgeOps draft commit adff76e8ccdd80601145155274b1efc76a45cafc.
All three Python runtimes successfully installed the wheel-only hashed
development lock and passed native policy and regression checks: 683
passed and 46 skipped per runtime. The five TopoRepair engineering jobs
and nine scoped MathOS native tests also passed. Python 3.12 pip-audit
reported no known vulnerabilities; its Bandit scan failed with the
original two B102 findings and one B324 finding. The overall workflow
failed. These are observed results, not independent production approval.

The two dynamic-execution findings occur in deliberately SHA-256-pinned
source loaders. The original workbench's standard import path admitted
an ignored shadow package (documented in HedgeOps Cycle 15); merely
replacing or hiding exec without preserving verified-byte execution
could reintroduce that defect. No scanner exemptions are added.
Both findings remain subject to independent source-trust and isolation
review. The third finding is SHA-1 Git blob identity used as the staging
trust check in the historical unified runner. Its recorded post-read
SHA-256 values are not yet separately pinned. Do not relabel SHA-1
as nonsecurity usage until the independent SHA-256 check is enforced.

Two dedicated CI jobs now supplement the native acceptance checks:

- native-hedgeops-compiler installs the pinned uv 0.13.5 Linux x86-64
  wheel using PyPI's published SHA-256
  fa8d26e08e34c29c0c4e820cf3181757086d547240b4f4d31ff1d8bd810ca946,
  in an isolated virtual environment, and runs the native lock compiler
  in --check mode. Existing lock files must remain unchanged. No
  generated lock is applied automatically. Package metadata and index
  state can change, and a failed replay is an outstanding blocker.
- native-hedgeops-source-trust checks the exact candidate, historical
  workbench revision 65f3925ea9c98acc8b54774c72d4300766ffdbf3 and
  MathOS baseline 6fd704460f6db1f028ce65cf4e56aea6961910b3.
  It derives SHA-256 pins after checking the existing Git identities,
  verifies the historical local patch hash and applies that patch
  only to the disposable CI checkout to derive the two candidate pins.
  It then requires the six native source-trust regression methods
  with no skips. The generated inventory is review input, not a
  replacement for authenticated source provenance or a fix until
  the checks are integrated into the historical runner.

No native source changes, scanner suppressions, target workflow
reactivation, paid API calls or deployment are performed in this
preparation step. Core counts remain 117/108; new jobs are separate
mandatory-in-workflow checks. Release disposition remains HOLD.


## TRU-25 — cryptographic source integrity

TRU-24 run 46531542130 completed with successful compiler reproduction
(job 142246498956) and native source-trust replay (job 142246498921).
The exact uv 0.13.5 wheel installed, the native --check command passed
without changes to the committed locks, and six source-trust tests
passed without skips. All prior core and native regression checks
passed; the overall workflow still failed on the three Bandit findings.

The HedgeOps draft PR #116 now contains commit
96463432780d124b76f6520cb1019edb6a574784. Its unified_verification.py
enforces 38 separately recorded SHA-256 content fingerprints from
the successful TRU-24 source inventory in addition to the historical
Git blob identifiers. The old SHA-1 digest is now explicitly used
for Git object identity only; a matching SHA-1 without the expected
SHA-256 cannot pass. The inventory covers the exact historical
HedgeOps and MathOS baseline and local mathematical patch sources.
It does not authenticate authorship or independent reviewer identity.
Staging also rejects symlinked source paths within the checkout.
The source must still be a trusted, stable filesystem; this is not
a hostile-filesystem sandbox. Three new regression methods test
exact pin coverage, missing pins and simulated Git-identity collisions,
and inside-checkout symlink rejection.

The native source-trust CI now verifies the strong pins against real
checkouts, exercises actual staging of the HedgeOps and MathOS
baseline plus the locally patched MathOS profile, and requires ten
unified runner tests and six existing workbench source-trust tests
without skips. No mathematical patch is applied upstream. The native
matrix and compiler job are repinned to the exact new HedgeOps draft.
No dependency bytes or workflow definitions change in HedgeOps.
The two intentional pinned-source dynamic execution findings remain
open; no Bandit exemptions, severity changes, or alternative execution
mechanisms intended to hide findings are introduced. Fresh static scan
results must confirm whether B324 is resolved. Full independent security
review, live provider validation, rights review and release approval
remain pending. TopoRepair core counts remain 117 complete / 108 pinned.
No production release or deployment is authorized; HOLD.


### First TRU-25 replay and test correction

Run 46532345102 at TopoRepair 7c63d59b103c715651558c6f04008ad7aa24a01f
verified all 38 strong pins and successfully staged the actual baseline
and locally patched candidate (job 142249393360). The static scan
(job 142249393306) reported only the two original B102 findings;
B324 was absent and pip-audit reported no known vulnerabilities.
The full native suite and separate adversarial suite could not collect
a new test file because of a syntax error introduced in its generation.
HedgeOps commit cbbd305dd263843170d6f1ba903c354ef475113b repairs the test
source without changing runtime source or expected assertions. The
workflow has been repinned. Require fresh regression and source-trust
results before considering those gates closed. Compiler, core and
sandbox jobs in the first run succeeded. Release HOLD.


## TRU-26 — verified native execution containment

TRU-25 run 46532592674 at fcbc28bc8d454992dda6d2fa01129b611ea4bde6
passed the 38-pin staging checks, ten unified runner tests, six
workbench source-trust tests, compiler reproduction, all five engineering
jobs and the nine native MathOS replay tests. The Python 3.12 native
regression reported 686 passed and 46 skipped. The remaining failing
job reported two B102 findings and no B324 finding; pip-audit reported
no known vulnerabilities. The unmodified dynamic loaders are still
deliberately in scope for security review.

TRU-26 adds native_containment.py, a fixed-scope review utility.
It checks all fourteen selected source/test byte fingerprints from
TRU-24 before execution. Each profile receives a fresh temporary
staging tree and its own required Bubblewrap session using the existing
isolation backend; no fallback or arbitrary gate scripts. The five
commercial pilot tests and six workbench source-trust tests must all
pass without skips, with MATHOS_CHECKOUT bound to the staged source.
The workbench tests construct a disposable Git fixture inside scratch;
no original checkout or customer data is mounted. The helper requires
explicit --allow-run and a successful runtime capability probe.
No server is started, no provider is called, and the output is
advisory HOLD evidence. This is not enforcement of isolation for
ordinary direct invocations of the original loaders.

A new mandatory-in-workflow native-execution-containment job uses
Ubuntu 26.04 and the exact HedgeOps draft cbbd305dd263843170d6f1ba903c354ef475113b
and MathOS baseline 6fd704460f6db1f028ce65cf4e56aea6961910b3.
It provisions the distribution Bubblewrap package, verifies checkout
identities and requires both isolated suites. Six new offline methods
cover consent, pin verification before execution, symlinks, exact stage
membership, separate sessions and fail-closed behavior. Core counts
become 123 complete / 114 pinned and 27 pinned files; the orchestration
utility is not part of the ten-module runtime archive. The aggregate
engineering summary retains its original two-group scope; the new
job can separately fail the overall workflow. No branch protection
change, scan suppression, loader rewrite or independent security
exception is made. Consult fresh exact-commit results. Hostile workload
containment, direct loader operational enforcement, B102 review,
licensing, live model compatibility and maintainer approval remain
outstanding. Release disposition remains HOLD.


## TRU-27 — native containment validation and operational gate

TRU-26 [run 46533311523](https://github.com/tltmgnt/TopoRepair-Universal/actions/runs/46533311523)
completed at 41d96e91199065542798d58fa67dc75bf7907c4b with eleven of
twelve jobs successful. The real native-execution-containment job
142252711879 passed both the five-test commercial pilot and six-test
workbench source-trust profiles under Bubblewrap 0.11.1-1ubuntu0.3.
All core, compiler, source-trust and MathOS jobs succeeded. The
HedgeOps 3.12 job 142252712135 reported 686 passed and 46 skipped,
two B102 findings and no known vulnerabilities from pip-audit.
It failed the static scan; the engineering-only summary passed.
This scoped execution evidence is not independent security approval.

TRU-27 adds a third exact native containment profile for the eight
existing workbench loopback HTTP tests. Sixteen distinct source,
test and HTML files are pinned across the three separate stages
(5, 9 and 10 members respectively, excluding generated gate scripts).
The existing trusted test harness starts a temporary loopback server
inside the isolated network namespace, using pinned native modules
in its staged import path. It checks HTTP framing, origin/host
validation, malformed inputs, resource limits, replay, deadlines
and recovery. It does not certify the production server startup
loader or an external network service. All nineteen native tests
must pass without skips in their designated isolated sessions;
the original two profiles and runtime probe remain mandatory.

The new operational-acceptance job waits for all eight prerequisite
job groups: offline-validation, sandbox-acceptance,
release-candidate-acceptance, native-hedgeops-candidate,
native-mathos, native-hedgeops-compiler, native-hedgeops-source-trust,
and native-execution-containment. It fails if any group is failed,
cancelled, skipped or missing; it cannot turn a failing scan green.
The existing schema-1 engineering summary remains backward compatible.
The new schema-2 operational summary records exact commit, run and
attempt, group conclusions and blocked group names, and a canonical
SHA-256 digest. It remains supplied CI evidence, not authenticated
provenance. Even an all-green summary never authorizes execution,
publication or release. Four added regression methods exercise all
eight groups, invalid rosters, separate engineering/operational
results and persistent HOLD. The core profile now requires 127
complete / 118 pinned tests, with 27 pinned files.

No upstream source, scanner policy, workflow activation, branch
protection or distribution rights are modified. The two B102
findings are still unresolved, and direct native loader invocations
remain outside mandatory containment. Independent review of the
dynamic execution design and enforcement for direct operational
use remain prerequisites. No live provider calls or deployments.
Release disposition HOLD. Inspect fresh exact-commit CI results.


## TRU-28 — direct review boundary and process-level gate correction

TRU-27 run [46534294733](https://github.com/tltmgnt/TopoRepair-Universal/actions/runs/46534294733)
at 30091119b40d855a9f5736b221b52b6e48926ccf completed with all
three isolated native profiles (5+6+8 = 19 tests) passing in job
142256198754. The native HedgeOps 3.12 job 142256198506 still failed
on two B102 findings despite 686 passed and 46 skipped native tests
and no known vulnerabilities reported by pip-audit. Critically, the
operational-acceptance job 142256511092 printed operational_gate=blocked
but was marked success: the Python -c wrapper discarded main's return
code. The overall workflow still failed because of the static scan.
That historical aggregate job's green status must not be relied on.
The same exit-code flaw affected the engineering wrapper.

TRU-28 corrects both acceptance wrappers to raise SystemExit(main())
and applies the same explicit convention to other imported CLI wrappers.
Two subprocess-level regression methods exercise the real invocation
for success, failure, cancellation, skipped and missing groups,
checking both the JSON verdict and the operating-system exit status.
The required operational job must now fail while the native scan fails.

The supported native_containment.py CLI additionally accepts exactly
two fixed synthetic review operations via --operation with --allow-run:
pilot-replay (original commercial pilot CLI build/replay, four pinned
files) and workbench-presets (original verified-byte loader and seven
preset analysis/replays, eight pinned files). It checks all selected
bytes before a successful isolation probe, stages only those files,
and executes each operation in a fresh required Bubblewrap session.
No arbitrary script, model, caller-supplied CLI parameters, credentials,
or environment are forwarded; no host fallback. Only advisory status
and source fingerprints are returned. The commercial report is held
inside sandbox scratch and not exported. The workbench direct review
uses the verified-source loader, not the server entrypoint or Git
clean-tree startup guard; it does not expose a service. Four new
offline methods cover the fixed rosters, explicit consent, rejection
of unsupported operations, probe/child failure and exact staging.
CI requires both real operations in addition to the original 19 tests.

Core required counts are 133 complete / 124 pinned tests, 27 pinned
files. Existing target source pins and target repositories are
unchanged; this is mandatory isolation within the new supported
review entrypoint, not universal enforcement over legacy direct
calls. The two B102 findings remain open and no scan exceptions
are added. Independent security review and an operator-controlled
deployment boundary excluding unsupported direct execution remain
necessary before production use. No live API requests, trading,
publication, branch protection change or deployment. Release HOLD.


## TRU-29 — execution boundary validation and independent security handoff

TRU-28 run 46535155504 at 86ec785848efcce8fa510616d381328fa7ded105
completed with 11 successful jobs and two failed jobs. The 133 complete
and 124 pinned core tests passed in each runtime. All 19 native
containment tests and both direct review operations passed in job
142259267436. Native HedgeOps regression reported 686 passed and
46 skipped per runtime. Two medium-severity/high-confidence B102
findings remain in job 142259267459, with no B324 finding. The
engineering gate passed and the operational job 142259581482
correctly reported blocked and exited 1; this confirms the TRU-28
false-success correction. The failed native scan remains the blocker.

The [independent security handoff](INDEPENDENT_SECURITY_HANDOFF.md)
identifies exact historical revisions, job IDs, individual findings,
observed mitigations, limitations, required independent review and
maintainer decisions. The exact logged engineering and operational
report objects are preserved at evidence/tru-28/engineering.json and
evidence/tru-28/operational.json. Their canonical SHA-256 digests
were separately recomputed and match the logged values. These unsigned
copies are historical evidence, not current-commit attestation,
independent review or release authority.

No new runtime behavior, scanner exemptions, target modifications
or workflow changes were introduced. This cycle intentionally stops
additional feature development at the independent-review boundary.
A qualified independent reviewer is still unassigned. Release
disposition remains HOLD; no live provider calls or deployment.

### Native loader repair candidate

The native jobs now validate HedgeOps commit
`1f224c3ec816aca6b7b405cc122e87d286a5b4de`. The commercial pilot and TGA
workbench compare the selected checkout against their source fingerprints
and import their shipped implementations. The containment profiles stage
the same pinned implementations. The static scan and operational aggregate
retain their original failure conditions. Independent security review
and production approval remain open.
