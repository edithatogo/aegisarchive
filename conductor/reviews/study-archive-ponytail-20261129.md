# Aegis source and release review

Three independent reviewers examined Study, Archive and the pending repository
changes. The Study reviewer approved with fixes for capture cutoff, CLI
shutdown and disclosure. The final source guards against commands during
shutdown and measures the saved movie before attaching it. The Archive and
release reviewers approved the scoped changes after focused tests and
distribution readback.

## Ponytail decisions

| Scope | Decision and evidence |
| --- | --- |
| Archive capture, profiles and station | Reuse the crawler, profile schema, durable checkpoint and loopback API. A real station fixture passed resume, pacing, CORS and interrupted startup. |
| Archive evidence, search and replay | Use one report implementation for browser and CLI. Reuse the WARC reader and existing offline search and replay entry points. Tests covered exact receipt identity, graph filters, XML escaping, rule preview and non-file input rejection. |
| Archive diagnostics and MCP | Reuse the existing URL sanitizer for nested URLs and the reachable job dispatcher. Remove the three unreachable duplicate branches. RPC, job lifecycle and diagnostic regressions passed. |
| Study timing, recording and review | Reuse the native app controller, storage and CSV export for both interfaces. Use the platform media exporter when measured duration requires shortening. The signed CLI passed the timing, review, EOF and blocked-output shutdown checks. |
| Optional rendered capture, document processing and portable intelligence | Keep the existing capture driver, isolated document workers, package verifier and pinned native asset provisioning. The assembled station includes the report asset. The matching source distribution includes the optional console and Study commands. |
| CI, release, dependency maintenance and Conductor | Keep the existing check identities, dependency dashboard and task ledgers. The shared privacy scanner qualified and merged through [PR #105](https://github.com/edithatogo/aegisarchive/pull/105). Review of [PR #106](https://github.com/edithatogo/aegisarchive/pull/106) identified a duplicate update schedule and unconfigured hook additions. |
| Workbench intake | Review the available Motion receiver and provider receipts. Reuse the original receiver and existing model provisioning when the receiving tree is available. Keep the separate qualification drafts as evidence. Knowledge, Forge and the consolidated tree require the exact R11 bundle. [Issue #108](https://github.com/edithatogo/aegisarchive/issues/108) |

## Qualification limits

The branch has local Python 3.15.2, Node and signed macOS checks. The live
Study pilot previously recorded and reopened a fictional window. During
requalification, a strict-cap Pause kept a 2.008333-second clip within 2009 ms.
The trimming routine reduced a recorded synthetic clip to 1.100 seconds at
an 1100 ms limit. An independent probe showed that macOS suspended the
fixture window on an earlier attempt. A replacement fictional window
repainted continuously. The final signed binary recorded and reopened two
silent MP4 files on macOS 27.2.1. The Pause clip measured 2.025 seconds
within 2025 ms. The Stop clip measured 2.046667 seconds within 2047 ms.
The [Study evidence ledger](../tracks/aegis_desktop_study_20261127/evidence.jsonl)
records the tested editions.

The workflow reconciliation track still covers hosted Atheris qualification,
the offline security caller and the portable native runtime. The active
owners retain those changes. The two Workbench qualification runs apply to
their own heads. The receiving history and its required jobs remain open.
