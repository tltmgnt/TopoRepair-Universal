# TopoRepair-Universal

Model-agnostic topological repair planning for AI models, agents and software systems.

## Version 0.1 — offline foundation

The Python standard-library core accepts a dependency graph and changed nodes,
computes downstream impact in topological order, classifies diagnostic evidence,
and normalizes model suggestions to six advisory actions. Cycles and unknown
prerequisites fail closed. A separate deterministic candidate function proposes
a single operator-supplied text replacement with source and candidate SHA-256
digests; it never writes to the source. Evidence does not authorize execution.

### Quick start (Python 3.10+ intended)

No dependency installation, network connection or API key is required.
From the repository root, save this as incident.json:

```json
{
  "graph": {"sdk": [], "client": ["sdk"], "tests": ["client"]},
  "changed": ["sdk"],
  "diagnostic": "Requires-Python >=3.11",
  "provider": "local",
  "response": {"action": "resolve-dependencies"}
}
```

```sh
python toporepair.py incident.json
python -m unittest discover -s tests -v
```

The output contains affected components, a deterministic recommendation,
a separate optional model suggestion, mandatory review categories, and
a canonical report digest. It always requires review.

### Provider profiles

| Profile | Expected offline response format |
|---|---|
| OpenAI | Responses completed assistant text |
| Anthropic | Messages assistant text |
| Google | Gemini single STOP candidate |
| xAI, Meta, DeepSeek, Mistral, Qwen, Hugging Face | Chat Completions-compatible response |
| Local / custom model | Direct JSON object |

These are fixture-level protocol profiles, not live connectors or a claim that
every model implements the given format. The chat profiles require an endpoint
that actually conforms to the specified contract. Model output is untrusted;
only an enumerated action is accepted. Reasoning streams, tools, multimodal
outputs, partial responses and other response shapes are not supported yet.
No model-generated command or patch is executed. Do not put secrets into
incident fixtures; reports omit diagnostic text but include supplied node names.

### Local validation

Seven unittest methods passed in a Python 3.13 environment, including
subtests covering all ten profiles. Full cross-version tests, real SDK
compatibility, secure dependency resolution, persistent evidence history
and independently verified patch validation remain future work.

### Roadmap

1. Expand the provider-neutral dependency graph and policy contracts.
2. Port isolated resolver, test gates and evidence ledger from the TDR
   architecture developed in Grok-HedgeOps-DTI.
3. Add explicit opt-in live provider adapters with independent contract tests.
4. Generate and validate repair patches in a disposable trusted environment.
5. Add reproducible release tests and human approval boundaries.

This is an offline MVP, not an autonomous production self-repair service.


## Version 0.2 — finite catalog dependency resolution (TRU-02)

Run `python resolver.py catalog.json` with a local, operator-reviewed JSON
catalog. This resolves exact stable numeric major.minor.patch versions and
explicit allowed-version sets. Each release declares its dependencies and
one supplied SHA-256 artifact digest per supported environment. For example:

```json
{
  "environments": ["py310", "py313"],
  "roots": {"sdk": ["3.57.0"]},
  "catalog": {
    "sdk": {
      "3.57.0": {
        "requires": {"shared": ["4.1.0", "4.2.9"]},
        "artifacts": {"py310": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "py313": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"}
      }
    },
    "shared": {
      "4.1.0": {
        "requires": {},
        "artifacts": {"py310": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc", "py313": "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd"}
      },
      "4.2.9": {
        "requires": {},
        "artifacts": {"py313": "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee"}
      }
    }
  }
}
```

These values are synthetic examples, not actual SDK metadata or artifact hashes.
The resolver selects shared 4.1.0 on py310 and 4.2.9 on py313. It intersects
all incoming version constraints, tries newer allowed versions first for
each alphabetically selected package, and backtracks on incompatibility.
This is deterministic, not a global optimization or minimal-change solver.
Dependency cycles are rejected; all requested environments must have
solutions before any report is emitted. The report contains dependency-first
ordering, exact selected versions, supplied digests, and request/report
SHA-256 fingerprints. Execution authorization is always false.

Limits: 12 environments, 40 packages, 128 releases per package, 10,000
candidate trials per environment, and 1 MiB CLI input. Search exhaustion
fails rather than claiming no solution. The catalog must be prepared from
trusted metadata. Environment labels and version constraints are explicit
inputs, not automatically interpreted Python markers or npm/PEP 440 ranges.
No registry queries, wheel downloads, actual artifact verification,
installation, lockfile generation for a package manager, vulnerability
audit or live model calls are performed. Native ecosystem adapters and
independent validation are still necessary.

Local validation: Python 3.13.5, 14 unittest methods passed (seven original
and seven new), covering environment-specific selection, transitive
constraint backtracking, missing coverage, invalid digests, cycles,
search budget and deterministic nonmutating output.

```sh
python -m unittest discover -s tests -v
```

The next stage is explicit opt-in model-provider adapters; the existing
offline response profiles are not yet live connectors.


## Version 0.3 — opt-in model-provider advisory adapters (TRU-03)

Four built-in HTTPS adapters implement narrow single-response text contracts.
The ten offline response profiles remain supported.

| Provider | Endpoint family | Credential environment variable |
|---|---|---|
| OpenAI | Responses | OPENAI_API_KEY |
| xAI | Chat Completions (legacy compatible models only) | XAI_API_KEY |
| Anthropic | Messages (API version 2026-10-21) | ANTHROPIC_API_KEY |
| Google | Gemini generateContent | GEMINI_API_KEY |

