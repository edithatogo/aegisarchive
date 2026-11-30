# Aegis Knowledge

Understand an explicitly selected local collection and produce evidence-linked organisation proposals. This module reuses AegisArchive's text extraction, BM25/vector rank fusion, local BGE adapter and sourced graph. It adds transactional source records and incremental tranche state; it does not implement a second model or process-mining engine.

Python 3.12+ standard library supports the core. Place the AegisArchive checkout beside this module, or pass `--archive-root /path/to/aegisarchive`. Within Aegis Workbench, the parent supplies that path. All state lives under `<data-root>/knowledge/<collection>/` outside application source.

## Run a bounded file tranche

```sh
python -I -B knowledge.py --data-root /private/aegis-data --collection documents scan /selected/files --limit 250 --observed-at 2026-01-01T00:00:00Z
python -I -B knowledge.py --data-root /private/aegis-data --collection documents search "project evidence"
python -I -B knowledge.py --data-root /private/aegis-data --collection documents propose
```

Choose the actual acquisition time. Repeating `scan` continues an unfinished scan from its persisted checkpoint, even if the previous terminal output was lost. `--restart` starts a fresh inventory pass. `--after` can affirm the saved continuation path. The cursor retains error counts across pages. Enumeration failure stops without advancing the checkpoint. A path/stat fingerprint binds each continued inventory page; detectable membership or metadata changes require `--restart`. This is a drift guard, not an atomic filesystem snapshot. Old unfinished checkpoints without the fingerprint also require restart. `page_complete`, `has_more` and whole-pass `complete` are separate facts.

The scan records paths, sizes, SHA-256 and text-extraction status. It skips `.git`, `.venv`, `node_modules`, symlinks and its own data root. Selecting the data root itself or any descendant is refused before enumeration; scanning an ancestor continues to skip the data directory. Complete eligible final enumerations produce missing-path review proposals; they never withdraw records automatically. Any incomplete or errored pass clears the previous missing-candidate set rather than treating stale absence as current. It reads at most 8 MiB per source, inventories at most 100,000 candidates per selected root, and reports source errors. Core extraction handles supported text/HTML/JSON; other small files retain searchable names and metadata. Pass `--optional-python /absolute/path/to/approved/python` to use Archive's isolated PDF/DOCX/XLSX worker and exact dependency pins; returned coverage, derivative hashes, extraction status and reasons are recorded. Unsupported extraction retains metadata with explicit coverage. Failed extraction leaves the prior good revision intact and marks the pass incomplete; retry by explicit restart. This is an inventory of successfully inspected files, not a complete computer census. A partial scan never deletes previous records. Only explicit tombstones withdraw them.

Proposals include identical-content review and file-type saved views. They retain record revisions; they never move, rename or delete files. Existing originals and metadata should be revalidated before any future executable organisation plan is approved.

## Import one attended portal download

Download the selected document's original bytes and record its stable portal permalink and the time the download completed. Use a link that opens the same document for an already authorised account. Keep signed download links and session links out of the intake. Use a private, user-writable download folder and data root outside the checkout.

From a clean Workbench checkout, run the following with the repo-local Python 3.15 interpreter. The example values are fictional.

```sh
python -I -B workbench.py --data-root /private/aegis-data run knowledge -- \
  --collection portal-pilot import-browser-download "/private/downloads/Service guide.txt" \
  --source-url 'https://portal.example.test/document?id=guide' \
  --captured-at '2026-11-30T14:25:00+10:00'
python -I -B workbench.py --data-root /private/aegis-data run knowledge -- \
  --collection portal-pilot search "Service guide"
```

With a copied Windows folder, use the bundled `python.exe` and invoke `modules/aegis-knowledge/knowledge.py` from the Workbench source copy with `-I -B`, `--data-root`, `--collection` and the same subcommand and options. The sibling Archive source supplies the extractor.

Intake saves the original and `capture.json` together under the collection's `browser-downloads` directory. The receipt contains the portal URL, supplied capture time in UTC, original filename, byte count and SHA-256. Check the saved original against the receipt with `shasum -a 256` on macOS or `Get-FileHash -Algorithm SHA256` in PowerShell. A Knowledge search hit cites the portal URL and includes the receipt, with paths relative to the collection directory. An exact replay reuses the immutable saved copy and tranche. Conflicting bytes for the same URL and capture time are refused. A later download with a new capture time is a separate observation.

Text extraction follows the file tranche options. Unsupported formats and downloads above the 8 MiB extraction limit retain the full original and a searchable filename. Use `--optional-python` for the prepared Archive PDF/DOCX/XLSX worker. If extraction fails, intake reports the failure and retains the original and receipt. After resolving the failure, replay with the same download, URL and time.

