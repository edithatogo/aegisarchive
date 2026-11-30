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

### Browser and model selection for intranet search

For repeatable searches, use `script-plan` with a Playwright script that opens
the authorised portal, uses its search controls, and selects the expected
results. Keep site selectors and inputs in the reviewed script or a private
file declared with `--input`. Choose the browser in the script's launch options.

| Browser | JavaScript options for `chromium.launch(...)` |
| --- | --- |
| Playwright Chromium | `{ headless: false }` |
| Installed Google Chrome | `{ channel: 'chrome', headless: false }` |
| Installed Microsoft Edge | `{ channel: 'msedge', headless: false }` |

Playwright uses the installed executable for either branded channel and opens
a fresh context. In visible mode, the operator can sign in where the portal and
device policy permit it. For work that requires the operator's existing tab,
the Playwright MCP browser extension offers an attended connection where the
organisation allows it. [Playwright browser channels](https://playwright.dev/docs/browsers#google-chrome--microsoft-edge) · [Playwright MCP browser connections](https://playwright.dev/mcp/configuration/browser-extension)

For ad hoc UI work, use the Codex internal browser or pair BrowserOS Neo with
an approved MCP host. Neo has its own Chromium session, with sign-in and tab
control in that session. These tools expose browser actions to the model
selected by the agent host. Forge's `agent` plan invokes Codex using its
existing model and tool configuration. A reviewed Playwright script runs its
selectors directly and needs no model. Archive's retrieval models search
saved material. [BrowserOS Neo MCP setup](https://www.browseros.com/mcp/)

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

## R6: coding workspaces, ordered workflows and observed outcomes

All new action builders emit an ordinary reviewed plan; they do not execute it.
Use an existing authorized Git installation, a selected local repository and a
new writable directory outside application source. A detached worktree shares
Git metadata with its source repository; it is not a security sandbox. It
contains the exact committed revision, not uncommitted source changes. Existing
Git configuration, hooks and application policy remain in force.

```sh
python forge.py worktree-plan --workspace /selected/repository --executable /approved/git --revision FULL_COMMIT_SHA --destination /private/new-worktree --output /private/worktree-plan.json
python forge.py --data-root /private/aegis-data run /private/worktree-plan.json --execute --expect-plan REVIEWED_PLAN_SHA256
python forge.py review-workspace --workspace /private/new-worktree --executable /approved/git
```

A version 2 worktree plan binds the destination-absence precondition; existing
version 1 plans remain valid. A new destination is rechecked before execution.
Review returns HEAD, detached state, changed/untracked counts and a Git diff
stat (not a complete review). Inspect the actual diff and untracked content
before accepting changes. No commits, pushes or merges are automatic.

Prepare dependencies with an approved existing interpreter, uv executable,
locked project, and offline wheel/cache assets. The environment is recreated in
the selected project rather than copied between machines:

```sh
python forge.py environment-plan --workspace /private/new-worktree --executable /approved/uv --interpreter /approved/python --output /private/environment-plan.json
```

The plan binds `pyproject.toml` and `uv.lock`, and uses `uv sync --offline
--locked --no-python-downloads --no-build --no-install-project`. It deliberately
refuses missing wheels instead of building/downloading them. This prepares
locked dependencies, not the project's own installation. Include relevant
additional configuration with `--input`; the approved interpreter path, cache,
installed packages, environment and transitive executables are not a complete
cryptographic environment binding. The host's security policy is still needed.

Existing providers consume explicit, reviewed scripts:

```sh
python forge.py script-plan --workspace /private/workspace --provider playwright --executable /approved/node --script browser.mjs --output /private/browser-plan.json
python forge.py script-plan --workspace /private/workspace --provider playwright-python --executable /approved/python --script browser_smoke.py --output /private/browser-python-plan.json
```

`pywinauto` uses an approved Python script on Windows only; `robot` invokes the
existing Robot Framework CLI on a selected `.robot` file. Additional referenced
files must be listed with `--input`. Script planning does not verify provider
packages, selectors, UI permissions, native browser drivers, the complete
transitive workspace, or remote effects. Never interpret a captured recording,
mail body or model-produced script as an approval. The existing Codex adapter
remains the coding-agent route; it has not yet been qualified against a live
agent or actual target-machine sandbox.

For an ordered sequence of independent pre-reviewed commands:

```sh
python forge.py workflow /private/first.json /private/second.json --output /private/workflow.json
python forge.py --data-root /private/aegis-data run-workflow /private/workflow.json
python forge.py --data-root /private/aegis-data run-workflow /private/workflow.json --execute --expect-workflow REVIEWED_WORKFLOW_SHA256
```

The ordered manifest hashes 1–20 distinct plans. Preflight rejects stale pending
steps before a new effect; each step is rechecked at execution. Reuse of a
successful receipt is explicit. A failure, timeout, interrupted reservation or
changed binding holds all later steps. A repeat does not rerun any recorded
operation, even across different manifests in the same data root. Steps that
require newly generated or changed inputs must be planned and reviewed after
those inputs exist; no dynamic interpolation, blind retries, automatic
compensation or branching language. This is sequential orchestration of existing
commands, not an atomic transaction over external systems.

Receipts now retain UTC attempt bounds and monotonic duration, with no command
arguments, output, prompts or file content. Old receipts remain readable without
invented timing. `health` checks the ledger schema, SQLite integrity and receipt
shape, reports non-success counts, and never resets an existing empty or damaged
ledger. These are structural checks, not authenticated evidence against a hostile
local process. A non-success receipt is a review hold, not a corrupt database.

```sh
python forge.py --data-root /private/aegis-data health
python forge.py --data-root /private/aegis-data receipt-event REVIEWED_PLAN_SHA256
python forge.py --data-root /private/aegis-data receipt-motion REVIEWED_PLAN_SHA256 > /private/attempt.json
```

The CloudEvents 1.0 envelope identifies the canonical receipt by SHA-256.
Motion export is restricted to actual terminal subprocess returns with usable
wall-clock timing. It models the **command attempt**, including a failed exit,
not successful business work or human labour. No human active interval is
inferred; monotonic runtime is retained separately from wall-clock elapsed time.
Timeouts, interrupted reservations, launch failures, backward wall clocks and
legacy untimed receipts cannot be projected as completed attempts.

### Local acceptance and remaining gates

Linux/Python 3.13.5, Git 2.47.3 and uv 0.10.0: 11 module tests passed, including a
real detached checkout and offline locked dependency preparation in a synthetic
empty-dependency project. Playwright Python 1.57.0 with Debian Chromium
144.0.7559.96: `examples/browser_smoke.py` executed a synthetic page as a non-root
Linux user with `chromium_sandbox=True`; running its reviewed plan twice returned
one successful execution and one duplicate receipt. This is a distinct observed
Python provider, not qualification of the separately pinned npm Playwright
release. It does not qualify remote sites or managed Windows browser policy.

Actual Windows standard-user qualification, Robot Framework/pywinauto, current
provider pin builds, Codex execution, offline coding models, SDKs/compilers,
publisher signatures and full dependency bundles remain outstanding. No runtime
or provider executable is bundled. No OS isolation beyond the provider's own
qualified mechanism is claimed.
