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
