# Aegis Workbench operating guide

This guide preserves the detailed commands, implementation boundaries and qualification references from the previous repository landing page. For a concise introduction, see the [homepage](../README.md). Development-history statements below refer to their recorded candidate and do not establish acceptance of later revisions.

A modular local workbench for preserving evidence, understanding files and work, and running explicit automations. This is a single Git monorepo. The four module trees are ordinary tracked directories, with their original histories retained as ancestors.

| Module | Owns | Runnable now |
| --- | --- | --- |
| AegisArchive | Capture, WARC/CDX, provenance, text extraction, local model/retrieval primitives | Existing application; composition fixes keep capture state outside immutable code and make isolated MCP startup coherent |
| Aegis Knowledge | Selected files, email/calendar tranches, citations, graph context and organisation proposals | Bounded file inventory, missing-file reviews, EML/Graph imports, offline exported-page import and synthetic protocol helpers (live providers deferred), transactional FTS5, optional real embeddings, observed calendar windows, review-only proposals |
| Aegis Motion | Task/event evidence, elapsed/active/wait/unknown time, event-model exports | Revisioned recording, reviewed semantic steps and typed objects, ActivityWatch file/selected loopback import, XES/OCEL 2.0, reviewed sequence comparison and descriptive reports; source-bound Mailweft and type-count Rust4PM adapters |
| Aegis Forge | Portable tools, coding-agent invocation and action execution | Provider discovery, hash-verified ZIP preparation, explicit command/agent plans, durable non-replay receipts |

This is a working local foundation. External providers are deferred. The optional macOS Study app records selected windows and timestamps participant-led studies. Offline ICS recurrence, continuous desktop monitoring, automated UI/browser workflows, native no-admin acceptance, large-corpus semantic/generative GraphRAG, native mining/conformance and causal validation remain explicit provider/acceptance gates. See [delivery status](../conductor/plan.md) and [architecture](../docs/ARCHITECTURE.md).

## Start

Use the repo-local Python 3.15.2 interpreter. The launchers use an existing interpreter without downloading one or requesting elevated rights.

```sh
python -I -B workbench.py verify
python -I -B workbench.py --data-root /private/aegis-data doctor
python -I -B workbench.py --data-root /private/aegis-data run knowledge -- --collection demo import-graph-page modules/aegis-knowledge/examples/calendar-page.json
python -I -B workbench.py --data-root /private/aegis-data run knowledge -- --collection demo propose
python -I -B workbench.py --data-root /private/aegis-data run motion -- analyse modules/aegis-motion/fixtures/synthetic.json --run-id demo-motion
python -I -B workbench.py --data-root /private/aegis-data run archive -- --no-browser
```

The example Graph page is synthetic and does not contact Microsoft. Motion refuses to overwrite an existing run ID. For Archive, the parent maps the suite data root to its `aegisarchive/` child directory. Other modules use their own named directories beneath the suite root.

In a source checkout, `START_LINUX.sh` selects `.venv/bin/python`. For an exported application, set `AEGIS_PYTHON` to a qualified interpreter outside the application. On Windows, the launcher also accepts a prepared `../runtime/python/python.exe` beside the application. Keep application and runtime directories together when relocating them. The capability doctor reports the interpreter in use and checks the source inventory.