The caller must explicitly supply a compatible model ID and one of the six
enumerated diagnostic categories. By default no request is sent. Example:

```sh
# With the provider-specific credential already set in your environment:
python adapters.py openai YOUR_MODEL_ID resolve-dependencies --allow-live
```

This sends one potentially billable request, not a repair command. Only a
fixed prompt and diagnostic category are transmitted, not source files,
logs, repository data or credentials in the prompt. Authentication goes
only to the selected provider's fixed endpoint. No ambient proxy discovery,
redirects, retries, tools or background requests are used. The response
is limited to 256 KiB and requested output to 512 tokens; the socket
timeout is 30 seconds per blocking operation, not a hard total deadline.
Token limits are not a dollar spending cap. OpenAI store=false is not
a guarantee of zero retention. The operator must review provider pricing
and data policies before opt-in.

Only complete, single-text responses with an allowlisted advisory action
are accepted. Reasoning items, tool calls, partial outputs and other
unsupported response shapes are rejected by the existing parser. The
model's suggestion is never authorization, code, or a patch. The remaining
six profiles use offline normalization; live endpoint adapters for those
providers and model-specific compatibility checks are still pending.
The injectable transport is for trusted callers and mocked tests, not
untrusted plugins.

Provider API references consulted for request shapes:
- https://developers.openai.com/api/reference/resources/responses/methods/create
- https://docs.x.ai/developers/rest-api-reference/inference/chat-completions
- https://platform.claude.com/docs/en/api/messages/create
- https://platform.claude.com/docs/en/api/versioning
- https://ai.google.dev/api/generate-content

Local validation: Python 3.13.5, 22 unittest methods passed, including
eight new adapter tests. The transport was mocked; no real API calls,
credentials, provider billing, or workflow activation occurred. These
are contract fixtures, not verified live model compatibility. Actual
cross-version execution, provider smoke checks, and independent patch
validation remain outstanding.

```sh
python -m unittest discover -s tests -v
```


## Version 0.4 — controlled candidate repair (TRU-04)

The repair runner accepts a trusted source directory and an explicitly
approved local JSON plan. The plan has exactly five keys:

- `files`: mapping of relative source and gate-script paths to SHA-256
  digests of their original bytes (include every file needed by the gates).
- `target`: one of those paths, containing LF-terminated UTF-8 text.
- `old` and `new`: one unambiguous operator-reviewed literal replacement.
- `gates`: mapping of regression, security, independent-check to three
  distinct Python scripts in the manifest, none of which is the target.

Inspect the entire plan, including gate scripts. Compute its canonical
digest using the repository's strict JSON parser and canonical serializer:

```sh
python -c 'from pathlib import Path; from toporepair import strict_json, canonical, digest; print(digest(canonical(strict_json(Path("plan.json").read_bytes()))))'
python repair.py /path/to/trusted/source plan.json --approve-sha256 REVIEWED_PLAN_SHA256 --allow-run
```

The runner verifies all source fingerprints before staging. It first
requires the baseline regression script to return exit code 1, then
requires that same script to return 0 against the candidate. The security
and independent-check scripts must also return 0. Each runs in a fresh
temporary source snapshot, with an intentionally limited environment,
20-second subprocess timeout and no retained stdout/stderr. Unexpected
file-content changes or additional files in the staged tree fail the gate.
A failed gate blocks subsequent gates. Only a fully passing run emits a
unified diff, candidate hash and patch hash in its evidence JSON. The
original directory is not modified by the runner; the temporary workspaces
are discarded. The runner never applies a patch, commits, or pushes.

**Trust boundary:** a temporary directory and filtered environment are
not an operating-system sandbox. Use trusted gate scripts, trusted
source and a disposable, credential-free runner with external network
and filesystem isolation. Gate scripts execute Python and could access
resources available to that process; a timeout is not a guarantee that
all descendants are terminated. The gate names do not certify the
quality or independence of their implementation. Exit code 1 on the
baseline is a convention, not proof of the intended regression; the
operator must verify what each check actually tests. This runner does
not itself install dependencies or scan vulnerabilities. A successful
result remains a review candidate, not authorization to deploy.

Limits: up to 64 files, 1 MiB per file, 8 MiB staged contents, 1 MiB CLI
plan, simple relative paths and one literal edit. Symlink inputs and
changed source bytes are rejected. The patch can contain sensitive
source text, so keep evidence private. The plan digest binds the
reviewed bytes but is not a cryptographic identity signature.

Local validation on Python 3.13.5: all 30 unittest methods passed,
including eight new tests covering real subprocess execution against a
synthetic bug, baseline reproduction, approval, source integrity,
gate failures, unexpected mutations and timeout. No real provider
requests, production fixes or CI runs were performed in this cycle.

```sh
python -m unittest discover -s tests -v
```

Next: persistent evidence-aware repair history, including explicit
revocation and independent checkpoint verification.


## Version 0.5 — persistent evidence-aware repair history (TRU-05)

The local SQLite ledger accepts repair-run packets from repair.py and
advisory packets from the four built-in network adapters. It verifies
the canonical report digest, exact schema, advisory-only authorization
flag, ordered mandatory gate outcomes and successful candidate patch
digest before recording a minimized summary. It retains hashes and
gate states, not patch text, raw logs, prompts or model IDs. Model IDs
are hashed, not anonymized; predictable names can be guessed.

