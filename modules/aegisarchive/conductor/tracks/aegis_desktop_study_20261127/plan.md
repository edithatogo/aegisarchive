# Implementation plan

## Status: COMPLETED (2026-11-29 — local release candidate verified)

The Study track is owned by codex-study. Source scope covers `optional/study/`, the platform context and this track's registry entries. Native scope covers the locally built Study bundle and a disposable synthetic session. The next operation is to qualify the time model.

This track includes documented CLI parity for Study and Archive following the user's expanded request. Archive scope covers the optional console adapter, its local fixture and CLI documentation. Native scope covers the existing disposable Study case and a synthetic window. The next operation is the Study CLI, followed by Archive console and offline replay verification.

- [x] T1 Implement and verify the Study session format. *(AC1)* — commit f151049
  - **Files**: `optional/study/.gitignore`, `optional/study/Package.swift`, `optional/study/Sources/StudyCore/StudySession.swift`, `optional/study/Sources/StudyCore/StudyStore.swift`, `optional/study/Tests/StudyChecks/main.swift`.
  - **Change**: Define a macOS 15 Swift package exposing StudyCore and its command-line checks. Use monotonic millisecond offsets, UTC at case start, participant classifications, pause gaps, application observations and selected-window clip references. Store JSON atomically per UUID with exclusive access to the local store and export UTF-8 activity CSV preserving observed and reviewed classifications. Recover interrupted cases through the last saved observation.
  - **Verify**: `swift run --build-system native --package-path optional/study --scratch-path optional/study/build StudyChecks`. Expected exit code 0.
  - **Done when**: Synthetic cases pass duration, pause, correction, clip attachment, CSV, persistence and recovery checks.
  - **Do not**: Add dependencies to Archive or infer task classifications from foreground activity.

- [x] T2 Build the macOS timing and window recording app. *(AC2)* — commit ff9deb2
  - **Files**: `optional/study/Package.swift`, `optional/study/Sources/AegisStudy/StudyApp.swift`, `optional/study/Sources/AegisStudy/StudyController.swift`, `optional/study/Sources/AegisStudy/StudyView.swift`, `optional/study/Sources/AegisStudy/WindowRecorder.swift`, `optional/study/Info.plist`, `optional/study/build-app.sh`.
  - **Change**: Use SwiftUI and AppKit to start and label an explicit session, observe foreground applications, pause on sleep or session switch, stop, review saved cases and export. Use the system single-window picker and ScreenCaptureKit to record and review explicitly selected silent clips. Build an ad hoc signed local application bundle.
  - **Verify**: `swift run --build-system native --package-path optional/study --scratch-path optional/study/build StudyChecks` and `sh optional/study/build-app.sh`. Both exit 0. The build command verifies the signature and prints the exact app path.
  - **Done when**: The app builds with its declared SDK requirements and the timing path remains available independently of clip state.
  - **Do not**: Add background login items, change screen permissions, sample keyboard input or capture microphone audio.

- [x] T3 Document and verify the synthetic workflow. *(AC3)* — commit de1c1ed
  - **Files**: `CONTEXT.md`, `conductor/product.md`, `conductor/tech-stack.md`, `optional/study/README.md`, `optional/study/fixtures/check_report.py`, `optional/study/fixtures/input.csv`, `optional/study/fixtures/expected.csv`, `optional/study/fixtures/verify.sh`.
  - **Change**: Introduce Archive and Study in the platform context. Document local build, timing, window selection and review. Include a deterministic standard-library CLI that reads fictional expected and observed values and outputs the rows' review status. Include the exact expected output and a negative case.
  - **Verify**: `sh optional/study/fixtures/verify.sh`. Expected exit code 0.
  - **Done when**: The fictional exercise reproduces the reference report and a user can repeat the timed workflow using the saved guide.
  - **Do not**: Change Archive packaging or use real source data for the exercise.

- [x] T4 Verify native timing and review. *(AC2, AC4)* — commit 87fdc4e
  - **Files**: This plan and the track evidence record.
  - **Change**: Use the recorded app bundle and an isolated data directory to exercise timing, pause and corrected labels against an independent clock. Continue export and selected-window qualification in T7 with the supported command path.
  - **Verify**: Read back the native case after starting, pausing, resuming, stopping and correcting it in macOS. Compare persisted timing boundaries against an independent process clock.
  - **Done when**: Timing reconciles with the independent clock, app observations exclude the paused range, and the original label is preserved with its correction.
  - **Do not**: Change persistent OS permission settings or record unrelated desktop content.
  - **Evidence**: macOS 27.2.1 arm64 saved 32,073 ms within the independently bracketed 32,009–32,121 ms. The three intervals partitioned the case and the 30,727 ms pause held no app observations. Correction and original label were both present. A separate run overran after a tool interruption, was stopped, and its timing-only fixture removed. The export dialog was cancelled before a save. T7 retains the remaining video and export acceptance.

