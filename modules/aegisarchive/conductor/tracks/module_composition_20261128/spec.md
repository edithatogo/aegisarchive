# Archive module composition

## Authorization and ownership

The owner asked to "incorporate your recommendations" and "I want this setup as submodules within a monorepo." This track implements the reviewed archive data-root and isolated MCP boundary repairs. It does not claim an instruction to push, merge, release or change repository administration. Publication is coordinated by the parent task.

Live main was 874685617389121d5e37ae2ef496e98577143f21. Station hardening is archived and completed. The remaining workflow reconciliation track owns different workflow/native-version files; open PRs #105 and #91 do not touch this track's implementation files. The specifically assigned launcher edit adds data-root routing and data-root-aware station reuse; token, Host, CORS and verification behavior remain covered by the unchanged station tests.

## Requirements

- R1: Separate writable capture and job data from source files, keeping standalone defaults.
- R2: Generated assembled-package launchers route writable state to data/aegisarchive.
- R3: Launch the MCP stdio process with isolated Python from an unrelated working directory, and advertise its actual job tools.
- R4: Preserve stdlib-only runtime, archive pacing, immutable-package checks and existing security controls.
- R5: The accepted Ponytail review requires actual package verification before --verify starts an assembled station; an empty checksum template must fail.

## Acceptance criteria

- AC1: A relocated assembled package can configure capture and write archive/debug files to an explicit data root; package verification still passes afterward.
- AC2: A station serving a different data root is not silently reused.
- AC3: Isolated MCP lists profiles and its job tools, creates and queries lifecycle state in the explicit data root, and uses it for default CDX lookup.
- AC4: Focused tests, baseline, profile and leak gates are recorded with actual runtime versions. Hosted checks and independent review are separately recorded.
- AC5: --verify accepts an intact assembled package and refuses tampered/missing immutable files or missing/empty manifests. Source checksum verification remains explicit and fail-closed.

## Gates and exclusions

- G0: Local implementation and regression verification.
- G1: Coordinated draft publication; no publication claim is made by this local task.
- G2: Independent review and required checks on the published head before protected integration.

No MCP protocol upgrade, coding harness, task recorder, automatic capture execution, native runtime repin or workflow changes. The optional full-native bundle still pins Python 3.12.14 while the main package requires 3.15.2; that distinction is documented and remains in its existing qualification track.

## Accepted review repair

On 28 November 2026 (Australia/Brisbane), the user said "Incorporate your recommendations" in response to the six-finding Ponytail review. T3 now owns the specific Archive R1 verification repair and its regression; the previous hosted-acceptance task is retained as T4. The station track is completed, and the active workflow track does not own these files. This extends local repair scope without asserting push or merge authorization.