Store the database in a private directory outside the repository.
Start with a 64-zero checkpoint, and retain each returned head separately
in a trusted location before the next operation.

```sh
# Substitute an existing local repair or advisory evidence packet.
python history.py --ledger /private/history.sqlite --head $(printf '%064d' 0) record evidence.json
python history.py --ledger /private/history.sqlite --head HEAD_SHA256 verify
python history.py --ledger /private/history.sqlite --head HEAD_SHA256 revoke REPORT_SHA256 security-finding
```

Replace HEAD_SHA256 and REPORT_SHA256 with the actual retained checkpoint
and report digest. Verification lists records, including revoked records.
Every append is transactional and requires the exact prior checkpoint.
Duplicate report digests, repeated revocations, unknown revocations,
tampered evidence, inconsistent gate outcomes and stale checkpoints are
rejected. Revocation adds an event; it does not erase history. The chain
hash includes the prior hash and canonical event content.

**Limits:** this is a local unencrypted database with application-level
append semantics, not a signed or externally timestamped audit log.
A hash chain cannot prove authorship, truth of test claims, or detect
a complete rewrite if the independent checkpoint is also compromised.
Patch digest validation establishes content consistency, not patch safety.
The operator must keep the original evidence separately; the ledger
does not retain its contents. Duplicate reports with identical canonical
content are rejected even if they arose from separate runs. The current
schema records repair and four built-in advisory packet types, not the
offline topology or resolver reports. Historical evidence and revocation
are advisory only and do not automatically control the repair runner.
Every new candidate requires fresh validation. No network calls are
made by the ledger.

Local validation: Python 3.13.5, 38 unittest methods passed, including
eight new history tests for persistence, privacy, gate integrity, tamper
detection, stale checkpoints, duplicate prevention, revocation and
provider advisory minimization.

```sh
python -m unittest discover -s tests -v
```

Next: cross-model collaborative verification with disagreement handling
and independent evidence requirements, without treating model consensus
as proof of correctness.


## Version 0.6 — cross-model collaborative verification (TRU-06)

The offline panel evaluates two to ten distinct, explicitly declared provider
profiles against the same local incident. The request contains exactly:

- `incident`: graph, changed and diagnostic as in the original topology input,
  without provider or response fields.
- `providers`: a list of distinct names from the ten offline profiles.
- `submissions`: a mapping from provider name to an envelope containing
  `incident_sha256` and `response`. Missing entries are permitted but cannot
  produce consensus. The context digest is computed as
  `digest(canonical(incident))` using toporepair.py.

Responses use the existing strict proposal formats. Each accepted response
contributes one unweighted vote for an enumerated advisory action. Missing,
malformed, stale-context and unexpected submissions cannot produce complete
alignment. Only a unanimous complete panel matching the deterministic
classifier is labeled aligned-review-required. A unanimous panel conflicting
with the classifier or a split panel is disagreement-review-required;
a missing or rejected vote produces incomplete-review-required.
All outcomes require fresh regression, security and independent review.
The deterministic classifier is a heuristic, not a correctness oracle.

```sh
python collaboration.py panel.json > panel-evidence.json
python collaboration.py panel.json --verify panel-evidence.json
python -m unittest discover -s tests -v
```

Replay recomputes the full report and compares canonical JSON (including
exact Boolean versus numeric types), not merely a supplied checksum.
Reports include the context and request hashes, accepted response hashes,
profile labels, normalized actions and vote counts, but no raw logs or
response content. Keep the original request privately for replay. Both CLI
inputs are capped at 1 MiB each.

No network, paid APIs, automatic model orchestration, code generation or
repair execution occurs in this panel. Provider labels and context binding
are operator-supplied claims, not authenticated model identities, signatures,
or proof of independent reasoning. Identical or correlated models may
agree incorrectly. No quorum or agreement is a mathematical proof or
authorization. The panel packet is not yet an accepted history ledger
record type; retain it separately. No previous validation gate is waived.

Local validation: Python 3.13.5, 46 unittest methods passed in 9.486 seconds,
including eight new panel tests covering all ten synthetic profiles,
unanimous conflict with the deterministic classifier, majority disagreement,
missing/stale votes, malformed/tool responses, duplicate/unknown profiles,
rehashed type substitutions and deterministic nonmutating replay.

Next: mathematical integrity and security assurance, with stricter schemas
and independently replayable evidence across the existing components.


## Version 0.7 — mathematical integrity and security hardening (TRU-07)

The canonical serializer now accepts only JSON-native types, string keys,
finite numbers, UTF-8 encodable strings, and bounded nesting (64 levels).
The parser rejects duplicate keys, overflow to infinity, invalid Unicode
and non-UTF-8 input. Boolean, integer and floating-point JSON encodings
remain distinct during evidence comparison. This is the project's own
deterministic serialization, not a claim of RFC 8785 conformance.
Literal repairs reject overlapping matches as well as disjoint duplicate
matches. No change is applied by this check.

Ledger replay now revalidates the exact stored summary schemas and gate
sequences for all record kinds. Cross-model panels can be recorded only
after recomputing the full panel from its original request and comparing
the complete packet. The retained summary contains only the evidence,
incident and request hashes and the review status. Revocation and
external checkpoint requirements apply to these records too.

```sh
python history.py --ledger /private/history.sqlite --head HEAD_SHA256 record-panel panel.json panel-evidence.json
python -m unittest discover -s tests -v
```

