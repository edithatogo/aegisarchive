# System Context and Architecture for Aegis

## Modules

| Module | Purpose | Entry point |
| --- | --- | --- |
| Archive | Capture, map, search and replay websites. Preserve bytes in WARC/1.1 with CDX indexes. | [AegisArchive launchers and CLI](README.md) |
| Study | Time desktop workflows, review labelled cases and selected-window clips, and document steps for automation. | [Optional macOS pilot](https://github.com/edithatogo/aegisarchive/tree/main/modules/aegis-motion/optional/study#readme) |

Archive uses the browser and Python standard library. Study uses its own native application, local case files and CSV export.

## Command-line access

Each functional UI operation has a documented command with machine-readable input and output. A change to an operation includes verification through its CLI entry point using the same data and guards. [Aegis CLI guide](docs/CLI.md)

## Component Map

* **`web/`**: Zero-install client-side web application.
  * `index.html`: Main harvesting console, live telemetry dashboard, and profile editor.
  * `viewer.html`: In-browser offline WARC replay viewer.
  * `lib/core_crawler.js`: Multi-tier priority BFS queue, URL canonicalization, and crawler trap detection.
  * `lib/politeness_engine.js`: Token bucket rate limiter, decorrelated full-jitter exponential back-off, EWMA latency tracking, and circuit breaker.
  * `lib/warc_writer.js`: ISO 28500 WARC/1.1 and CDX-11 serializer with SHA-256 revisit deduplication.
  * `lib/warc_reader.js`: In-browser WARC parser and link rewriter for replay viewer.
  * `lib/opfs_streamer.js`: Origin Private File System disk streaming engine.
  * `lib/self_reflection.js`: Automated diagnostic health report generator.
* **`profiles/`**: JSON configuration profiles and schema (`schema.json`).
* **`cli/`**: Python 3 stdlib utilities (`launch.py`, `aegis_cli.py`, `warc_verify.py`).
* **`mcp/`**: Model Context Protocol stdio server (`server.py`).
* **`conductor/`**: Track registry and development planning.
