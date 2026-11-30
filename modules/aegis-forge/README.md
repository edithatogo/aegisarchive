# Aegis Forge

A small standard-library launcher for an existing coding agent and explicitly
reviewed commands. Use the repository-local Python 3.15 interpreter at the
qualified patch release. Capability checks inspect the installed environment.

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

#### Attended portal pilot

Choose one portal, search phrase, filter set and expected document. Use its
normal sign-in in the approved visible browser. Apply the agreed filters and
verify the result's title and edition before choosing the portal's original
download. Save the completed file in a private folder that the operator can
write to. Record the selected document's stable permalink and the time the
download completed.

Run the [Knowledge download intake](../aegis-knowledge/README.md#import-one-attended-portal-download).
Verify its receipt against the saved original and find the document again in
the selected collection. The attended pilot can use manual browser actions
and local intake without model inference. Capture the verified control labels
and result identity in the private workflow before preparing a repeatable
browser script.

#### Repeatable browser workflow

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

A reviewed Playwright script uses selectors and needs no model. For ad hoc
browser work, the local profile below uses OpenCode, Playwright MCP, Chromium
and llama.cpp. The browser exposes accessibility snapshots and actions to the
model. Archive's retrieval models search saved material.

#### Run a local model as a standard user

The [OpenCode 2 starter profile](examples/browser-local.opencode.json) selects
SmolLM3-3B, which has Apache-2.0 weights, public training details and tool
calling. Inference goes to llama.cpp on loopback. The profile limits model
selection to that provider and permits a small set of Playwright actions.
Confirm navigation and actions in the terminal. Sign in directly in the
visible browser when the portal requires it. [Model card](https://huggingface.co/HuggingFaceTB/SmolLM3-3B) · [GGUF edition](https://huggingface.co/ggml-org/SmolLM3-3B-GGUF) · [OpenCode policies](https://opencode.ai/docs/policies/)

For Windows x64, Forge can assemble a copyable folder containing Playwright's
Firefox build, OpenCode, CPU-only llama.cpp, Node, Playwright MCP, the GGUF and
Python 3.15.2. It includes a [SmolLM3 tool template](examples/smollm3-tools.jinja)
adapted from the model author's Apache-2.0 template. Stage the filenames in the [input catalogue](browser-bundle-inputs.json)
on the connected preparation computer. The assembler verifies the inputs,
keeps the licences, writes a full file inventory and selects Firefox in the
bundled example profile.

```sh
python -B browser_bundle.py prepare --downloads /private/downloads --destination /private/aegis-browser-win-x64
python -I -B browser_bundle.py verify --bundle /private/aegis-browser-win-x64 --expected-manifest-sha256 MANIFEST_SHA256
```

Run these commands from the Forge source directory using the repo-local Python.
Record the manifest SHA-256 from the prepare receipt. Copy the whole folder to
a user-writable location. On Windows run `CHECK_BROWSER_BUNDLE.cmd` from a
terminal to check the copied files and see the relative component paths. The
included Python runs the check without installation. A file check does not
start the browser or model. Target-device execution, sandbox and portal
sign-in have their own acceptance tests.

The manual **Windows portable no-admin acceptance** workflow accepts
`browser_bundle=true` on a branch containing the browser bundle test. It
rebuilds from the pinned inputs, relocates the folder and runs the bundled
Python checker and a model-driven Firefox tool call as a disposable Windows
standard user. The receipt identifies the source revision and bundle manifest.

For other platforms or individually prepared tools, use the same profile with
the appropriate native binaries.

1. Prepare and verify the native OpenCode, llama.cpp and Node executables, the
   Playwright MCP package with its dependencies and matching Chromium build,
   and the selected GGUF on a connected staging machine. Extract them to
   user-writable folders. On Windows use the portable archives and their native
   `.exe` files. This route uses ordinary user permissions. Managed-device
   execution, browser sandbox and portal access still need a target-machine
   check. [OpenCode releases](https://github.com/anomalyco/opencode/releases/tag/v2.4.2) · [llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases) · [Node distributions](https://nodejs.org/en/download/)
2. Copy the starter profile to `opencode.json` in a private workspace outside
   application source. Replace the prepared executable and package paths and
   the example portal origin. Use the prepared Chromium executable in the
   starter profile. To use installed Chrome or Edge, replace the executable-path
   option and its value with `--browser chrome` or `--browser msedge`. Add
   exact sign-in origins only as required by the selected portal. Device policy
   controls access. [Playwright MCP options](https://playwright.dev/mcp/configuration/options)
3. Start the approved model from its local file. For SmolLM3, use the supplied
   tool template to render browser definitions and tool-call history. Use the packaged OpenCode
   executable in standalone mode, then review the exact browser plan before
   executing it. Use the repository-local interpreter for `python`.

```sh
/prepared/llama-server --offline --host 127.0.0.1 --port 9931 --jinja --no-webui \
  --model /prepared/SmolLM3-Q4_K_M.gguf --chat-template-file /prepared/smollm3-tools.jinja \
  --reasoning off --alias smollm3-3b --ctx-size 8192
```

```sh
python -I -B forge.py plan --workspace /private/browser-workspace --input opencode.json \
  --timeout 900 --output /private/browser-plan.json -- \
  /prepared/opencode --standalone --model llama-cpp/smollm3-3b
python -I -B forge.py --data-root /private/aegis-data run /private/browser-plan.json
python -I -B forge.py --data-root /private/aegis-data run /private/browser-plan.json \
  --execute --interactive --expect-plan REVIEWED_PLAN_SHA256
```

Use a prepared GGUF with a compatible tool-call template when selecting a
different local model. Match the llama.cpp alias to the OpenCode model ID and
retain the model edition and hash with the runtime evidence. The Forge plan
binds the executable, model selection and declared profile file. Native
inference acceptance includes checking the model file actually loaded by
llama.cpp. [llama.cpp function calling](https://github.com/ggml-org/llama.cpp/blob/master/docs/function-calling.md)

Olmo 3 7B Instruct is a larger fully open candidate for accessibility-based
browser control. Ai2's MolmoWeb 4B and 8B target visual web interaction and use
a separate browser harness. Qualify the chosen model and browser workflow on
the target hardware. [Olmo 3](https://allenai.org/blog/olmo3) · [MolmoWeb](https://allenai.org/blog/MolmoWeb)

#### Select a hosted frontier model explicitly

Use a separate private workspace and profile. Set its model to the selected
provider and model ID, and replace the local provider exception in its policy
with that single hosted provider. Review a new plan for that profile. Keep the
browser action limits and select a service approved to receive the relevant
page content. Use that provider's supported connection settings. The local
profile refuses hosted providers, including when the local model server is
unavailable. BrowserOS Neo is another optional MCP browser for a compatible
agent host. [OpenCode model selection](https://opencode.ai/docs/models/) · [BrowserOS Neo MCP setup](https://www.browseros.com/mcp/)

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
ordinary commands output is discarded. `run --interactive` and
`agent --execute` pass the terminal through. The timeout bounds the immediate
child process. Forge assumes a trusted single-user workspace and relies on the
host for process isolation.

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
