import AVKit
import StudyCore
import SwiftUI

// Select the property wrapper on toolchains whose SDK also declares a State macro.
typealias ViewState<Value> = SwiftUI.State<Value>

struct StudyView: View {
    @Bindable var controller: StudyController
    @ViewState private var correction: Correction?
    @ViewState private var preview: Preview?

    var body: some View {
        NavigationSplitView {
            List(selection: $controller.selectedID) {
                Section("Saved cases") {
                    ForEach(controller.cases) { session in
                        VStack(alignment: .leading, spacing: 3) {
                            Text(session.workflow)
                            Text(session.startedAt, format: .dateTime.month().day().hour().minute().second())
                                .font(.caption)
                                .foregroundStyle(.secondary)
                        }
                        .tag(session.id)
                    }
                    if controller.cases.isEmpty {
                        Text("Start a case to build a timeline.")
                            .foregroundStyle(.secondary)
                    }
                }
            }
            .navigationSplitViewColumnWidth(min: 190, ideal: 240)
        } detail: {
            ScrollView {
                VStack(alignment: .leading, spacing: 22) {
                    liveSession
                    if let notice = controller.notice {
                        Label(notice, systemImage: "info.circle")
                    }
                    if controller.needsSave {
                        Button("Retry saving case", action: controller.retrySave)
                    }
                    if let session = controller.selected {
                        Divider()
                        savedCase(session)
                    }
                }
                .padding(24)
                .frame(maxWidth: 900, alignment: .leading)
            }
        }
        .sheet(item: $correction) { edit in
            EditInterval(interval: edit.interval) { kind, label in
                controller.updateInterval(caseID: edit.caseID, startMS: edit.interval.startMS, kind: kind, label: label)
            }
        }
        .sheet(item: $preview) { clip in
            ClipPreview(url: clip.url)
        }
    }

    private var liveSession: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                VStack(alignment: .leading, spacing: 4) {
                    Text("Desktop study").font(.largeTitle.weight(.semibold))
                    if let current = controller.current {
                        Text(current.currentActivity.label)
                            .foregroundStyle(.secondary)
                            .accessibilityIdentifier("study-current-step")
                    }
                }
                Spacer()
                VStack(alignment: .trailing, spacing: 4) {
                    Label(controller.status, systemImage: controller.current?.state == .timing ? "stopwatch.fill" : "stopwatch")
                        .font(.callout.weight(.semibold))
                        .foregroundStyle(controller.current?.state == .timing ? Color.accentColor : Color.secondary)
                        .accessibilityIdentifier("study-status")
                    if controller.current != nil {
                        TimelineView(.periodic(from: .now, by: 0.1)) { _ in
                            Text(studyTime(controller.elapsedMS)).font(.title2.monospacedDigit())
                        }
                    }
                }
            }

            if controller.current == nil {
                TextField("Workflow", text: $controller.workflow, prompt: Text("Workflow name"))
                    .accessibilityIdentifier("study-workflow")
                Text("Timing records your step labels and foreground app changes.")
                    .font(.callout)
                    .foregroundStyle(.secondary)
            }
            HStack {
                TextField("Step", text: $controller.label, prompt: Text("Current step"))
                    .accessibilityIdentifier("study-step")
                activityPicker("Category", kind: $controller.category)
            }
            .disabled(controller.current?.state == .finished)

            HStack {
                switch controller.current?.state {
                case nil:
                    Button("Start case", action: controller.start)
                        .buttonStyle(.borderedProminent)
                        .disabled(controller.store == nil || controller.workflow.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                        .accessibilityIdentifier("study-start")
                case .timing:
                    Button("Mark step", action: controller.mark)
                        .buttonStyle(.borderedProminent)
                        .accessibilityIdentifier("study-mark")
                    Button("Pause") { controller.pause() }
                        .accessibilityIdentifier("study-pause")
                    stopButton
                case .paused:
                    Button("Resume", action: controller.resume)
                        .buttonStyle(.borderedProminent)
                        .accessibilityIdentifier("study-resume")
                    stopButton
                case .finished:
                    ProgressView().controlSize(.small).opacity(controller.needsSave ? 0 : 1)
                }
            }

            if controller.current != nil {
                HStack {
                    Label(controller.recorder.phase.title,
                          systemImage: controller.recorder.phase == .recording ? "record.circle.fill" : "macwindow")
                        .foregroundStyle(controller.recorder.phase == .recording ? Color.red : Color.secondary)
                        .accessibilityIdentifier("study-video-status")
                    Spacer()
                    switch controller.recorder.phase {
                    case .idle:
                        Button("Choose window…", action: controller.chooseWindow)
                            .disabled(controller.current?.state != .timing)
                            .accessibilityIdentifier("study-choose-window")
                    case .choosing:
                        Button("Cancel selection", action: controller.stopClip)
                    case .starting, .recording:
                        Button("Stop clip", action: controller.stopClip)
                            .accessibilityIdentifier("study-stop-clip")
                    case .finishing:
                        ProgressView().controlSize(.small)
                    }
                }
                .padding(10)
                .background(.quaternary, in: RoundedRectangle(cornerRadius: 8))
            }
            if let notice = controller.recorder.notice {
                Text(notice)
                    .foregroundStyle(.secondary)
                    .accessibilityIdentifier("study-video-note")
            }
        }
    }

    private var stopButton: some View {
        Button("Stop and save", action: controller.stop)
            .accessibilityIdentifier("study-stop")
    }

    private func savedCase(_ session: StudySession) -> some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                VStack(alignment: .leading, spacing: 4) {
                    Text(session.workflow).font(.title2.weight(.semibold))
                    Text(session.recovered ? "Recovered case" : "Saved case")
                        .foregroundStyle(.secondary)
                }
                Spacer()
                Button("Export workflow CSV…", action: controller.exportWorkflow)
                    .disabled(controller.current != nil)
                    .accessibilityIdentifier("study-export")
            }

            Grid(alignment: .leading, horizontalSpacing: 24, verticalSpacing: 5) {
                GridRow {
                    metric("Elapsed", session.checkpointMS)
                    ForEach(ActivityKind.allCases, id: \.self) { category in
                        metric(category.title, session.duration(for: category))
                    }
                }
            }

            Text("Timeline").font(.headline)
            ForEach(session.intervals) { interval in
                HStack {
                    Text(studyTime(interval.startMS)).monospacedDigit().foregroundStyle(.secondary)
                    Text(interval.activity.label)
                    Spacer()
                    Text(interval.activity.kind.title).foregroundStyle(.secondary)
                    Text(studyTime(interval.durationMS)).monospacedDigit()
                    if !interval.isGap {
                        Button("Edit…") {
                            correction = Correction(caseID: session.id, interval: interval)
                        }
                        .accessibilityLabel("Edit \(interval.activity.label)")
                    }
                }
                if interval.correction != nil {
                    Text("Observed as \(interval.observed.label) · \(interval.observed.kind.title)")
                        .font(.caption).foregroundStyle(.secondary)
                }
            }

            if !session.clips.isEmpty {
                Text("Window clips").font(.headline)
                ForEach(session.clips) { clip in
                    if let url = controller.store?.clipURL(caseID: session.id, clipID: clip.id) {
                        Button("Play \(studyTime(clip.startMS)) to \(studyTime(clip.endMS))") {
                            preview = Preview(id: clip.id, url: url)
                        }
                        .disabled(!FileManager.default.fileExists(atPath: url.path))
                    }
                }
            }

            if !session.applications.isEmpty {
                DisclosureGroup("Foreground applications (\(session.applications.count))") {
                    ForEach(Array(session.applications.enumerated()), id: \.offset) { _, entry in
                        LabeledContent(studyTime(entry.offsetMS), value: entry.name)
                    }
                }
            }
            if controller.relatedCases.count > 1 {
                DisclosureGroup("Compare \(controller.relatedCases.count) cases") {
                    ForEach(controller.relatedCases) { run in
                        VStack(alignment: .leading, spacing: 5) {
                            Text(run.startedAt, format: .dateTime.month().day().hour().minute().second())
                            if run.recovered { Text("Recovered case").font(.caption) }
                            HStack(spacing: 20) {
                                metric("Elapsed", run.checkpointMS)
                                ForEach(ActivityKind.allCases, id: \.self) { category in
                                    metric(category.title, run.duration(for: category))
                                }
                            }
                        }
                        .padding(.vertical, 5)
                    }
                }
            }
        }
    }

    private func metric(_ label: String, _ duration: Int64) -> some View {
        VStack(alignment: .leading, spacing: 3) {
            Text(label).font(.caption).foregroundStyle(.secondary)
            Text(studyTime(duration)).monospacedDigit()
        }
    }
}

