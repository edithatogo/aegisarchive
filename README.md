# Aegis Forge

A small standard-library launcher for an existing coding agent and explicitly
reviewed commands. Python 3.11 or newer is required. No provider is installed or
started by importing the module or checking capabilities.

## Usage

```sh
python forge.py --data-root /path/to/aegis-data doctor
python forge.py plan --workspace /path/to/project --input task.py --output plan.json -- python task.py
python forge.py --data-root /path/to/aegis-data run plan.json
python forge.py --data-root /path/to/aegis-data run plan.json --execute --expect-plan PLAN_SHA256
```

The dry run prints the reviewed plan's `plan_id`. Copy that exact value into
`--expect-plan`. Execution checks the full plan, workspace identity, executable
bytes and every explicitly listed input file again. List every script or input
whose content matters with `--input`; this is not a complete workspace snapshot
or a transitive dependency lock. Plans become invalid when moved to another
workspace. A plan contains arguments and local paths: keep it private.

Commands use an argument array with `shell=False`. They retain the current user's
permissions; this module does not sandbox arbitrary programs. On Windows select
native executables, not `.cmd` or `.bat` launchers. No recording is imported or
converted into executable commands. A person or an authorized caller must
construct and approve each command plan.

### Coding agent

```sh
python forge.py agent --workspace /path/to/project --executable /path/to/codex --prompt "Explain this project" --output agent-plan.json
python forge.py --data-root /path/to/aegis-data run agent-plan.json --execute --expect-plan PLAN_SHA256
```

Alternatively repeat `agent` with `--execute --expect-plan PLAN_SHA256` to show
the agent's terminal output. The adapter fixes Codex's workspace sandbox and
non-escalating approval policy, preserves the host environment and managed
configuration, and supplies no bypass flags. Unsupported or policy-blocked
sandboxes fail explicitly. Actual Windows MXC/legacy sandbox capability is not
inferred from an executable's presence. The prompt's provider may use a network;
local execution does not imply local inference.

### Portable preparation

An authorized online preparation process obtains the exact official ZIP listed
in `providers.json`. Runtime preparation does not download anything:

```sh
python forge.py prepare --artifact codex-windows-x64 --archive /downloads/codex.zip --destination /tools/codex
python forge.py prepare --artifact codex-windows-x64 --archive /downloads/codex.zip --destination /tools/codex --execute
```

The same interface supports `codex-windows-arm64`, `uv-windows-x64` and
`uv-windows-arm64`. It checks the catalogued SHA-256, bounded archive inventory,
unsafe paths, links and collisions before creating a new destination. It never
launches an installer, changes machine settings or registers a service. An
extraction failure may leave an incomplete destination: inspect and remove that
new directory before preparing again. Never use it as a working installation.

The hashes are release-API observations, not a publisher-signature verification
performed by Forge. The manifest pins direct providers and exact source commits;
it is not a fully resolved dependency lock. Browser binaries, Python, Node,
compilers, credentials and models are not bundled. OS/application controls,
proxy certificates and native UI access remain host capabilities.

## Automation providers

Use the pinned optional providers through approved command plans: Playwright for
browser workflows; Robot Framework with RPA.Windows, or pywinauto, for Windows UI
workflows. Forge does not implement their automation engines or claim that a
package discovery check proves runtime operation. Selectors, browser binaries,
UIA permissions and side effects need acceptance on the target machine.

## Receipts and recovery

The suite data root comes from `--data-root`, then `AEGIS_DATA_ROOT`, then
`~/.aegis-workbench`. Receipts live in `<root>/forge/operations.sqlite`. One
transaction reserves the operation before execution. Repeating any recorded
operation returns its receipt without running it again, including failed,
timed-out and interrupted operations. An exact recorded plan returns that receipt
even if the operation changed its declared inputs or its workspace was moved.
The reviewed plan's integrity is always checked; live workspace and input checks
apply before a new attempt. There is no automatic retry or ledger
reset. Review effects before creating a genuinely revised plan. Idempotency
applies within that data root, not across independent copies of its database.

Only status and exit codes are stored, not stdout, stderr or credentials. For
ordinary commands output is discarded. `agent --execute` may show provider
output in the terminal. The timeout bounds the immediate child process; it is
not a cross-platform process-tree containment guarantee. This first version
assumes a trusted single-user workspace: hashing and path checks do not defeat
a hostile concurrent local process or provide OS isolation.

## Development and validation

```sh
python -m unittest -v
python forge.py doctor
```

Synthetic tests execute only the local Python interpreter in temporary folders;
the agent call is replaced with a fixture. They cover plan tampering, changed
inputs, receipt retrieval after input changes, duplicate operations, explicit command failure, ambiguous execution,
fixed agent arguments, hash rejection and unsafe ZIP members. No actual coding
agent, browser, desktop automation or downloaded bundle has been qualified.

See [Conductor](conductor/plan.md) for delivery status. Security issues should be
reported privately through the owning repository. Never include credentials,
personal files or raw agent transcripts in an issue. This module's code is under
the MIT license; provider licenses remain those recorded in `providers.json`.

### Read-only ledger inspection

`forge.py --data-root /private/aegis-data health` checks structural SQLite and
receipt status/return-code consistency, reporting ambiguous reservations and
timeouts separately. `receipt PLAN_SHA256` returns the selected validated stored
receipt and its byte digest without running the plan. Invalid stored receipts
refuse duplicate replay. The parent reuses these commands rather than reading
the ledger directly. No health check resets or reconciles ambiguous effects;
these local digests and checks are not signatures or proof of external effects.