Local verification: Python 3.13.5, 54 unittest methods passed in 8.265
seconds (eight additional integrity tests). A finite independent
reachability calculation was compared against the topological engine
for 64 graphs with forward edges on four ordered vertices, each with
16 changed-node subsets (1,024 cases). Each case also checks unique
affected nodes and dependency-first ordering. This exhaustive finite
test does not establish correctness for arbitrary graphs or constitute
a formal mathematical proof.

Other new tests cover exponent overflow, malformed Unicode, non-JSON
Python types, bounded depth, overlapping edits, panel ledger round-trip
and revocation, rehashed Boolean substitution, and malformed rehashed
stored summaries. Replay establishes internal consistency, not the
authenticity of the original model responses or the truth of external
test claims. The ledger still requires an independently trusted
checkpoint; the strict schema is not a defense against a coordinated
rewrite of both a valid ledger and its checkpoint.

No live model calls, production changes, package installations or
vulnerability scans were performed. The temporary repair runner still
requires trusted gate scripts and external isolation. Next: release
validation with exact source fingerprints and explicit remaining gates.


## Version 0.8 — enterprise release validation (TRU-08)

The manual release runner pins all 13 core source and test files at
commit 28cd6b5cca91c5f998803d416a4becaf2df8bdf2 by Git blob ID.
Each local file was checked against the corresponding GitHub blob before
running the tests. The runner stages only the allowlisted files in a fresh
temporary directory, records SHA-256 content fingerprints, and uses an
isolated-mode Python subprocess with a reduced environment. Each of seven
required suites must have its exact expected count, with no failures,
errors, skips, expected failures or unexpected successes.

```sh
python -B release_check.py > /private/release-evidence.json
python -B -m unittest discover -s tests -p test_release_check.py -v
python -B -m unittest discover -s tests -q
```

The pinned release profile ran 54/54 tests on Linux Python 3.13.5
with zero skips. A second fresh run reproduced the JSON byte-for-byte.
Canonical report SHA-256:
`fcbdcf30b601756b204fd380f9dc774902f420ac35a6f59e7cc6f0993a749827`.

Six separate release-runner tests passed, covering exact suite counts,
missing source, altered content, symlinks, worker failures and skipped
or otherwise incomplete tests. The complete local suite then passed
60/60 tests in 8.264 seconds. Counts are cumulative distinct test
methods, not a sum of repeated runs. The runner and its tests are
trusted separately from the pinned 13-file profile.

### v1.0 acceptance disposition: HOLD

| Gate | Evidence |
|---|---|
| Pinned core and test source identity | 13/13 verified |
| Pinned offline release tests | 54/54, zero skips |
| Reproducible report | Byte-identical repeat |
| Release-runner and combined regression | 6/6 and 60/60 |
| Python 3.10 and 3.12 | Not executed |
| Live provider compatibility | Not executed |
| Independent security review and vulnerability assessment | Pending |
| External filesystem/network isolation | Pending |
| Full repository checkout and CI | Pending |
| License/redistribution and release approval | Pending |

GitHub DNS resolution failed from the local runner; no complete clone
was available. The scoped local files were verified via the GitHub
connector. No packages were installed, live APIs called, CI workflows
activated, or production deployment performed. There is no v1.0 tag or
release approval.

This is a reproducible pinned-source test runner, not an OS security
sandbox or a general mathematical certificate. The test runner and
its source pins require deliberate review when the code changes.
The release evidence reports HOLD and execution_authorized=false,
even when all scoped tests pass. A release report hash is not an
authenticated signature or independent audit. Before release, complete
the outstanding checks in a trusted environment and obtain explicit
maintainer approval. No automatic release, merge or deployment.


## Version 0.9 — production hardening checkpoint (TRU-09)

Two defects in the candidate pipeline were corrected. A generic interpreter
failure (exit 1, including uncaught exceptions) previously counted as
baseline reproduction. The regression script must now deliberately return
exit code 42 only when it observes the specific expected defect, and zero
when the defect is absent. Other exit codes block the patch. Update trusted
gate scripts before using the new runner. This convention still depends on
the gate script's correctness; it is not proof of the defect.

The repair report schema is now 2. The ledger validates exit 42 for new
schema-2 baseline reports and stores repair_schema=2 in their summaries.
Legacy schema-1 evidence remains readable under its original semantics,
without upgrading its assurance. All records still require fresh validation.
Provider and panel report schemas are unchanged.

The unified diff now splits text on LF only; Unicode line separators no
longer create erroneous diff line counts. A regression fixture verified
both git apply --check and actual application against a disposable local
copy, with exact resulting bytes.

### Fresh offline acceptance

- Hardened profile source commit: 2afca6f353eb01b8d05d3c82adc3100906969808.
- Four additional regression methods passed.
- Pinned release check: 58 tests across eight suites, 14 source/test pins,
  zero skipped.
- Combined suite: 64/64 passed on Linux Python 3.13.5 in 12.517 seconds.
- Canonical release report SHA-256:
  3b5b59d81efae223cddc3753b0e68f455d6a562a185793b7b6ddc0f823586fd4.

```sh
python -B release_check.py
python -B -m unittest discover -s tests -q
```

The current runner still lacks Python 3.10 and 3.12; GitHub DNS resolution
still fails. No package installs, live model calls, external security audit,
network isolation certification or CI activation occurred. Full clone,
provider compatibility, licensing and independent release approval remain
open. The scoped validation outcome remains HOLD, not a v1.0 release.


