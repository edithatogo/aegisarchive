# Aegis Study macOS pilot

One participant records repeated runs of a synthetic CSV exception workflow and identifies a step with predictable inputs and outputs. Aegis is the platform. Archive handles web capture, mapping, search and replay. Study is an optional native module with its own local session files.

- **R1** Start, mark, pause, resume, stop and reopen a case. Record app changes as context and use participant labels for work, waiting and interruptions. Show time without observations explicitly. Keep original labels alongside corrections.
- **R2** Start in timing mode. Offer an explicit system choice of one window for each video clip. Keep a recording indicator visible. Stop the clip on pause or stop and associate finalized video with its case and session offsets. Timing remains usable after cancellation, permission denial and recording failure. [Apple picker and stream documentation](https://developer.apple.com/documentation/screencapturekit/sccontentsharingpicker)
- **R3** Compare completed cases for the same workflow. Export time intervals as UTF-8 CSV with a case ID, UTC timestamps and measured duration. Use an included fictional input and expected output to verify one independently runnable automation step.
- **R4** Keep Study data and its native SDK requirements within the optional module. Archive retains its existing names, launchers, runtime and WARC/CDX interfaces.
- **R5** Provide discoverable, documented, machine-readable CLI routes for the substantive operations in both Aegis modules. Verify them without opening or automating a UI. Preserve OS-owned permissions and the native station's storage and acquisition guards.

## Acceptance

- **AC1** Inject independent timestamp offsets for a synthetic case. Intervals reconcile to its elapsed time, pause creates a gap, and app observations during a gap are discarded. Verify storage round-trip, interrupted checkpoint recovery and review/export provenance.
- **AC2** Build and verify the native macOS 15+ app bundle. Confirm timing mode, the single-window picker, clip lifecycle and final data readback in a disposable interactive run. Record each permission outcome separately.
- **AC3** The automation exercise produces the expected bytes on the fictional file and rejects malformed input before output. Document how to repeat the study and check the resulting cases.
- **AC4** Compare an interactive run against an independent stopwatch. Record the reason for any unexercised native acceptance, including permissions that require participant action.
- **AC5** A CLI client can start, label, pause, resume, stop, review and export a Study case, discover and explicitly record an already permitted window, and locate its finalized clip.
- **AC6** An Archive CLI client can select and validate profiles, start and control capture, discover and resume a compatible saved capture, obtain its progress, coverage and diagnostic exports, and search or extract saved records offline. Bind the commands to the existing capture and replay implementations.

## Gates

Local implementation checks precede interactive qualification. G1 records separate authority to push. Record the tested OS and saved artefacts before describing native qualification.
