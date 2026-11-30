# Local knowledge composition

Accepted scope: the user requested reusable modular local search, hybrid GraphRAG, filesystem understanding, incremental email/calendar tranches and organisation/rule suggestions within a submodule superproject.

- [x] Implement bounded file inventory and explicit EML/normalized-batch imports.
- [x] Import exported Microsoft Graph message/calendar delta pages with opaque checkpoints and tombstones; require explicit ImmutableId acquisition metadata.
- [x] Commit records, revision history, receipts and checkpoints in one SQLite transaction. Reject stale cursors and conflicting batch identities.
- [x] Reuse Archive Memory for scoped lexical/vector fusion and evidence-linked graph retrieval. Keep source contexts separate by collection.
- [x] Produce cited file grouping, duplicate review, mail-category and calendar-overlap proposals without source mutations.
- [x] Exercise actual SQLite transactions, file scanning, graph expansion and calendar delta deletion with synthetic acceptance tests.
- [ ] Qualify optional local BGE model and sentence-transformers wheelhouse on native target devices.
- [ ] Add provider-owned consent/authentication and bounded delta fetch using maintained SDKs; reuse this state contract. Treat expired delta tokens as explicit resync, never silent cursor reset.
- [ ] Add RFC 5545 import/recurrence through `icalendar` and `recurring-ical-events` in an isolated pinned provider, including DST and exceptions.
- [ ] Qualify a larger corpus provider against citation, deletion, scope and retrieval-quality tests before raising the 2,000-record bound.
- [ ] Add a reviewed execution adapter for proposals only after destination-specific preconditions and reversible operations are defined.

Core verification environment: Python 3.12.14 on Linux. This is not a claim that AegisArchive's declared Python 3.15.2 distribution or native portable workflows have been qualified here.

Independent-review corrections: persisted file continuation/errors; explicit enumeration failure; sparse delta merge; explicit repeated-version reconciliation refusal; typed proposal metadata and bounded outputs; edge-level citations. Parent maintenance review additionally found that health initialized an incomplete database. Health now opens SQLite with `mode=ro` and never creates tables or directories. Real subprocess regressions verify byte-for-byte unchanged valid, empty and partial-schema databases. Those initial checks passed in seven acceptance tests.

## Ponytail review repairs — 28 November 2026

User authorization: “Incorporate your recommendations.” The review identified three concrete ingestion defects. HTML-only EML imports lost their body; failed Graph body extraction replaced searchable content with an empty string and advanced the checkpoint; selecting the data directory directly bypassed its scan exclusion.

- [x] Prefer plain EML bodies, then reuse Archive's HTML extractor. A shared body-extraction guard rejects failed EML or Graph extraction before ingest; no parser or dependency was added.
- [x] Refuse scan roots equal to or beneath the data root before enumeration; retain exclusion when scanning from an ancestor.
- [x] Exercise real EML CLI ingestion/search, malformed-body refusal, whole-page Graph rollback, both protected scan roots and the allowed ancestor scan.

Red: `python3 -B -m unittest discover -s tests -v` ran ten tests before implementation; the three new regressions failed with four assertion failures (the protected-root test covers two roots), while the seven existing tests passed. Green: the same command passed all ten tests with zero skips on Python 3.12.14/Linux. Source and provider scope are unchanged; no live data or optional native provider was accessed. These checks do not qualify native target devices or a live Outlook synchroniser.

## R4 local expansion

- [x] Transactional SQLite FTS5 lexical index, derived-only repair, active/revision join, source graph expansion and 2,002-record regression; 10,000-record configured ceiling, not a benchmark at that ceiling. Optional vector path keeps 2,000 cap.
- [x] Complete eligible-enumeration missing-file review and per-page extraction coverage; reuse explicitly selected Archive PDF/DOCX/XLSX provider worker.
- [x] Read-only official REST Graph, Gmail and Google Calendar acquisition adapters with synthetic page/checkpoint/withdrawal controls. No consent creation, credentials, live queries or cloud writes tested.
- [x] Calendar interval union and candidate gaps with buffers.
- [ ] Qualify actual approved OAuth client, account/tenant identity, native provider requests, bounded resync and live pagination; expired tokens stop.
- [ ] Qualify exact Archive optional document wheelhouse and native inference; installed local versions do not match the declared Archive parser pins.
- [ ] RFC 5545 offline recurrence: `icalendar`/`recurring-ical-events` not available in this environment; no bespoke parser introduced.
- [ ] Model extraction/reranking/generative GraphRAG evaluation and held-out relevance benchmarks; current graph is explicit sourced metadata.
- [ ] Destination-specific approved actions, reversibility, and native account/device acceptance.

Tests: preimplementation 5 new cases failed; after local additions 18 total tests passed on Linux/Python 3.13.5. Additional damaged-index regression failed before the refusal guard. Source scopes are synthetic; no personal data.