private struct Correction: Identifiable {
    let caseID: UUID
    let interval: StudyInterval
    var id: Int64 { interval.id }
}

private struct Preview: Identifiable {
    let id: UUID
    let url: URL
}

private struct EditInterval: View {
    @Environment(\.dismiss) private var dismiss
    @ViewState private var label: String
    @ViewState private var kind: ActivityKind
    @ViewState private var saveFailed = false
    let apply: (ActivityKind, String) -> Bool

    init(interval: StudyInterval, apply: @escaping (ActivityKind, String) -> Bool) {
        _label = State(initialValue: interval.activity.label)
        _kind = State(initialValue: interval.activity.kind)
        self.apply = apply
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 15) {
            Text("Review activity").font(.headline)
            TextField("Step", text: $label)
            activityPicker("Category", kind: $kind)
            if saveFailed { Text("The change could not be saved.").foregroundStyle(.secondary) }
            HStack {
                Spacer()
                Button("Cancel") { dismiss() }.keyboardShortcut(.cancelAction)
                Button("Save") {
                    if apply(kind, label) { dismiss() } else { saveFailed = true }
                }
                .keyboardShortcut(.defaultAction)
            }
        }
        .padding(20)
        .frame(width: 380)
    }
}

private struct ClipPreview: View {
    @Environment(\.dismiss) private var dismiss
    @ViewState private var player: AVPlayer

    init(url: URL) {
        _player = State(initialValue: AVPlayer(url: url))
    }

    var body: some View {
        VStack(alignment: .trailing) {
            VideoPlayer(player: player).frame(minWidth: 580, minHeight: 340)
            Button("Done") { dismiss() }.keyboardShortcut(.cancelAction)
        }
        .padding()
        .onAppear { player.play() }
        .onDisappear { player.pause() }
    }
}

private func activityPicker(_ title: String, kind: Binding<ActivityKind>) -> some View {
    Picker(title, selection: kind) {
        ForEach(ActivityKind.allCases, id: \.self) { value in Text(value.title).tag(value) }
    }
    .fixedSize()
}

private func studyTime(_ milliseconds: Int64) -> String {
    let seconds = milliseconds / 1000
    return String(format: "%02lld:%02lld.%lld", seconds / 60, seconds % 60, (milliseconds % 1000) / 100)
}