## TRU-10 — controlled repository onboarding

The read-only onboarding utility binds selected source files to reviewed
Git blob IDs and produces a deterministic report with SHA-256 fingerprints
and a native-policy checklist. The report always retains HOLD and
execution_authorized=false. It neither executes target code nor installs
packages, invokes providers, modifies locks, creates branches in target
repositories or deploys changes.

| Profile | Reference commit | Scope |
|---|---|---|
| hedgeops | fe0b73efd7573fad9428341ebe4cac963cd5047c | Four dependency manifests/compiler/policy files |
| mathos | 6fd704460f6db1f028ce65cf4e56aea6961910b3 | README and requirements.txt |

HedgeOps declares openai>=3.42.1,<4 and requires reviewed universal
hash locks generated with uv 0.13.5, wheel-only installs, Linux Python
3.10/3.12/3.13 and native dependency/security validation. MathOS declares
openai>=1.68.0,<3; its scoped proof evidence and mathematical assurance
must be reviewed independently. These profiles deliberately do not impose
one SDK version across both projects.

With independently obtained trusted local source directories at the
reference snapshots, run:

```sh
python -B onboard.py hedgeops /path/to/Grok-HedgeOps-DTI
python -B onboard.py mathos /path/to/MathOS
python -B -m unittest discover -s tests -p test_onboard.py -v
```

The utility refuses missing, changed, oversized and symlinked selected
files. It reads only the pinned file list; extra files are not inspected.
The reference commit is a documented origin of those pins, not a
verification of the checkout's actual Git HEAD, whole tree or provenance.
Use a trusted quiescent directory; file checks are not a filesystem
sandbox or race-resistant protection from a hostile concurrent writer.
Update profiles only after reviewing changed native policies and pins.
All listed gates remain pending, even when selected bytes match.

Validation for TRU-10: seven focused unittest methods ran successfully
on Python 3.13.5, using a local single-file fixture and the original
profile definitions for policy assertions. The onboarding module and
test Git blob IDs match the executed local copies. The six profile
pins and their reference commits were obtained from GitHub. No full
target checkout or end-to-end onboarding run was available; direct
GitHub cloning still fails due to DNS. The earlier release_check.py
profile remains pinned to TRU-09; it does not certify this new module.
The combined suite, external security review, Python matrix and live
provider checks were not rerun in this cycle. No changes were made to
HedgeOps or MathOS. No CI workflow was activated or release published.


## TRU-11 — integrated release and repository evidence

The release profile now includes onboard.py and its seven tests in the
pinned source slice at commit 156b9db39ce0f23541984f1aaecfdbcc47a35107.
The required profile is 16 files and 65 test methods across nine suites.
The release runner's own nine tests are separate (74 total test methods
in the repository). These are expected counts, not a new full-suite
passing result.

Run on a trusted complete checkout:

```sh
python -B release_check.py
python -B release_check.py --hedgeops /path/to/Grok-HedgeOps-DTI --mathos /path/to/MathOS
python -B -m unittest discover -s tests -v
```

Both target directories must be supplied together, or neither. The staged
worker runs the pinned test suites, then optionally inspects the selected
source slices using the pinned onboarding module. The parent checks exact
suite counts, the presence of both target reports, profile labels, advisory
status and report digests. It rejects mismatches; a missing checkout
produces no acceptance report. With neither target, target_scope is
explicitly "not run". The schema-2 release report retains HOLD and
execution_authorized=false. Target evidence covers selected source bytes,
not the whole Git tree, native target tests or proof certification.
The trusted worker is not independently authenticated by a report hash.
The runner remains outside its own pin set and is not an OS sandbox.

### Fresh evidence for this cycle

- GitHub connector verified all 16 release-profile file blob IDs at the
  reference commit.
- Both target main commits remain equal to the TRU-10 reference commits;
  all six selected source blob IDs match.
- Locally reconstructed exact copies of release_check.py,
  tests/test_release_check.py, onboard.py and tests/test_onboard.py were
  checked with git hash-object against their GitHub blob IDs.
- Python 3.13.5: 16/16 focused tests passed (nine runner tests, seven
  onboarding tests); zero skips. These include mocked worker results,
  real temporary-file checks and pair-policy tests. This is not an
  execution of the full 65-test pinned profile.
- Invoking release_check.py on the incomplete local source slice exited
  1 and emitted no acceptance report, as required.
- The complete 74-method suite, combined target invocation on full
  checkouts and cross-version runtime matrix were not executed. Direct
  GitHub cloning failed due to DNS; Python 3.10 and 3.12 were unavailable.
  No new full release digest is claimed.

Release remains HOLD. No changes to the target repositories, real
provider calls, installations, workflow activation or deployment were
performed. The next priority is running the complete profile on an
external trusted runner, not adding more unchecked features.


## TRU-13 — expanded provider interoperability and transport hardening

TRU-12 completed its external Linux Python 3.10, 3.12 and 3.13 matrix
(run 46502046946), with 74 complete and 65 pinned tests per environment.
PR #1 was subsequently merged. TRU-13 is developed on a new review branch.

Three additional opt-in chat-completion adapters extend the four existing
adapters. These are narrow text-response contracts, not certified model
compatibility:

| Provider | HTTPS destination | Credential |
|---|---|---|
| DeepSeek | api.deepseek.com/chat/completions | DEEPSEEK_API_KEY |
| Mistral | api.mistral.ai/v1/chat/completions | MISTRAL_API_KEY |
| Qwen | dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions | DASHSCOPE_INTL_API_KEY |

