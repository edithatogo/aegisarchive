# Aegis Workbench

**Preserve evidence. Understand work. Automate with control.**

Aegis Workbench is an open-source, local-first toolkit for capturing websites, finding and organising information, understanding how work happens, and executing reviewed automations.

[![CI](../../actions/workflows/ci.yml/badge.svg?branch=main)](../../actions/workflows/ci.yml)
[![Module acceptance](../../actions/workflows/acceptance.yml/badge.svg?branch=main)](../../actions/workflows/acceptance.yml)
[![Security gates](../../actions/workflows/security.yml/badge.svg?branch=main)](../../actions/workflows/security.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)

## What you can do

| Tool | Use it to |
| --- | --- |
| [**Archive**](modules/aegisarchive/README.md) | Preserve authorised websites and documents, verify captured bytes, search and replay saved material offline, and export WARC, CDX and WACZ archives. |
| [**Knowledge**](modules/aegis-knowledge/README.md) | Search selected files and imported mail/calendar records, explore source-linked relationships, and review organisation proposals. |
| [**Motion**](modules/aegis-motion/README.md) | Record and analyse task steps, elapsed and waiting time, compare observed workflows, and export XES or OCEL event logs. |
| [**Forge**](modules/aegis-forge/README.md) | Prepare portable tools, plan commands or coding-agent tasks, review their inputs, and execute approved plans with durable receipts. |

Use the modules independently or together. For example, preserve a source, find the evidence you need, document a process and review a proposed automation before running it.

**Designed for researchers, archivists, analysts and developers** who want inspectable evidence and control over their local workflows.

## Status and scope

- **Local by design:** choose the sources and collections you want to use; keep writable data outside application code.
- **Open formats:** retain archival records, event logs and source-linked receipts rather than relying on a proprietary cloud workspace.
- **Explicit control:** review action plans before execution; capture is rate-limited and only for authorised sources.

This is development-stage software. The core workflows have implemented local paths; optional AI models, desktop and browser automation, managed-device support and full interactive/CLI parity have separate limitations or qualification gates. Live mail/calendar acquisition is deferred; import supported offline exports instead. The console does not execute reviewed commands. See the [capability and operating guide](docs/WORKBENCH_GUIDE.md) and [acceptance evidence](conductor/verification.md) before relying on a particular environment or workflow.

## Install

Use a source checkout of this edition with Python 3.15.2 (or a qualified later 3.15 patch) and a modern browser. No Docker, Node.js or database server is required for the core runtime. Python, model weights and optional native providers are not bundled in the source.

```sh
git clone https://github.com/edithatogo/aegisworkbench.git
cd aegisworkbench
python -I -B workbench.py verify
python -I -B workbench.py doctor
```

Use the qualified interpreter for `python`. See the [operating guide](docs/WORKBENCH_GUIDE.md) for portable setup and platform-specific requirements. Source distributions do not include the runtime; check [Releases](https://github.com/edithatogo/aegisworkbench/releases) for separately qualified packages when available.

## Usage

**Try the workbench with sample data.** From the checkout, use a new data directory outside the source tree:

```sh
python -I -B workbench.py --data-root ../aegis-demo-data run knowledge -- --collection demo import-graph-page modules/aegis-knowledge/examples/calendar-page.json
python -I -B workbench.py --data-root ../aegis-demo-data serve --collection demo --session demo-work
```

Open the private loopback URL printed in your terminal. Explore search and evidence, the graph, manual task recording and the review queue. Search for `Draft review` or `Project planning`, the two fictional calendar entries. No live account connection is needed. Stop the local server with Ctrl-C.

Prefer the terminal? Run `python -I -B workbench.py --help` or explore the [Archive CLI](modules/aegisarchive/docs/CLI.md) and [console action guide](docs/R8_ACCEPTANCE.md#run-console-actions-from-the-terminal).

## Development and verification

- [Documentation](docs/README.md) — choose a guide by task or module.
- [Architecture](docs/ARCHITECTURE.md) — how the four modules fit together.
- [Standards and providers](docs/STANDARDS_AND_PROVIDERS.md) — formats, reuse and qualification.
- [Contributing](CONTRIBUTING.md) and [delivery status](conductor/plan.md) — development and verification.

```sh
python -B -m unittest discover -s tests -v
```

## Security and support

Read the [security policy](SECURITY.md) for private vulnerability reporting. For usage and bug reports, see [support](SUPPORT.md). Read our [accessibility statement](ACCESSIBILITY.md) for current limitations and how to report a barrier. Do not include private source material or credentials in public issues.

## Citation

Use [CITATION.cff](CITATION.cff) for the workbench, or the [Archive module citation](modules/aegisarchive/CITATION.cff) when citing the archival engine specifically.

## Licence and third-party rights

The workbench parent is licensed under [Apache-2.0](LICENSE). Individual modules and third-party components retain their respective licences; see [NOTICE](NOTICE) and each module's licence. Archival rights depend on the source material.