- [x] T5 Expose the Study CLI. *(AC5)* — commit 439bc04
  - **Files**: `optional/study/Sources/AegisStudy/StudyApp.swift`, `StudyController.swift`, `WindowRecorder.swift`, `StudyCLI.swift` in the same source directory, `optional/study/README.md`, `optional/study/fixtures/verify_cli.py`.
  - **Change**: Add documented one-shot and persistent standard-input command modes to the same built executable. Reuse the timing, editing, storage, CSV and recorder paths. Use exact window and owner IDs under an existing macOS screen permission. Stream correlated replies and stop on EOF.
  - **Verify**: `sh optional/study/build-app.sh` and run `.venv/bin/python optional/study/fixtures/verify_cli.py <built app executable>`. Expected exit code 0 and no GUI interaction.
  - **Done when**: The scripted agent demonstrates case lifecycle, pause, corrections, repeated cases, workflow export, one-shot readback and clear error outcomes.
  - **Do not**: Prompt for global permission, use accessibility automation as a CLI implementation, or add a network listener.

- [x] T6 Expose Archive capture and replay tasks through the CLI. *(AC6)* — commit d3daf42
  - **Files**: `optional/browser_capture/archive_console.js`, `tests/js/archive_console.test.js`, `docs/CLI.md`, `CONTEXT.md`.
  - **Change**: Expose the same browser console crawler, native archive storage, recovery and offline WARC reader through explicit CLI commands. Use the existing loopback launch command and native capture authentication for the desktop-equivalent route. Document the existing standard-library and optional rendered-capture commands.
  - **Verify**: `node --test tests/js/archive_console.test.js` and `node optional/browser_capture/archive_console.js --help`. Expected exit code 0.
  - **Done when**: A local fixture proves command access to capture status, pause or resume, durable output, diagnostic/coverage data and saved-record retrieval. Document the exact interface and prerequisites.
  - **Do not**: Modify station authentication or acquisition pacing, add an automatic browser launch, or evaluate archived content.

- [x] T7 Verify CLI coverage and remaining native acceptance. *(AC2, AC5, AC6)* — commit c3ce536
  - **Files**: This plan, the track evidence record, `optional/study/Sources/AegisStudy/WindowRecorder.swift`, `StudyController.swift` and `StudyView.swift` in the same directory, `optional/study/README.md` and `conductor/tech-stack.md`.
  - **Change**: Exercise the implemented command routes against fictional data, verify output and test a short silent clip of the synthetic window where the process has existing permission. Require a usable ScreenCaptureKit frame before reporting an active recording. Open recorded clips in the system media player after reproducing the embedded view crash. Distinguish native permission outcomes and platform-owned UI from Aegis application commands.
  - **Verify**: Read back all shell test outputs and any finalized clip with independent media track metadata. Record a missing permission or unavailable route precisely.
  - **Done when**: Every documented domain operation is mapped to a verified CLI entry point and the tested native capture outcomes are recorded.
  - **Do not**: Change OS permissions or capture unrelated windows.

- [x] T8 Enforce the recording cutoff during pause and stop. *(AC2, AC5)* — commit 360d6cb
  - **Files**: `optional/study/Sources/AegisStudy/WindowRecorder.swift`, `StudyController.swift` and `StudyCLI.swift` in the same directory, `optional/study/README.md` and `optional/study/fixtures/verify_cli.py`.
  - **Change**: Request the capture stop before persisting the case, verify the finalized video against the allowed interval, and keep CLI reply writes off the capture actor.
  - **Verify**: Build with `sh optional/study/build-app.sh`, run `StudyChecks` and `verify_cli.py` on the signed bundle, then exercise a permitted synthetic window with independent media-duration readback. Run the repository baseline.
  - **Done when**: Every persisted media file falls inside the recorded interval, pause and stop preserve the case and a blocked CLI output pipe leaves capture control available.
  - **Do not**: Add a capture dependency, change OS permissions, or record another window.

- [x] T9 Complete the Archive reporting and shutdown command paths. *(AC6)* — commit eff5360
  - **Files**: `web/reports.html`, `web/lib/capture_report.js`, `optional/browser_capture/archive_console.js`, `tests/js/archive_console.test.js`, `tests/test_reports_view.py`, `web/lib/self_reflection.js`, `tests/js/diagnostic_report.test.js`, `docs/CLI.md` and `README.md`.
  - **Change**: Share the existing report validation, graph and rule preview logic with the headless console. Provide station status readback and wait for a connecting capture to settle before CLI shutdown. Apply the existing diagnostic URL sanitizer to parent, redirect and link-edge URLs.
  - **Verify**: Run `node --test tests/js/archive_console.test.js`, `python -m unittest tests.test_reports_view` and the repository baseline.
  - **Done when**: CLI and browser report results share validation and identity, graph and preview output require no network, and an interrupted connection closes its owned station session.
  - **Do not**: Change station authentication, archive formats, capture scope, or report evidence claims.

- [x] T10 Remove unreachable duplicate MCP job handlers. *(AC6)* — commit 9cd4cb3
  - **Files**: `mcp/server.py`.
  - **Change**: Keep the single existing scoped dispatcher for job lifecycle commands. Remove the three branches that are unreachable because those commands already return from that dispatcher.
  - **Verify**: Run `python -m unittest tests.test_headless_jobs tests.test_mcp_profile_review` and compile `mcp/server.py`.
  - **Done when**: The same advertised tools start, inspect and transition a job against an isolated store.
  - **Do not**: Change tool names, request fields, storage scope or result shapes.
