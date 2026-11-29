# Implementation plan

The Study track is owned by codex-study. Source scope covers `optional/study/`, the platform context and this track's registry entries. Native scope covers the locally built Study bundle and a disposable synthetic session. The next operation is to qualify the time model.

- [x] T1 Implement and verify the Study session format. *(AC1)* — commit b22babe
  - **Files**: `optional/study/.gitignore`, `optional/study/Package.swift`, `optional/study/Sources/StudyCore/StudySession.swift`, `optional/study/Sources/StudyCore/StudyStore.swift`, `optional/study/Tests/StudyChecks/main.swift`.
  - **Change**: Define a macOS 15 Swift package exposing StudyCore and its command-line checks. Use monotonic millisecond offsets, UTC at case start, participant classifications, pause gaps, application observations and selected-window clip references. Store JSON atomically per UUID with exclusive access to the local store and export UTF-8 activity CSV preserving observed and reviewed classifications. Recover interrupted cases through the last saved observation.
  - **Verify**: `swift run --build-system native --package-path optional/study --scratch-path optional/study/build StudyChecks`. Expected exit code 0.
  - **Done when**: Synthetic cases pass duration, pause, correction, clip attachment, CSV, persistence and recovery checks.
  - **Do not**: Add dependencies to Archive or infer task classifications from foreground activity.

- [x] T2 Build the macOS timing and window recording app. *(AC2)* — commit 016296c
  - **Files**: `optional/study/Package.swift`, `optional/study/Sources/AegisStudy/StudyApp.swift`, `optional/study/Sources/AegisStudy/StudyController.swift`, `optional/study/Sources/AegisStudy/StudyView.swift`, `optional/study/Sources/AegisStudy/WindowRecorder.swift`, `optional/study/Info.plist`, `optional/study/build-app.sh`.
  - **Change**: Use SwiftUI and AppKit to start and label an explicit session, observe foreground applications, pause on sleep or session switch, stop, review saved cases and export. Use the system single-window picker and ScreenCaptureKit to record and review explicitly selected silent clips. Build an ad hoc signed local application bundle.
  - **Verify**: `swift run --build-system native --package-path optional/study --scratch-path optional/study/build StudyChecks` and `sh optional/study/build-app.sh`. Both exit 0. The build command verifies the signature and prints the exact app path.
  - **Done when**: The app builds with its declared SDK requirements and the timing path remains available independently of clip state.
  - **Do not**: Add background login items, change screen permissions, sample keyboard input or capture microphone audio.

- [x] T3 Document and verify the synthetic workflow. *(AC3)* — commit 456a4ab
  - **Files**: `CONTEXT.md`, `conductor/product.md`, `conductor/tech-stack.md`, `optional/study/README.md`, `optional/study/fixtures/check_report.py`, `optional/study/fixtures/input.csv`, `optional/study/fixtures/expected.csv`, `optional/study/fixtures/verify.sh`.
  - **Change**: Introduce Archive and Study in the platform context. Document local build, timing, window selection and review. Include a deterministic standard-library CLI that reads fictional expected and observed values and outputs the rows' review status. Include the exact expected output and a negative case.
  - **Verify**: `sh optional/study/fixtures/verify.sh`. Expected exit code 0.
  - **Done when**: The fictional exercise reproduces the reference report and a user can repeat the timed workflow using the saved guide.
  - **Do not**: Change Archive packaging or use real source data for the exercise.

- [ ] T4 Verify the native pilot. *(AC2, AC4)*
  - **Files**: This plan and the track evidence record.
  - **Change**: Use the recorded app bundle and an isolated local data directory. Exercise timing, pause, app switches, corrected labels and CSV against an independent clock. Exercise picker cancellation and explicit selected-window recording with a synthetic window where native permission and UI are available.
  - **Verify**: Run the native exercise in the Study guide and read back committed case intervals, CSV and any clip. Expected findings are recorded against AC2 and AC4 with the exact OS/build and any blocked permission outcome.
  - **Done when**: Timing reconciles with the independent clock and cancellation or denial leaves timing usable. For a successful video case, compare the media range to the case, verify sound is absent and reopen the clip.
  - **Do not**: Change persistent OS permission settings or record unrelated desktop content.
