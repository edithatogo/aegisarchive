# Aegis Workbench

A modular local workbench for preserving evidence, understanding files and work, and running explicit automations. This repository is the **superproject/monorepo workspace**. Its components remain separate repositories pinned as real Git submodules.

| Module | Owns | Runnable now |
| --- | --- | --- |
| AegisArchive | Capture, WARC/CDX, provenance, text extraction, local model/retrieval primitives | Existing application; composition fixes keep capture state outside immutable code and make isolated MCP startup coherent |
| Aegis Knowledge | Selected files, email/calendar tranches, citations, graph context and organisation proposals | Bounded file inventory, missing-file reviews, offline EML and Graph-page imports, transactional FTS5, optional real embeddings, observed calendar windows, revision-bound withdrawal, retrieval evaluation, review-only proposals |
| Aegis Motion | Task/event evidence, elapsed/active/wait/unknown time, event-model exports | Revisioned recording, reviewed semantic steps and typed objects, ActivityWatch file/selected loopback import, XES/OCEL 2.0, reviewed sequence comparison and descriptive reports; hash-gated Mailweft adapter |
| Aegis Forge | Portable tools, coding-agent invocation and action execution | Provider discovery, hash-verified ZIP preparation, explicit command/agent plans, durable non-replay receipts, selected receipt and ledger health |

This is a working local foundation. Live external acquisition is explicitly deferred; no Google Workspace integration is enabled. Offline ICS recurrence, full desktop recording, automatic generated UI/browser workflows, native no-admin acceptance, large-corpus semantic/generative GraphRAG, native Rust4PM and causal validation remain explicit provider/acceptance gates. See [delivery status](conductor/plan.md) and [architecture](docs/ARCHITECTURE.md).

## Start

Use an approved Python interpreter. The new modules run on Python 3.12+. Archive's selected distribution declares Python 3.15.2; the R6 implementation session exercised Python 3.13.5 and records that qualification gap. No launcher downloads an interpreter or asks for elevated rights.

```sh
python -I -B workbench.py verify
python -I -B workbench.py --data-root /private/aegis-data doctor
python -I -B workbench.py --data-root /private/aegis-data run knowledge -- --collection demo import-graph-page modules/aegis-knowledge/examples/calendar-page.json
python -I -B workbench.py --data-root /private/aegis-data run knowledge -- --collection demo propose
python -I -B workbench.py --data-root /private/aegis-data run motion -- analyse modules/aegis-motion/fixtures/synthetic.json --run-id demo-motion
python -I -B workbench.py --data-root /private/aegis-data run archive -- --no-browser
```

The example Graph page is synthetic and does not contact Microsoft. Motion refuses to overwrite an existing run ID. For Archive, the parent maps the suite data root to its `aegisarchive/` child directory. Other modules use their own named directories beneath the suite root.

`START_LINUX.sh` runs the capability doctor. On Windows, set `AEGIS_PYTHON` to an approved interpreter outside the application, or prepare `../runtime/python/python.exe` beside the application directory; then run `START_WINDOWS.cmd`. For example, keep `Aegis/application/workbench.py` and `Aegis/runtime/python/python.exe` in sibling directories. Move their common `Aegis` directory together to retain the relative launcher path. The exported application's inventory remains immutable; do not place runtimes inside it. Executable presence does not prove corporate policy, UIA access, browser permission, hardware suitability or agent sandbox support.

## Portable coding and automation

```sh
python -I -B workbench.py run forge -- agent --workspace /selected/project --executable /approved/codex --prompt "Explain this project" --output /private/agent-plan.json
python -I -B workbench.py --data-root /private/aegis-data run forge -- run /private/agent-plan.json
python -I -B workbench.py --data-root /private/aegis-data run forge -- run /private/agent-plan.json --execute --expect-plan REVIEWED_PLAN_SHA256
```

Forge fixes Codex's workspace sandbox and non-escalating approval flags. Ordinary commands retain the caller's permissions. Use the pinned Playwright, Robot Framework/RPA.Windows or pywinauto providers for browser/desktop workflows after native qualification. They are not silently installed or run. Local coding can use a permitted remote provider; completely offline coding additionally requires a qualified local inference engine and suitable model. Archive's small retrieval models are not automatically qualified coding models.

