# Architecture and boundaries

## Shared capabilities

The suite composes four owner modules rather than creating a separate implementation for each workflow. Knowledge calls Archive's existing extraction and Memory APIs. Motion accepts explicit observation artifacts and can invoke Mailweft's evidence converter. Forge plans and executes approved existing tools. The parent supplies paths, pins, capability reporting and integration acceptance.

```mermaid
flowchart TD
  S["Selected files, exports and observations"] --> A["Archive: source evidence"]
  S --> K["Knowledge: tranches and citations"]
  S --> M["Motion: events and intervals"]
  A -->|"Extraction and retrieval"| K
  K -->|"Reviewed source facts"| M
  K --> P["Evidence-linked proposals"]
  M --> P
  P --> F["Forge: reviewed execution"]
  F --> R["Receipts and new observations"]
  R --> K
  R --> M
```

The diagram expresses the target artifact relationships. The implemented CLI adapters and open integration gates are listed separately below; an arrow does not claim a live service exists.

### What is reused today

| Concern | Owner and interface | Reuse boundary |
| --- | --- | --- |
| Capture and immutable content | Archive station/headless CLI, WARC/CDX | Retains existing standalone launchers; explicit writable root when composed |
| Extraction | Archive `portable.document_extract.extract` | Knowledge passes bounded file/HTML bytes; no copied extractor |
| Lexical/vector fusion and evidence graph | Archive `portable.intelligence.Memory` and `BGEEmbedder` | Knowledge provides current scoped records and optional exact-model vectors |
| Incremental source state | Knowledge SQLite transaction | Shared normalized batch contract plus file, EML and exported Graph-page adapters |
| Time accounting | Motion observation/interval contract | Active, paused, waiting and unknown states remain distinct |
| Email evidence to OCEL | Optional Mailweft `convert-evidence` | Explicit EML/envelope and executable hash; native provider qualification remains open |
| Command and coding execution | Forge plan/run and Codex adapter | Same reviewed plan/reservation model for existing CLI tools |
| Browser and UI engines | Optional Playwright, Robot Framework/RPA.Windows, pywinauto | Reused provider runtimes, no new automation engine |
| Health and repair workflow | Parent doctor/maintain and project skills | Same evidence, pin and native acceptance rules across modules |

## Knowledge: files, email and calendar

Use an explicit source root or export. Keep content/metadata versions and a receipt for each tranche. Commit the resulting cursor only with successful data reconciliation. File scan completeness and per-page completeness are separate. Partial or inaccessible sources must not become empty successful collections or implied deletions.

A collection is a single-user handling boundary, not an ACL server. Results must not traverse another collection implicitly. Private sources must not be relabelled public to fit Archive's public-catalogue search APIs; this module reuses the lower-level local Memory implementation instead. Every graph relation retains evidence. Model-derived entities, future summaries and inferred process labels need basis/confidence/review metadata before promotion to facts.

Default lexical-plus-graph retrieval works with standard-library dependencies. Optional real embeddings produce lexical/vector rank fusion; no dummy vectors or implicit cloud embedding calls are allowed. The current backend is bounded to 2,000 active records per collection. LightRAG is an optional evaluation candidate for entity/community retrieval once its full local dependency/model budget and deletion/scope semantics pass acceptance. No second production graph store is imposed now.

Organisation proposals preserve original files. Email rules propose categories with evidence and a holdout test. Calendar rules start from known timezone-aware event instances and overlap/buffer review. External provider acquisition is explicitly deferred. Complex recurrence, working-hours preferences, invitations, send/delete/archive actions and file moves remain separate provider/execution milestones. Do not infer the user's calendar preferences or process completion from app focus, email text or adjacency alone.

## Motion: observations to process understanding

Use XES for a selected case perspective and OCEL 2.0 for multiple interacting objects. Keep observations separate from interpretations and corrections. UI focus is contextual activity, not a task label. Use interval union so overlapping observations do not double-count time. Unknown gaps stay unknown; waiting associations do not establish causation.

