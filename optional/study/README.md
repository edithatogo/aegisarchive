# Aegis Study

Study is the optional Aegis module for timing and documenting desktop workflows. The first pilot follows one participant through repeated runs of a fictional CSV exception exercise. Build and native exercise results are recorded in the [Conductor track](../../conductor/tracks/aegis_desktop_study_20261127/index.md).

## Build and open

Use macOS 15 or later and Apple Command Line Tools or Xcode with Swift 6 and a macOS 15 or newer SDK. From the repository root:

```sh
aegis_study_app=$(sh optional/study/build-app.sh)
open "$aegis_study_app"
```

The build produces a locally signed app under `optional/study/build/`. Each build creates its own bundle. The script uses SwiftPM's native backend because the default SwiftBuild backend failed to initialise with the pilot's Command Line Tools.

## Record a case

1. Enter a workflow name, a step and a category. Select **Start case**. The timer and menu bar indicator show the case is active. Study records foreground app names and identifiers while timing.
2. Give the next step a label and category, then select **Mark step** at the transition. Use **Waiting** and **Interruption** for intervals you can identify. Choose **Unobserved** when you cannot classify the time.
3. Use **Pause** to stop observations, and **Resume** to start a new observed interval. The elapsed time includes the pause as a gap. A sleep or desktop-session switch also pauses the case.
4. For a demonstration, select **Choose window…** during timing and choose one window in the macOS picker. The clip is silent. **Stop clip** ends just the video. **Pause** and **Stop and save** also end video capture. You can continue timing after cancelling the picker.
5. Select **Stop and save** to open the saved case. Use **Edit…** to correct an interval's label or category. The recorded label remains visible in the case and CSV. **Window clips** lists video by its offsets in the case.
6. Reuse the workflow name on a later run to compare its cases. **Export workflow CSV…** exports the matching workflow, including case IDs, UTC start/end timestamps, elapsed milliseconds, reviewed and observed labels, and pause gaps.

Study writes local data under `~/Library/Application Support/Aegis/Study/`. Each UUID folder contains a `case.json` and any saved MP4 clips. After an interruption, Study closes an incomplete case at its latest saved observation and labels the result **Recovered case**. Video left without a finalized case reference remains in the data folder for manual recovery.

## Try the fictional workflow

Open [input.csv](fixtures/input.csv) in an editor or spreadsheet. Start a case labelled **Import**, then mark **Compare values** and **Export**. Compare the expected and observed amounts. The reference outcome is one row marked `REVIEW` and two marked `MATCH`. Use the same labels and workflow name on later runs.

The automation candidate is the comparison step. Its input is a CSV with unique item IDs and two integer values. Its output is a CSV with a `status` column for each input row. This command verifies the output against the frozen [reference CSV](fixtures/expected.csv) and checks that malformed input produces no report:

```sh
sh optional/study/fixtures/verify.sh
```

Use the repository-local Python 3.15 interpreter to generate the report for the fictional file:

```sh
.venv/bin/python optional/study/fixtures/check_report.py optional/study/fixtures/input.csv
```

## Check native timing and video

Open a disposable instance with an empty data folder:

```sh
aegis_study_data=$(mktemp -d)
open -n "$aegis_study_app" --args --data-directory "$aegis_study_data"
```

- Use a separate stopwatch for start, mark, pause, resume and stop. Compare each exported interval to the reference. Allow one second per manually aligned boundary and check the exact interval sum against the case elapsed value.
- Switch between the fictional input and the Study window while timing and while paused. Check the saved case for expected app observations and an empty observation range during the pause.
- Cancel the window picker once and continue marking time. In another run, choose the window containing the fictional input, record a short clip and pause. Check that the saved clip shows the chosen window, contains no audio and falls within the observed part of the case. Reopen the saved case and play the clip from its timeline.

The model checks use fixed elapsed offsets and run without recording the desktop:

```sh
swift run --build-system native --package-path optional/study --scratch-path optional/study/build StudyChecks
```