## Shared evidence and search

Explicitly select one or more collections and/or a saved Archive catalogue under the suite's `aegisarchive/` data directory. Each scope retains its own ranking and source citations. Archive is queried through its read-only policy-aware `SearchIndex`, never copied into a stale common cache. No unselected collection is enumerated or searched.

```sh
python -I -B workbench.py --data-root /private/aegis-data search "review" --collection demo --collection project
python -I -B workbench.py --data-root /private/aegis-data search "reference" --archive-catalogue /private/aegis-data/aegisarchive/catalogue.sqlite
```

Motion's normal command emits a completion receipt to stdout; keep that selected JSON outside application source. `index-evidence --motion-receipt` checks all four original run file hashes and imports only observational summaries into an explicitly selected Knowledge collection. Forge's `--forge-plan-id` invokes Forge's owner-validated read-only receipt interface; no command, prompt or stdout is imported or executed. When present, a reviewed Motion sequence comparison contributes only aggregate counts and source/reference hashes. These are operator-selected local evidence snapshots, not signed attestations. Motion and Forge snapshots remain historical evidence. Use Knowledge `withdraw RECORD_ID --expect-revision REVISION_SHA256 --observed-at UTC_TIME` in the selected collection to remove the reviewed revision from retrieval without altering the original artifacts or ledger. This is not physical erasure. No source changes are inferred or performed.

```sh
python -I -B workbench.py --data-root /private/aegis-data index-evidence --collection demo --observed-at 2026-01-01T00:00:00Z --motion-receipt /private/run-receipt.json
python -I -B workbench.py --data-root /private/aegis-data index-evidence --collection demo --observed-at 2026-01-01T00:00:00Z --forge-plan-id REVIEWED_PLAN_SHA256
```

## Maintenance and agent workflows

```sh
python -I -B workbench.py --data-root /private/aegis-data maintain
python -B -m unittest discover -s tests -v
```

Maintenance reports integrity, capability, collection, Motion session and Forge receipt health. Ambiguous Forge effects are held for review; malformed receipts refuse replay/import. It does not alter personal sources or reset operation receipts. The default is read-only; `maintain --repair-derived` explicitly reconstructs inconsistent Knowledge FTS5 indexes only after checking current source identity, payload digests and matching version rows. Retrieval evaluation compares actual lexical and graph output against explicitly labelled record/revision references in one read snapshot. It never resets a source database or provider cursor. Three repository skills cover maintaining the suite, understanding selected tranches, and evidence-based process improvement. They reuse the same CLI contracts, source revisions and acceptance evidence. The scheduled CI workflow reports drift; it cannot auto-merge repairs or mutate user data.

## Repository and distribution workflow

For a hosted source checkout, clone with `--recurse-submodules`. Parent gitlinks pin exact child commits; updates are reviewed as explicit pin changes. `.gitmodules` uses sibling-relative URLs so repositories may move together between owners or local restores. At initial local handoff, new hosted repositories are still pending authenticated creation; do not infer they exist from the planned names.

For a prepared source distribution, run:

```sh
python -I -B scripts/build_bundle.py --destination /new/aegis-workbench-export
```

The exporter reads committed Git content, expands the exact child revisions and records every file hash. The exported workbench verifies without Git. This export contains source, examples and project workflows; it does not include Python, models, browser binaries or native providers. Prepare those separately from official pinned assets in Forge or Archive, with platform acceptance. A file inventory detects modification but is not a publisher signature.

Keep writable data outside the exported application. Relocate the application and data deliberately; historical opaque provider checkpoints belong to the same account/scope, and Forge plans bind a specific workspace. See [standards and providers](docs/STANDARDS_AND_PROVIDERS.md) for reuse decisions, external specifications and qualification limits.

License: Apache-2.0 for this parent. Child repositories and third-party providers retain their own licenses; Forge is MIT. The private archived CareOps Process repository is not included or copied.
