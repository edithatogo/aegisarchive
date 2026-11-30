# Forge delivery

## Scope

Independent Git module for portable preparation, existing-agent launch and
reviewed command execution. Parent integration uses its exact commit. This is a
module plan, not a claim that the Gemini Conductor extension has been installed.

## Implemented source and local synthetic acceptance

- [x] Read-only capability reporting with explicit unqualified capabilities.
- [x] Direct-provider/source/license pins and four official archive hashes.
- [x] Offline archive verification and bounded extraction to a new directory.
- [x] Codex launch plan with fixed workspace sandbox and managed-config inheritance.
- [x] Explicit execution bound to reviewed plan, workspace and declared inputs.
- [x] Persistent operation reservations; no replay after failure or ambiguity.
- [x] Retrieve exact recorded receipts after an operation changes its own inputs;
  reject altered plans and reserve the receipt filename's entire ZIP subtree.
- [x] Run synthetic acceptance: `python -m unittest -v`, four tests passed on
  Linux x86_64 / Python 3.12.14, 28 November 2026. Tests use temporary inputs,
  the local Python executable and a mocked agent call; no network or native
  provider execution occurred.
- [x] Ponytail review follow-up, 28 November 2026: use the standard-library
  `hashlib.file_digest` for streaming hashes, retaining the file/type/size guards
  and the independent ZIP preflight. This removes three implementation lines.
  `python3 -B -m unittest -v` passed all four existing acceptance tests with no
  skips on Linux / Python 3.12.14. No new provider or native qualification is
  claimed.

## Open acceptance

- [ ] Verify official publisher signatures and fully resolved dependency bundles.
- [ ] Test standard-user Windows x64/ARM64 preparation and relocation.
- [ ] Test sandbox implementation and managed application-control policy on target machines.
- [ ] Qualify Playwright browser and RPA.Windows/pywinauto desktop workflows.
- [ ] Qualify offline model inference, proxy/certificate profiles and native toolchains.
- [ ] Add process-tree containment only with native acceptance evidence.

No production installation, real agent session, user-file access or external
communication is authorized by completion of the synthetic gate.

## R6 — reviewed workspace and workflow execution

- [x] Exact-commit detached Git worktree plan; destination absence bound and
  rechecked, original dirty working file preserved; read-only change summary.
- [x] Offline locked uv dependency preparation; actual uv 0.10.0 run against
  synthetic empty-dependency project, existing interpreter and isolated cache.
- [x] Ordered 1–20 reviewed plans with preflight, exact sequence digest, per-step
  durable receipts and stop-on-failure/ambiguity/binding changes. No scheduler.
- [x] Provider script-plan adapters for selected Node/Python Playwright,
  Robot Framework and Windows-only pywinauto. Actual Python Playwright 1.57.0 /
  Chromium 144.0.7559.96 synthetic page executed under non-root Linux with the
  browser sandbox enabled; exact repeated plan did not execute again.
- [x] Timed receipts, read-only health, CloudEvents and selected Motion export.
  Older receipts retain unknown timing. Empty/corrupt existing ledger is not reset.
- [x] Local RED/GREEN: five new tests initially failed for missing capabilities;
  a separate pre-existing empty-ledger defect and worktree destination-change
  defect were reproduced then fixed. All 11 module tests passed (Linux / Python
  3.13.5 / Git 2.47.3 / uv 0.10.0). No native Windows or real agent execution.
- [ ] Qualify pinned provider artifacts, native Windows policy and accessibility,
  actual Codex and offline local inference, target toolchains, and external-effect
  compensation. The local Python browser smoke does not close these gates.

## Local browser profile

- [x] Provide a local-first OpenCode profile for the prepared Chromium and
  llama.cpp runtimes. Forge can pass the terminal through to the reviewed
  command with the same plan validation and execution receipt.
- [x] Run 12 Forge tests with repo-local Python 3.15.2. OpenCode 2.4.2 also
  completed a fictional Playwright action via a loopback inference fixture,
  refused an alternate provider in the local profile, and reached a provider
  explicitly selected in a separate fictional profile.
- [ ] Qualify the GGUF, live browser and intranet session on the standard-user
  target. Test provider selection independently of model quality and verify
  the native browser's visible result before accepting the workflow.

## Portable browser bundle

- [x] Add an offline Windows x64 assembler with pinned inputs, licence
  retention, an embedded Python checker, and a file inventory for relocation.
- [x] Run the 15 Forge tests on repo-local Python 3.15.2. Fixture verification
  detects missing and altered components after relocation, rejects linked npm
  entries and preserves an existing bundle when a second build is requested.
  The staged Playwright MCP code also reports the explicit browser executable
  and sandbox options from its pinned JavaScript dependencies.
- [x] Assemble the actual Windows x64 bundle and check all 2,288 files on
  macOS arm64 using Python 3.15.2. The package selects Firefox revision 1578
  from the same Playwright registry as the packaged driver. Its source archive
  hash was recorded from the pinned publisher CDN response.
- [ ] Run the copied bundle on a managed Windows x64 standard-user device.
  Verify the checker, the explicit FOSS browser executable and the real GGUF
  runtime independently of the portal workflow.

## Windows browser runtime qualification

- [x] Load the exact bundled SmolLM3 GGUF on macOS with the matching llama.cpp build. The embedded template omitted browser tool definitions. The model author's template rendered them, and adding tool-call history let llama.cpp parse the structured call and return the expected title from a fictional tool response.
- [x] Include the adapted Apache-2.0 template in the portable manifest and document the model launch options.
- [x] GitHub Actions verified the relocated kit at `c6adda7` under a Windows x64 standard user with medium integrity and no Administrators group membership. The hosted receipt covers 2,289 payload files and matches the corrected transfer ZIP's manifest SHA-256 `f6e175d499cd49d230e6ff4cd35c2627e896a145b53e7cd4a6f2d5b27e28038a`. Bundled Python, Node, OpenCode and llama.cpp started. SmolLM3 emitted a structured navigation call, bundled Playwright MCP launched Firefox with the sandbox option, and the model returned the title from the loopback fixture. [Hosted run and receipt](https://github.com/edithatogo/aegisworkbench/actions/runs/46350046491)