Rust4PM is the selected existing process-mining engine for discovery/conformance beyond the delivered descriptive reports. Its existing dynamic CLI mixes stdout metadata and results; a thin compiled JSON adapter calling its library is the next implementation boundary. It is not built in this handoff because Cargo was unavailable in the execution environment. Mailweft's Rust4PM validation dependency and the user's fork have different versions; do not pretend they are one qualified lock.

Root-cause analysis should first identify a repeated delay, compare variants, stratify by observed workload/resource/context, retain alternative explanations and test a proposed intervention prospectively. Dapane can value qualified resource intervals; Kairos can simulate explicit counterfactual assumptions. Neither converts correlation into causal identification. R5 adds revisioned recording/correction histories, semantic steps, additional object links, selected loopback ActivityWatch windows and reviewed sequence comparisons. Native continuous observation, advanced mining and causal inference remain acceptance work. Parent maintenance checks recording history read-only; selected Knowledge imports include aggregate sequence-comparison counts and source/reference hashes.

## Forge: portability and execution

Prepare approved artifacts on a connected machine, verify pinned hashes, then use an isolated user-owned directory. Keep application, runtime, project workspaces, private data and credentials distinct. Never require Docker, WSL, a service, global PATH edits or system package installation as a prerequisite for the baseline. Native host controls can still disallow execution.

Prefer API/CLI adapters when possible, then semantic browser selectors, then accessible UI elements. Image-coordinate fallback requires explicit target-machine evidence. Recurrence/loops/conditions are authored logic; a recorded sequence alone is insufficient to infer them. Forge's operation receipt prevents blind replay after timeout or interruption but does not make a third-party action transactional. Provider-specific preconditions and compensation belong with that provider.

## Self-improvement, maintenance and healing

| Trigger | Implemented behavior | Next permitted step |
| --- | --- | --- |
| Changed source revision | Knowledge invalidates vectors and reconstructs the query graph from active records | Explicitly rebuild the selected local embedding model |
| Source withdrawal | Search eligibility and vectors are removed; historical versions retained privately | Separate explicit retention/erasure decision if required |
| Stale checkpoint or conflicting batch | Transaction refuses without advancing | Inspect retained source and checkpoint; reconcile scope |
| Duplicate/ambiguous command | Forge returns the stored reservation/receipt | Verify external effects before a genuinely revised plan |
| Changed module or asset bytes | Parent/Forge integrity verification refuses | Restore the reviewed pin or qualify a proposed update |
| Repeated delay or rule candidate | Evidence-linked proposal, with observational basis | Holdout comparison and explicit acceptance criterion |
| Native capability unavailable | Doctor reports unqualified/unavailable; workflows stop that capability | Qualify an allowed alternative, without relaxing host policy |
| Corrupt source database | Health failure, no automatic deletion/reset | Verified backup or explicit source reimport |

All repo agents use the same bounded loop: reproduce, select the owner, change one cause, run the relevant acceptance test, record the outcome and retain rollback. Project skills are code-reviewed repo assets. The scheduled workflow can report issues; it cannot grant itself new permission, merge its own changes or silently change user data.


## R6 offline-first admission and assurance

The parent retains its four gitlinks and does not create another access service.
Knowledge owns revision-checked withdrawal, source/derived integrity checks,
read-only retrieval, and a bounded selected-label evaluation. The current-record
health check is an internal consistency check, not authenticated provenance or a
complete audit of historical rows. The evaluator compares actual lexical and
one-hop graph results and identifies precision/recall and context-size tradeoffs;
it does not claim an LLM or general retrieval benchmark.

Forge owns validation of its stored receipt shape and status/exit-code consistency.
The parent calls its `receipt` and `health` interfaces instead of reading Forge's
SQLite schema. Maintenance preserves structured failure findings, holds ambiguous
automation effects, and cannot reset authoritative state. Archive's current
eligibility checks and Motion's exact run hashes remain their respective owner
boundaries. Selected Motion/Forge knowledge snapshots may be withdrawn using the
same Knowledge contract without modifying their origins.

Legacy live Graph/Gmail/Calendar commands now explicitly refuse; the unused direct
HTTP transport is removed. Offline exports remain subject to source admission.
Any future external provider has a separate policy and deployment gate, including
Google's approved access mechanisms and applicable retention rules at the time of
implementation. No provider-specific broker, OAuth, quota system or retention
service is added now.