Qwen is restricted to the documented legacy Singapore shared endpoint.
Use only a key authorized for that region and review data residency,
provider availability and retention before opting in. Alibaba recommends
migration to workspace-specific domains, which are not supported here.
Meta, Hugging Face and local profiles remain offline-only. Model-specific
reasoning or non-text response variants may be rejected. The transport now
also rejects nonallowlisted host/path combinations before connecting.

References:
- https://api-docs.deepseek.com/api/create-chat-completion/
- https://docs.mistral.ai/api/endpoint/chat
- https://www.alibabacloud.com/help/en/model-studio/compatibility-of-openai-with-dashscope
- https://www.alibabacloud.com/help/en/model-studio/error-code-start

All requests remain one-shot, explicitly opt-in, advisory-only and limited
to a fixed prompt plus diagnostic category. Credentials are selected by
provider. No live API calls, secrets, package installs, or deployment are
needed for the offline tests. The three additional test methods cover
endpoint/credential isolation, preconnection rejection, and ledger
compatibility; the existing round-trip test now exercises all seven
providers. The new profile expects 68 pinned and 77 total methods across
the existing Python matrix. Consult the new PR's CI logs for actual results.
Live smoke tests require separately approved credentials and spending,
and independent security review and production approval remain pending.
Release disposition remains HOLD.


## TRU-14 — controlled hosted and local model gateway

The hosted adapter registry now has eight HTTPS routes; a separate,
explicitly enabled local Ollama adapter adds a ninth request path.
All ten offline response profiles are preserved.

- Hugging Face Inference Providers: fixed HTTPS endpoint
  `router.huggingface.co/v1/chat/completions`, with the `HF_TOKEN`
  credential. Supply a reviewed model identifier of the form
  `organization/model:provider`. This gateway currently accepts
  the explicit provider suffixes `together`, `novita` and
  `deepinfra`; automatic, fastest and cheapest selection are refused.
  This restricts the routing request, not the upstream service's
  behavior. Verify current model availability, routing and data policies
  before use. Meta Llama models may be used through this route if
  available; there is no separate Meta-hosted API adapter.
- Local Ollama: fixed HTTP loopback address `127.0.0.1:11434`,
  path `/v1/chat/completions`, separate `--allow-local` consent.
  No cloud credential is read or transmitted. The operator must
  independently verify the daemon, installed model and local-only
  configuration. A loopback connection does not establish that the
  daemon cannot forward requests to a remote service; disable cloud
  features and enforce outbound isolation if offline operation is required.
- Both paths accept only the existing diagnostic-category prompt and
  strictly parsed advisory responses. Responses remain limited to
  256 KiB, redirects and retries are disabled, and execution authorization
  remains false. Persistent evidence stores a model hash rather than
  the full model ID.

Example operator-approved requests (potentially billable for hosted
inference; not executed in this development cycle):

```sh
python adapters.py huggingface 'organization/model:together' resolve-dependencies --allow-live
python adapters.py local 'llama:8b' resolve-dependencies --allow-local
```

The hosted model identifier above is a placeholder, not a claim that
a particular model is currently served. Local examples require an
already provisioned, trusted Ollama service.

Contract references:
- https://huggingface.co/docs/inference-providers/tasks/chat-completion
- https://huggingface.co/docs/inference-providers/providers
- https://docs.ollama.com/api/openai-compatibility
- https://docs.ollama.com/api/authentication

TRU-13 GitHub Actions run 46506347347 concluded successfully.
TRU-14 adds five regression methods and expands the expected pinned
profile to 73 tests and the complete suite to 82 tests per Python
environment. See PR #2 for actual CI results. No model requests,
credentials, deployment, or direct Meta API compatibility testing
were performed. Independent security assessment, actual live
compatibility and production approval remain pending. Release
disposition: HOLD.


## TRU-15 — security assurance and authenticated evidence receipts

See [Security assurance and release trust boundaries](SECURITY_ASSURANCE.md)
for the engineering threat review and residual risks. A new offline
release_receipt.py utility can create and verify a domain-separated
HMAC-SHA-256 receipt for a separately reviewed release report. It requires
an explicit full review commit, an independently reviewed report digest,
and a private operator-held 32-byte key. It does not generate production
keys, sign on behalf of independent reviewers, attest GitHub provenance,
establish freshness, or authorize release.

Seven new regression methods exercise wrong keys, forged tags, rehashed
reports, cross-commit reuse, Boolean/numeric substitutions, scope and key
validation, and private key file handling. The pinned profile now
requires 80 tests across ten suites and 18 pinned files; the full
regression gate requires 89 tests. Actual results are recorded by
the GitHub Actions workflow. Fixture keys are not operational credentials.

TRU-14 CI run 46507310377 passed on all three Python environments.
Independent audit, external isolation, live provider compatibility, native
target validation and licensing/maintainer acceptance remain outstanding.
No production secrets or model requests are used by this cycle.
Release disposition remains HOLD.


## TRU-16 — supply chain assurance and reproducible source candidates

The new supply_chain.py utility produces a deterministic uncompressed ZIP
containing exactly nine selected Python source modules plus MANIFEST.json.
The manifest records the reviewed commit identifier supplied by the operator,
per-file byte counts and SHA-256 digests, and static direct-import roots
classified as local or Python standard library. Unreviewed third-party
direct imports, relative imports, oversized files and symlinked input
files are rejected. This inventory is not a complete SBOM, transitive or
dynamic import analysis, vulnerability assessment, or package license audit.

