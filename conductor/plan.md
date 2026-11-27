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
