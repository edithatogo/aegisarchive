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

Independent-review corrections: persisted file continuation/errors; explicit enumeration failure; sparse delta merge; explicit repeated-version reconciliation refusal; typed proposal metadata and bounded outputs; edge-level citations. Parent maintenance review additionally found that health initialized an incomplete database. Health now opens SQLite with `mode=ro` and never creates tables or directories. Real subprocess regressions verify byte-for-byte unchanged valid, empty and partial-schema databases. Seven meaningful acceptance tests pass.