ZIP members have fixed order, timestamps, and permissions. Verification
requires a separately trusted expected archive SHA-256 and expected commit,
checks the member list and size/encoding limits, and reconstructs the
archive exactly from its selected source bytes. No extraction or execution
is involved. The claimed commit is not independently proven by the
archive; CI supplies its checked-out Git HEAD. A digest obtained from the
same untrusted download is not a trust anchor. The build command refuses
an existing output and outputs inside the source directory.

Example in a trusted checkout (replace EXPECTED_SHA256 with a separately
reviewed digest for an actual verification):

```sh
out="$(mktemp -d)"
commit="$(git rev-parse HEAD)"
python supply_chain.py build "$out/candidate.zip" --commit "$commit"
python supply_chain.py verify "$out/candidate.zip" --commit "$commit" --expected-sha256 EXPECTED_SHA256
```

The archive intentionally excludes tests, release runners, workflows,
credentials, data and unrelated files. It is a scoped source candidate,
not an installable or licensed distribution. No package publication,
release tag, third-party dependency installation or target deployment is
authorized. The manifest always reports HOLD and false execution and
publication authorization. License/redistribution review remains pending.

The updated Python matrix constructs two independent ZIP candidates,
compares their bytes, and verifies the archive against the current
checked-out commit and computed SHA-256. This tests local reproducibility,
not independently authenticated provenance. No artifact is uploaded or
published by the workflow. Eight new regression methods cover malformed
archives, duplicate/extra/traversal names, wrong commit/digest, forged
manifest, unreviewed imports, size limits and symlink rejection.
The new pinned profile contains 20 files and 88 required tests;
the complete suite requires 97 tests per environment. Consult CI for
actual results. TRU-15 run 46521013502 was successful. Live model
validation, native target acceptance, external isolation, independent
security assessment and licensing/maintainer approval remain outstanding.


## TRU-17 — required runtime isolation mode

The opt-in Linux isolation backend runs approved gate scripts through
a fixed system Bubblewrap/prlimit/Python runtime. It requests separate
user, PID, network, IPC and UTS namespaces, read-only source and
runtime mounts, private bounded scratch space, reduced environment
and per-process resource limits. No root execution or host fallback
is permitted in this mode.

```sh
python isolation.py --probe
python repair.py /path/to/source plan.json --approve-sha256 REVIEWED_PLAN_SHA256 --allow-run --require-isolation
```

The probe must succeed on the intended unprivileged Linux runtime
before operational use; it is not an independent security audit.
The system Python is not the selected CI Python matrix interpreter.
The schema-3 repair report and minimized ledger record retain the
requested isolation mode. Schema-1/2 records and the legacy trusted
host execution mode remain distinct. External cgroup, filesystem,
network and kernel assurance remain required; see SECURITY_ASSURANCE.md.

Seven additional regression methods test command restrictions,
backend unavailability, timeout/nonmatching exits, no host fallback,
and evidence schema handling. Most enforcement tests use mocked
backend execution. The updated profile requires 95 pinned and 104
complete regression tests per environment, with 22 source/test pins.
The candidate archive now includes ten source modules. CI attempts a
separate actual runtime capability probe without installing system
packages or weakening namespace restrictions. Its warning path is
not a passed isolation acceptance gate. Bubblewrap was unavailable
in the local environment. Consult CI logs for actual test and probe
results. No production secrets, live requests, deployment or release
approval occurred. Release disposition remains HOLD.


## TRU-18 — mandatory sandbox infrastructure acceptance

TRU-17's offline CI (run 46523027335) passed 104 tests per runtime,
but all three actual Bubblewrap capability probes returned false. Those
logs did not identify the root cause. The probe now reports one of
runtime-missing, runtime-rejected, backend-or-probe-nonzero, probe-timeout,
probe-error or passed, without exposing raw host errors. A nonzero
backend/probe result does not identify a specific kernel or package fault.

A separate mandatory sandbox-acceptance job in release-validation.yml
provisions Bubblewrap from the Ubuntu 24.04 package repository on a
disposable hosted VM, records installed package versions, and uses the
unprivileged system Python. Ubuntu 24.04 was selected for its supported
Bubblewrap options; no kernel security settings or AppArmor profiles
are disabled or relaxed. No arbitrary user-provided scripts, production
credentials or live model requests are used. Package versions are
recorded rather than immutable; this does not certify the supply chain
of the host runtime. Package installation is confined to this CI VM.

The new job requires the actual namespace/resource/source-read-only probe
and a real four-gate repair on an intentionally benign synthetic bug.
It verifies baseline exit 42, candidate regression, security and
independent-check success, unchanged original source bytes and schema-3
ledger compatibility. It fails if either the probe or fixture fails.
The original offline matrix retains its informational probe, separately
from mandatory sandbox acceptance. Required checks in repository branch
protection have not been configured by this change.

Three additional regression methods cover diagnostic outcomes; 98 pinned
and 107 complete methods are required per Python environment.
Consult the exact-commit CI jobs for actual results. If the mandatory
job fails, do not use the backend operationally or weaken host policy
to force a pass. A separately provisioned, reviewed Linux runtime may
be necessary. No comprehensive hostile-workload containment, aggregate
cgroup quotas, independent security audit or production acceptance is
claimed. Release disposition remains HOLD.


