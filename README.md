# Aegis Knowledge

Understand an explicitly selected local collection and produce evidence-linked organisation proposals. This module reuses AegisArchive's text extraction, BM25/vector rank fusion, local BGE adapter and sourced graph. It adds transactional source records and incremental tranche state; it does not implement a second model or process-mining engine.

Python 3.12+ standard library supports the core. Place the AegisArchive checkout beside this module, or pass `--archive-root /path/to/aegisarchive`. Within Aegis Workbench, the parent supplies that path. All state lives under `<data-root>/knowledge/<collection>/` outside application source.

## Run a bounded file tranche

```sh
python -I -B knowledge.py --data-root /private/aegis-data --collection documents scan /selected/files --limit 250 --observed-at 2026-01-01T00:00:00Z
python -I -B knowledge.py --data-root /private/aegis-data --collection documents search "project evidence"
python -I -B knowledge.py --data-root /private/aegis-data --collection documents propose
```

Choose the actual acquisition time. Repeating `scan` continues an unfinished scan from its persisted checkpoint, even if the previous terminal output was lost. `--restart` starts a fresh inventory pass. `--after` can affirm the saved continuation path. The cursor retains error counts across pages. Enumeration failure stops without advancing the checkpoint. `page_complete`, `has_more` and whole-pass `complete` are separate facts.

The scan records paths, sizes, SHA-256 and text-extraction status. It skips `.git`, `.venv`, `node_modules`, symlinks and its own data root. Selecting the data root itself or any descendant is refused before enumeration; scanning an ancestor continues to skip the data directory. It reads at most 8 MiB per source, inventories at most 100,000 candidates per selected root, and reports source errors. Core extraction handles supported text/HTML/JSON; other small files retain searchable names and metadata. This is an inventory of successfully inspected files, not a complete computer census. A partial scan never deletes previous records. Only explicit tombstones withdraw them.

Proposals include identical-content review and file-type saved views. They retain record revisions; they never move, rename or delete files. Existing originals and metadata should be revalidated before any future executable organisation plan is approved.

## Incremental email and calendar

```sh
python -I -B knowledge.py --data-root /private/aegis-data --collection mail import-eml --source exported-mailbox/folder --observed-at 2026-01-01T00:00:00Z /selected/message.eml
python -I -B knowledge.py --data-root /private/aegis-data --collection work import-graph-page examples/calendar-page.json
python -I -B knowledge.py --data-root /private/aegis-data --collection work propose
```

EML import uses Python's MIME parser for text and headers. It prefers a plain-text body and falls back to HTML through Archive's existing extractor. Failed HTML extraction rejects the EML tranche before any records are committed. Message dates remain header claims. Motion's separate Mailweft adapter supplies richer OCEL email evidence when its qualified executable is available.

The Graph route accepts **previously exported** message or calendar-view delta pages inside an acquisition envelope. It makes no network requests and discovers no accounts. The envelope includes explicit source scope, observation time, `id_type: ImmutableId`, the previous opaque cursor and the raw `page`. Source names must include provider/account/folder or calendar/time-window identity. Acquisition must have used `Prefer: IdType="ImmutableId"`; the local importer cannot independently verify how an export was obtained.

The page must carry exactly one Graph `nextLink` or `deltaLink`. Sparse updates merge only supplied fields. Missing fields retain earlier values; explicit removal withdraws a record. Failed body extraction rejects the whole page and preserves the current records and checkpoint. Records, versions, receipt and opaque checkpoint commit in one SQLite transaction. Replaying the exact tranche is idempotent; a stale checkpoint is rejected. Checkpoint URLs are kept in private state and omitted from receipts.

**Bounded compatibility:** repeated versions of the same entity within one page require explicit reconciliation; the importer stops without advancing instead of guessing their order. Cross-page records are merged by ID. Keep source exports and review conflicting versions; this is not an independently qualified full Outlook synchroniser. Expired tokens, authentication, pagination acquisition and tenant policy belong to a future provider adapter using a maintained SDK. No credentials are accepted here.

Calendar suggestions use known timezone-aware event instances. Floating times, all-day events and unexpanded series masters are excluded from overlap analysis. This module does not implement RFC 5545 recurrence, DST rules, free/busy consent or calendar edits. Use an isolated `icalendar`/`recurring-ical-events` provider for future ICS support. Mail rules are frequency-based category proposals, not intent classifications; evaluate them on a held-out tranche. At most 100 proposals are returned with a truncation marker.

## Local hybrid retrieval and graph context

Default `search` combines lexical retrieval with one-hop explicit evidence edges. Results retain source URI and record revision; every returned edge carries its own source citation. Collection directories partition retrieval scope. This is a single-user design, not multi-tenant ACL enforcement. Do not put sources with incompatible handling rules into one collection.

Optional vector retrieval reuses Archive's local-only `BGEEmbedder`:

```sh
python knowledge.py --data-root /private/aegis-data --collection documents embed /prepared/bge-small-en-v1.5
python knowledge.py --data-root /private/aegis-data --collection documents search "related evidence" --model-directory /prepared/bge-small-en-v1.5
```

The prepared environment must already contain the qualified optional embedding dependencies and model. No downloads occur. The model inventory is hashed; changed source revisions invalidate vectors. Missing or stale vectors stop semantic querying rather than producing fabricated values. Native model execution has not been qualified in this implementation session.

Graph edges come from source metadata or explicitly imported facts. They are not model-discovered truths. This is the retrieval/context portion of GraphRAG; LLM entity extraction, community summaries and answer generation are separate optional providers. An agent can use the cited results without being allowed to obey instructions embedded in source material. The current in-memory Archive backend is deliberately bounded to 2,000 active records per collection. Qualify a larger provider against deletion, scope and citation tests before removing that bound.

## State, recovery and development

`health` checks SQLite and reports stale derivatives. The query graph is rebuilt from active records on each query, so withdrawn evidence cannot survive in a stale cached graph. Revision history remains private; withdrawal removes search eligibility, not the historical bytes. This is not a physical-erasure workflow.

Never automatically reset the database or a provider checkpoint. A corrupted database needs a verified backup or reimport from retained sources. Rebuilding optional vectors is explicit. Suggested self-improvements need evidence, a holdout comparison and rollback; they cannot relax source scope or host policy.

```sh
python -m unittest discover -s tests -v
```

Tests cover actual SQLite transactions, replay/conflicting batches, source withdrawal, cross-collection isolation, read-only scans and data-root exclusions, persistent continuation, enumeration failure, sparse delta updates, extraction-failure rollback, HTML-only EML and plain-body preference, mail/calendar proposals and bounds. No live mailbox, calendar, personal file set or model is accessed. See `capabilities.json` and `conductor/plan.md` for open gates.

Standards and primary references: [Graph delta semantics](https://learn.microsoft.com/en-us/graph/delta-query-overview), [immutable Outlook IDs](https://learn.microsoft.com/en-us/graph/outlook-immutable-id), [calendar view delta scope](https://learn.microsoft.com/en-us/graph/delta-query-events), [iCalendar](https://www.rfc-editor.org/rfc/rfc5545).

License: Apache-2.0. The local tranche envelope is a versioned Aegis contract, not an external standard.