## Incremental email and calendar

```sh
python -I -B knowledge.py --data-root /private/aegis-data --collection mail import-eml --source exported-mailbox/folder --observed-at 2026-01-01T00:00:00Z /selected/message.eml
python -I -B knowledge.py --data-root /private/aegis-data --collection work import-graph-page examples/calendar-page.json
python -I -B knowledge.py --data-root /private/aegis-data --collection work propose
```

EML import uses Python's MIME parser for text and headers. It prefers a plain-text body and falls back to HTML through Archive's existing extractor. Failed HTML extraction rejects the EML tranche before any records are committed. Message dates remain header claims. Motion's separate Mailweft adapter supplies richer OCEL email evidence when its qualified executable is available.

The Graph route accepts **previously exported** message or calendar-view delta pages inside an acquisition envelope. It makes no network requests and discovers no accounts. The envelope includes explicit source scope, observation time, `id_type: ImmutableId`, the previous opaque cursor and the raw `page`. Source names must include provider/account/folder or calendar/time-window identity. Acquisition must have used `Prefer: IdType="ImmutableId"`; the local importer cannot independently verify how an export was obtained.

The page must carry exactly one Graph `nextLink` or `deltaLink`. Sparse updates merge only supplied fields. Missing fields retain earlier values; explicit removal withdraws a record. Failed body extraction rejects the whole page and preserves the current records and checkpoint. Records, versions, receipt and opaque checkpoint commit in one SQLite transaction. Replaying the exact tranche is idempotent; a stale checkpoint is rejected. Checkpoint URLs are kept in private state and omitted from receipts.

**Bounded compatibility:** repeated versions of the same entity within one page require explicit reconciliation; the importer stops without advancing instead of guessing their order. Cross-page records are merged by ID. Keep source exports and review conflicting versions; this is not an independently qualified full Outlook synchroniser. The exported-page path accepts no credentials. The previously proposed live acquisition commands now refuse with `live_provider_deferred` before opening a collection, reading a profile or consuming credentials.

Calendar suggestions use known timezone-aware event instances. Floating times, all-day events and unexpanded series masters are excluded from overlap analysis. The offline `calendar-window` report includes merged UTC busy and buffer-blocked intervals, candidate gaps, explicit revision-bound citations for unexpanded/invalid events, coverage counts and an active-calendar identity/revision digest. Candidate gaps never confirm availability, even in an empty collection; the digest describes the selected current records, not publisher authentication or provider completeness. This module does not implement RFC 5545 recurrence, DST rules, free/busy consent or calendar edits. Use an isolated `icalendar`/`recurring-ical-events` provider for future ICS support. Mail rules are frequency-based category proposals, not intent classifications; evaluate them on a held-out tranche. At most 100 proposals are returned with a truncation marker.

## Local hybrid retrieval and graph context

Default `search` combines lexical retrieval with one-hop explicit evidence edges. Results retain source URI and record revision; every returned edge carries its own source citation. Collection directories partition retrieval scope. This is a single-user design, not multi-tenant ACL enforcement. Do not put sources with incompatible handling rules into one collection.

Optional vector retrieval reuses Archive's local-only `BGEEmbedder`:

```sh
python knowledge.py --data-root /private/aegis-data --collection documents embed /prepared/bge-small-en-v1.5
python knowledge.py --data-root /private/aegis-data --collection documents search "related evidence" --model-directory /prepared/bge-small-en-v1.5
```

The prepared environment must already contain the qualified optional embedding dependencies and model. No downloads occur. The model inventory is hashed; changed source revisions invalidate vectors. Missing or stale vectors stop semantic querying rather than producing fabricated values. Native model execution has not been qualified in this implementation session.

Graph edges come from source metadata or explicitly imported facts. They are not model-discovered truths. This is the retrieval/context portion of GraphRAG; LLM entity extraction, community summaries and answer generation are separate optional providers. An agent can use the cited results without being allowed to obey instructions embedded in source material. The default lexical route uses SQLite FTS5 with the current active record and exact revision join; the transactional index and explicit one-hop source edges are scoped to each collection. It supports up to 10,000 active records (2,000 per tranche), with a synthetic 2,002-record boundary regression. Optional Archive hybrid vector search remains bounded to 2,000 active records. This is not a large-corpus semantic or generative GraphRAG qualification.