## R7 shared model increment
- [x] Reuse Archive's vector normalization and Memory retrieval with an injected, explicitly fingerprinted local encoder; retain the standalone directory adapter.
- [x] Reuse unchanged revision/model vectors; reject dimension mismatch or source change before the derivative transaction commits.
- RED: two new tests failed because the shared encoder interface was absent. GREEN: all 20 Knowledge tests passed on Linux/Python 3.13.5, using deterministic test doubles only for embeddings. Native model quality remains held.
- Additional RED/GREEN: a deterministic withdrawal during query encoding originally returned a stale result. The hybrid path now checks current revisions before returning; 21 total Knowledge tests passed. This is not an OS-level access-control system.

## R11 reconciliation — 29 November 2026
- [x] Restore inventory drift refusal, preservation of good extraction, reviewed revision-bound withdrawal, authoritative health and read-only query/evaluation; preserve the shared encoder and current-scope checks.
- [x] Defer live external provider acquisition; synthetic protocol helpers remain for regression only. No direct REST or provider credentials exposed.
- [x] Equal-budget synthetic retrieval evaluation and 29 passing module tests. Retain explicit no-answer error and do not promote graph retrieval as generally superior.
- [ ] Native model and RFC 5545 provider acceptance; representative independent relevance labels and target-device acceptance remain open.

## Attended portal download — 30 November 2026

- [x] Preserve one completed browser download with its stable source URL, supplied capture time and SHA-256 under the selected private collection. Link Knowledge search results to the original and receipt through the existing batch and FTS5 contracts.
- [x] Verify exact bytes, UTC normalisation, repeat and conflict handling, corrupt retained-copy refusal, and recovery after a failed extraction. Retain larger originals with explicit filename-only search. The four focused tests failed before the command existed and passed after implementation.
- [x] Pass 33 Knowledge and 15 Forge tests on the repo-local Python 3.15.2 interpreter. A concurrent fixture produced one saved capture, one committed tranche and one replay.
- [x] Pass all 25 Workbench checks. On macOS, use the internal browser to search a fictional loopback portal, apply the Guide filter, select the expected edition and download the original. Verify the 88 saved bytes, SHA-256, capture time and source URL against the Knowledge search hit and receipt.
- [ ] Select the portal and sample document. Capture the sign-in, search and filter controls and verify the attended download and Knowledge readback on the selected device.


## R12 calendar coverage and provenance increment

- Extend the existing offline `calendar-window` report additively: UTC window, merged observed busy and buffer-blocked intervals, revision-bound citations for unexpanded/invalid calendar records, coverage counts, deterministic active-calendar identity/revision digest.
- Preserve existing candidate-gap semantics and numerical fields; `availability_confirmed=false` even with an empty collection or no unknown events. A selected export cannot prove complete provider availability. No personal calendar mutation or live access.
- Regression cases: offsets, overlapping intervals, buffer union, free/cancelled records, floating/all-day/series-master unknowns, explicit revision-bound withdrawal, revised intervals and empty collections. Reuse the existing transactional state rather than a second calendar store.
- Local focused check: extracted exact baseline `calendar_window` and `active` methods with synthetic SQLite rows, Python 3.13.5/Linux. Two new tests failed for absent interval/snapshot fields before the change and passed after. Repository integration tests using real Collection.ingest/withdraw are added; the qualified interpreter and whole checkout are unavailable locally, so full hosted module matrix is mandatory. No claim of recurrence or native qualification.
- Next calendar increment remains the independently hash-locked optional `icalendar`/`recurring-ical-events` provider with actual DST and recurrence/exception tests. Neither provider is installed locally; no bespoke recurrence implementation or dependency promotion in this increment.


### R12 receiving reconciliation — 1 December 2026

Merged receiving main `d3f42fcc4bed264e72b340294e0cb6bbd3986726` into the original calendar history `7f96801e01403929f8065e15cf117a08842357fd`. All 12 three-way source blobs were checked against their Git object hashes. The code merged without conflict; the Conductor append conflict retains both the attended-download and calendar records above. An AST comparison verifies every receiving function and method is unchanged except `Collection.calendar_window`, whose AST exactly matches the independently reviewed calendar candidate. The receiving intake implementation, source URL/capture-time/digest handling, transactional and refusal behavior are preserved.

Actual focused module tests passed on local Python 3.12.14/Linux: all three calendar cases (existing interval semantics, revision-bound uncertainty and empty collection) and all four receiving browser-download cases (exact original/receipt/search, link/credential/incomplete refusal, extraction-failure recovery and over-limit preservation). The tests use real Collection state and synthetic files. This is supplemental evidence, not the declared Python 3.15.2 or full three-platform receiving qualification. Require current-head hosted module checks, parent acceptance, independent review and applicable security checks before merge. Shared offline/Qodana repairs remain separately owned. Rollback: revert this reconciliation without discarding either parent history.
