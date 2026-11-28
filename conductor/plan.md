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

## R6 offline-first lifecycle and evaluation

User decision: defer external providers; complete the offline core before integration. Preserve independently eligible file and exported-page ingestion. Do not restore direct Workspace REST or build speculative provider abstractions.

- [x] Refuse all legacy live provider commands before reading credentials or creating state; delete unused HTTP transport. Keep synthetic protocol checks and offline exports.
- [x] Guard continued scans with bounded path/stat inventory fingerprint; restart on detectable drift; preserve earlier valid evidence on failed extraction.
- [x] Revision-bound withdrawal using existing tranche transaction; unchanged checkpoint, explicit tombstone, historical bytes retained; exact retry semantics. Not erasure or a permanent denylist.
- [x] Read-only retrieval/proposals/calendar evaluation; no collection creation by queries.
- [x] Validate current source identities, payload digests and matching history before derived repair. Never repair damaged authoritative records automatically.
- [x] Compare actual lexical and graph retrieval against exact-revision selected labels in one read snapshot; report precision/recall, result counts, false positives and measured runtime. One synthetic case shows recall 0.5 to 1 and precision 1 to 2/3 with added context; no corpus-wide/model performance claim.
- [ ] Native optional document wheelhouse, embeddings and generation; pinned iCalendar recurrence dependencies unavailable; target-device and representative independent-corpus qualification remain held.

RED: first five focused tests yielded four failures and one missing-method error; semantic corruption/evaluation checks then failed before implementation. GREEN: 25 tests, zero skips, Linux Python 3.13.5. Existing provider CLI test now asserts refusal even with a supplied synthetic token; the optional document-worker case distinguishes unsupported from failed extraction. No personal data or live provider used.

## R7 evaluation increment

- [x] Report matched result-budget metrics as well as full context; reciprocal rank, no-answer false retrieval counts, frozen snapshot and label hashes.
- [x] Fixed fictional 12-record/seven-query holdout (k=1,3,10). At k=3 lexical 7/8 relevant (87.5% recall), 7/9 precision (77.8%); graph 8/8 recall, 8/11 precision (72.7%). Both false-retrieve on 1/2 no-answer cases.
- [ ] Independent representative corpus, model assets, runtime/hardware and generative retrieval qualification remain open. Retain ordinary lexical baseline.

RED: matched-budget regression failed with missing `at_k`. GREEN: all 26 tests passed, Python 3.13.5/Linux. The evaluator does not train models or certify label independence.