## TRU-19 — sandbox acceptance diagnostics and runner migration

TRU-18 run 46523889684: all three offline regression jobs succeeded
(107 complete / 98 pinned tests per environment). The dedicated
sandbox-acceptance job installed Bubblewrap 0.9.0-1ubuntu0.3
successfully on Ubuntu 24.04, but the capability probe returned
backend-or-probe-nonzero; the actual repair fixture was skipped.
The exact setup failure was not identified. Ubuntu's AppArmor user
namespace policy is a plausible explanation, not a confirmed diagnosis.

The dedicated acceptance job now explicitly selects the supported
Ubuntu 26.04 hosted VM image. It still installs the distribution
Bubblewrap package, records its version, and requires the real probe
and four-gate fixture. It reports selected namespace-related sysctl
values read-only when available; no sysctl writes, AppArmor profile
changes, privilege elevation of gate scripts or fallback execution
are introduced. The ordinary Python 3.10/3.12/3.13 offline matrix
remains on Ubuntu 24.04.

The fixed benign probe now checks six namespace identities (network,
PID, user, mount, IPC and UTS), all six configured resource limits,
source-write rejection, scratch writes, absence of the hosted runner
home and effective capabilities. Distinct exit codes 81 through 86
classify these control-check failures, while other nonzero exits remain
generic. These codes are diagnostic hints, not authenticated proof
of isolation or exhaustive coverage. Two extra offline tests verify
the diagnostic mapping and compile the fixed probe source. The new
required profile is 100 pinned tests and 109 complete tests.

References:
- https://docs.github.com/en/actions/reference/runners/github-hosted-runners
- https://manpages.ubuntu.com/manpages/noble/man1/bwrap.1.html
- https://lists.ubuntu.com/archives/noble-changes/2024-September/041745.html

CI results must be checked at the exact review commit. A failed
dedicated acceptance job remains a blocker; the correct remediation
may be separately provisioned and independently reviewed infrastructure.
A successful scoped fixture would not establish hostile-code containment,
aggregate cgroup limits, native target validation, live model
interoperability, or independent production certification. The branch
protection policy is unchanged. Release disposition remains HOLD.


## TRU-20 — consolidated release candidate acceptance

PR #2 was merged after successful TRU-19 validation (run 46525243418).
See [v1.0 release candidate acceptance dossier](RELEASE_CANDIDATE.md)
for exact historical job references, verified scope and remaining gates.
TRU-20 continues on a new review branch from the merged main tree.

The acceptance.py release orchestration utility records the exact
subject commit, run ID, attempt and both required CI job group results.
The new aggregate workflow job fails unless the complete offline matrix
and actual sandbox acceptance succeed. The 106 pinned and 115 complete
test counts are required per runtime, with six new regression methods.
The summary is advisory: it is not authenticated provenance or independent
approval. All production acceptance requirements remain pending and
publication and execution authorization are false. See exact-commit CI
for actual results. No release tag, publication, deployment or live
model requests are made; release disposition remains HOLD.


## TRU-21 — native operational acceptance

The [operational acceptance register](OPERATIONAL_ACCEPTANCE.md) records
the successful TRU-20 baseline, target-native test scopes, license file
identities, and independent review requirements. Additional CI jobs
attempt the original HedgeOps locked dependency, native policy,
regression and security checks and MathOS's nine-test symbolic evidence
replay suite on exact reviewed commits. These jobs are distinct from
the existing aggregate engineering gate; their failures fail the
overall workflow. No target repositories or their workflow settings
are changed. No new TopoRepair test methods are added; 115 complete /
106 pinned tests remain required per runtime. Consult fresh exact-commit
logs for actual native results. License text identity is not rights
clearance, and the source-only candidate archive omits licensing
materials. Production release remains HOLD.


## TRU-22 — native validation diagnostics and license-aware candidate

TRU-21 run 46528933411 passed all five engineering jobs and the nine
native MathOS symbolic evidence tests. The three HedgeOps jobs failed:
Python 3.10 at a hash-mode CacheControl extra requirement; Python
3.12/3.13 at the missing active workflows directory in the native
policy checker. See [the operational register](OPERATIONAL_ACCEPTANCE.md)
for exact job IDs, remediation requirements and limitations.

Independent native checks now report separately after successful
locked installation, without bypassing any failure. The schema-2
source candidate includes the pinned Apache-2.0 LICENSE bytes alongside
ten source modules. Missing/modified license bytes and unreviewed
NOTICE paths are rejected. The new profile requires 108 pinned and
117 complete tests per runtime, with 25 pinned files. This is not
full license clearance or an upstream fix. No target repository
modifications, publication, paid API requests or deployment occur;
release disposition remains HOLD.


## TRU-23 — cross-repository bug resolution candidate

See [the operational register](OPERATIONAL_ACCEPTANCE.md) and
[HedgeOps draft PR #116](https://github.com/tltmgnt/Grok-HedgeOps-DTI/pull/116).
The candidate corrects active/paused workflow lookup while preserving
the existing safety assertions, and retains the CacheControl filecache
extra with all original hash entries. TopoRepair now validates the
exact draft candidate separately from its original onboarding pins.
Compiler reproduction and remaining Bandit findings are unresolved;
no security exceptions or workflow reactivation are introduced.
Core counts remain 117 complete and 108 pinned. Review fresh CI
before accepting any native correction. Release disposition HOLD.