See the [Archive command-line guide](../modules/aegisarchive/docs/CLI.md) and the [macOS Study command-line guide](../modules/aegis-motion/optional/study/README.md#command-line-interface).

## Portable coding and automation

```sh
python -I -B workbench.py run forge -- agent --workspace /selected/project --executable /approved/codex --prompt "Explain this project" --output /private/agent-plan.json
python -I -B workbench.py --data-root /private/aegis-data run forge -- run /private/agent-plan.json
python -I -B workbench.py --data-root /private/aegis-data run forge -- run /private/agent-plan.json --execute --expect-plan REVIEWED_PLAN_SHA256
```

Forge fixes Codex's workspace sandbox and non-escalating approval flags. Ordinary commands retain the caller's permissions. Use the pinned Playwright, Robot Framework/RPA.Windows or pywinauto providers for browser/desktop workflows after native qualification. They are not silently installed or run. Local coding can use a permitted remote provider; completely offline coding additionally requires a qualified local inference engine and suitable model. Archive's small retrieval models are not automatically qualified coding models.

### R6: reviewed development and automation

Forge now creates reviewed exact-commit detached Git workspaces, offline locked
uv dependency plans and hash-bound existing browser/UI provider scripts. It also
orders 1–20 pre-reviewed plans without adding a scheduler. Failed, ambiguous or
changed steps hold downstream execution; successful receipts are reused rather
than replayed. See [Forge](../modules/aegis-forge/README.md) for the complete
command examples and limitations.

```sh
python -I -B workbench.py --data-root /private/aegis-data run forge -- receipt-motion REVIEWED_PLAN_SHA256 > /private/attempt.json
python -I -B workbench.py --data-root /private/aegis-data run motion -- analyse /private/attempt.json --run-id reviewed-attempt
```

This models an actual terminal subprocess attempt, not completion of the business
task. Monotonic duration and UTC bounds are retained separately. No human active
time is inferred. Legacy untimed and ambiguous receipts cannot become completed
Motion attempts. Forge validates its own receipt structure before Knowledge import;
selected summaries retain the canonical receipt SHA-256 and available timing.
The parent checks Forge ledger health read-only and never recreates a damaged or
empty existing ledger. A recorded unsuccessful operation needs review, not repair.

Local checks exercised Git 2.47.3, uv 0.10.0 and a synthetic Playwright Python
1.57.0 / Chromium 144.0.7559.96 browser task as a non-root Linux user with the
Chromium sandbox requested. These are not qualification of the separately pinned
provider releases, native Windows policy, actual coding agents or real websites.

## Shared evidence and search

Explicitly select one or more collections and/or a saved Archive catalogue under the suite's `aegisarchive/` data directory. Each scope retains its own ranking and source citations. Archive is queried through its read-only policy-aware `SearchIndex`, never copied into a stale common cache. No unselected collection is enumerated or searched.

```sh
python -I -B workbench.py --data-root /private/aegis-data search "review" --collection demo --collection project
python -I -B workbench.py --data-root /private/aegis-data search "reference" --archive-catalogue /private/aegis-data/aegisarchive/catalogue.sqlite
```

Motion's normal command emits a completion receipt to stdout; keep that selected JSON outside application source. `index-evidence --motion-receipt` checks all four original run file hashes and imports only observational summaries into an explicitly selected Knowledge collection. Forge's `--forge-plan-id` reads the selected operation's actual receipt from its local read-only ledger; no command, prompt or stdout is imported or executed. When present, a reviewed Motion sequence comparison contributes only aggregate counts and source/reference hashes. These are operator-selected local evidence snapshots, not signed attestations. Motion snapshots remain historical evidence; withdraw them explicitly if needed. No source changes are inferred or performed.

```sh
python -I -B workbench.py --data-root /private/aegis-data index-evidence --collection demo --observed-at 2026-01-01T00:00:00Z --motion-receipt /private/run-receipt.json
python -I -B workbench.py --data-root /private/aegis-data index-evidence --collection demo --observed-at 2026-01-01T00:00:00Z --forge-plan-id REVIEWED_PLAN_SHA256
```

## Maintenance and agent workflows

```sh
python -I -B workbench.py --data-root /private/aegis-data maintain
python -B -m unittest discover -s tests -v
```

Maintenance reports integrity, capability, collection and Motion session health. It does not alter personal sources or reset operation receipts. The default is read-only; `maintain --repair-derived` explicitly reconstructs inconsistent Knowledge FTS5 indexes only after authoritative health checks. It never resets a source database or provider cursor. Three repository skills cover maintaining the suite, understanding selected tranches, and evidence-based process improvement. They reuse the same CLI contracts, source revisions and acceptance evidence. The scheduled CI workflow reports drift; it cannot auto-merge repairs or mutate user data.

## Repository and distribution workflow

For a hosted source checkout, a normal clone of the canonical `edithatogo/aegisworkbench` repository (formerly `edithatogo/aegisarchive`) suffices after the migration is integrated. No sibling repositories or submodule credentials are required. The original standalone Archive project is preserved in the Archive module and repository history. Use the current release and acceptance records to determine which workbench revision has been qualified. Module identities are Git tree hashes at the reviewed root commit; they are not independent child commits.

For a prepared source distribution, run:

```sh
python -I -B scripts/build_bundle.py --destination /new/aegis-workbench-export
```

The exporter reads committed Git content, includes the four committed module trees and records every file hash. The exported workbench verifies without Git. This export contains source, examples and project workflows; it does not include Python, models, browser binaries or native providers. Prepare those separately from official pinned assets in Forge or Archive, with platform acceptance. A file inventory detects modification but is not a publisher signature.

Keep writable data outside the exported application. Relocate the application and data deliberately; opaque provider checkpoints belong to the same account/scope, and Forge plans bind a specific workspace. See [standards and providers](../docs/STANDARDS_AND_PROVIDERS.md) for reuse decisions, external specifications and qualification limits.

License: Apache-2.0 for this parent. Child repositories and third-party providers retain their own licenses; Forge is MIT. The private archived CareOps Process repository is not included or copied.

## R7 shared capabilities

See [shared models, graph, evaluation, dashboard and release acceptance](../docs/R7_SHARED.md). The parent reuses Archive's optional native model adapters, Knowledge's current revision state, Motion reports and Forge receipts. A native-free synthetic pass does not establish local model quality, standard-user Windows acceptance or a complete interactive GUI.

## R8 additions

See [R8 acceptance and operating guide](../docs/R8_ACCEPTANCE.md) for actual classical-model baseline evaluation, grounded graph context, per-case longitudinal regression guards, the local interactive console (`serve`), optional native process smoke probes, and Windows readiness preflight. Native LLMs, compiled providers, standard-user Windows/agent sandbox and hosted release are not established by the Linux results.

## R11 reconciliation

See [R11 reconciliation](../docs/R11_RECONCILIATION.md). The single-repository candidate retains both development histories, the R10 shared encoder and timed Forge capabilities, and the previously qualified R7 Motion receiving source. External providers remain deferred. The new native workflow is required to run the actual Motion receiver in the receiving tree; no missing-module fallback.
