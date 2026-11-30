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