Use `search QUERY --no-graph` for the lexical baseline. `evaluate BENCHMARK.json --limit 10` compares the actual lexical and graph-expanded results inside one SQLite read snapshot, using independently reviewed exact record/revision labels. Benchmark format: `{"schema_version":1,"cases":[{"id":"q1","query":"example","expected":[{"id":"RECORD_SHA256","revision":"REVISION_SHA256"}]}]}`. Use real 64-character hashes from eligible source records; an empty expected list represents a no-answer case. Stale or out-of-scope labels refuse. Reports bind benchmark and snapshot hashes, record precision/recall (null when undefined), false positives, returned counts and elapsed time. Graph expansion may return additional context beyond the lexical seed limit; `at_k` reports matched output budgets using the first k actual hits, with reciprocal rank, micro-precision/recall and no-answer false retrieval counts alongside full-context metrics. Run `python -B tests/benchmark_retrieval.py` for a fixed fictional 12-record, seven-query holdout at k=1,3,10. This is a bounded synthetic comparator, not representative model or corpus qualification. No model is trained, and the evaluator does not verify the correctness or independence of caller labels.

## State, recovery and development

`health` checks SQLite and reports stale derivatives. The query graph uses current active records; the lexical index is updated atomically on record changes. `health` checks index row identity, revision and text; `rebuild-index` reconstructs only the derived FTS index after verifying authoritative database health. Missing index rows refuse lexical search rather than masquerading as no matches. The health gate also validates current record identity, payload digests and matching version rows; repair refuses on inconsistent authoritative evidence even when SQLite and FTS5 report consistency. This is not publisher authentication, proof against a complete database rewrite, or validation of every historical revision. `search`, `propose`, `calendar-window` and `evaluate` open existing collections read-only.

Withdraw a specifically reviewed record from retrieval with its exact current revision:

```sh
python knowledge.py --data-root /private/aegis-data --collection documents withdraw RECORD_ID --expect-revision REVISION_SHA256 --observed-at 2026-01-02T00:00:00Z
```

A stale revision refuses in the same transaction that applies the tombstone; the source cursor is unchanged. Exact retries with unchanged cursor replay the receipt. A fresh explicit acquisition can reactivate a withdrawn source; this is withdrawal of a selected revision, not a permanent provider denylist. Historical records remain private; withdrawal removes search eligibility, not the historical bytes. This is not a physical-erasure workflow.

Never automatically reset the database or a provider checkpoint. A corrupted database needs a verified backup or reimport from retained sources. Rebuilding optional vectors is explicit. Suggested self-improvements need evidence, a holdout comparison and rollback; they cannot relax source scope or host policy.

```sh
python -m unittest discover -s tests -v
```

Tests cover actual SQLite transactions, replay/conflicting batches, source withdrawal, cross-collection isolation, read-only scans and data-root exclusions, persistent continuation, enumeration failure, sparse delta updates, extraction-failure rollback, HTML-only EML and plain-body preference, mail/calendar proposals and bounds. No live mailbox, calendar, personal file set or model is accessed. See `capabilities.json` and `conductor/plan.md` for open gates.

Standards and primary references: [Graph delta semantics](https://learn.microsoft.com/en-us/graph/delta-query-overview), [immutable Outlook IDs](https://learn.microsoft.com/en-us/graph/outlook-immutable-id), [calendar view delta scope](https://learn.microsoft.com/en-us/graph/delta-query-events), [iCalendar](https://www.rfc-editor.org/rfc/rfc5545).

License: Apache-2.0. The local tranche envelope is a versioned Aegis contract, not an external standard.

## Deferred external providers

The offline-first delivery does not expose live Graph, Gmail or Google Calendar acquisition. The legacy `sync-graph`, `sync-gmail` and `sync-google-calendar` command names explicitly refuse; their injected-response protocol helpers remain for synthetic regression only. The live HTTPS transport was removed. Future integration must be separately admitted and meet then-current provider access, purpose, retention, identity, quota and consent requirements. Google Workspace agentic access must not be implemented by restoring direct REST. Previously exported Graph pages and independently eligible local files remain supported.

`calendar-window START END --buffer-minutes 15` computes unioned observed busy intervals and candidate gaps. It does not certify free/busy coverage or availability; all-day, floating, malformed and unexpanded events are explicitly unknown, and transparent/cancelled events are excluded. No calendar edits are performed.

R7: the parent can select one reviewed Archive GGUF package for `model-embed`
and `model-search` across explicitly selected collections. Matching vectors are
reused only for the exact record revision and model fingerprint. Changed records
during indexing stop the derivative commit. Optional native inference is not
established by the deterministic encoder tests; no second model runtime is added.
