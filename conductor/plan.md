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

## R6 shared receipt and maintenance boundary

- [x] Centralize receipt shape and status/return-code consistency in Forge, including before duplicate replay.
- [x] Read-only selected receipt with stored-byte digest; read-only ledger health with ambiguous operations counted separately. An absent ledger is not created by a probe. Corruption refuses replay and requires review, not reset.
- [x] Five synthetic tests pass (one new test failed before implementation), Linux Python 3.13.5. No native provider qualification, receipt signature, external-effect proof or full process-tree containment is claimed.
