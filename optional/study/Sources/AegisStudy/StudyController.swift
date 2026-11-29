import AppKit
import Foundation
import Observation
import ScreenCaptureKit
import StudyCore
import UniformTypeIdentifiers

@MainActor
@Observable
final class StudyController {
    private(set) var store: StudyStore?
    private(set) var cases: [StudySession] = []
    private(set) var current: StudySession?
    private(set) var needsSave = false
    var selectedID: UUID?
    var workflow = "CSV exception exercise"
    var label = "Import"
    var category = ActivityKind.work
    var notice: String?
    let recorder = WindowRecorder()

    @ObservationIgnored private var clockStart: ContinuousClock.Instant?
    @ObservationIgnored private var workspaceObservers: [any NSObjectProtocol] = []

    init(arguments: [String]) {
        do {
            store = try StudyStore(root: Self.dataDirectory(arguments: arguments))
            try loadCases()
        } catch {
            notice = "Study could not open its data folder. \(error.localizedDescription)"
            store = nil
        }
        recorder.offsetMS = { [weak self] in self?.elapsedMS }
        recorder.addClip = { [weak self] caseID, clip in self?.attach(caseID: caseID, clip: clip) ?? false }
        recorder.onIdle = { [weak self] in self?.settleFinishedCase() }
    }

    var selected: StudySession? { cases.first { $0.id == selectedID } }
    var relatedCases: [StudySession] {
        guard let selected else { return [] }
        return cases.filter { $0.workflow == selected.workflow }
    }

    var elapsedMS: Int64 {
        guard let current, let clockStart, current.state != .finished else {
            return current?.checkpointMS ?? 0
        }
        let span = clockStart.duration(to: .now).components
        return span.seconds * 1000 + span.attoseconds / 1_000_000_000_000_000
    }

    var status: String {
        switch current?.state {
        case .timing: "Timing"
        case .paused: "Paused"
        case .finished: "Saving case"
        case nil: "Ready"
        }
    }

    func start() {
        let name = workflow.trimmingCharacters(in: .whitespacesAndNewlines)
        guard current == nil, !name.isEmpty, let store else { return }
        let start = ContinuousClock.now
        let session = StudySession(workflow: name, startedAt: .now, activity: activity)
        do {
            try store.save(session)
        } catch {
            notice = "The case could not start. \(error.localizedDescription)"
            return
        }
        notice = nil
        recorder.clearNotice()
        current = session
        clockStart = start
        beginObserving()
    }

    func mark() {
        let offset = elapsedMS
        if current?.mark(activity, at: offset) == true { saveCurrent() }
    }

    func pause(_ reason: String = "Paused") {
        let offset = elapsedMS
        guard current?.pause(reason, at: offset) == true else { return }
        stopObserving()
        recorder.stop(at: offset)
        saveCurrent()
    }

    func resume() {
        let offset = elapsedMS
        guard current?.resume(activity, at: offset) == true else { return }
        saveCurrent()
        beginObserving()
    }

    func stop() {
        let offset = elapsedMS
        guard current?.finish(at: offset) == true else { return }
        stopObserving()
        recorder.stop(at: offset)
        if recorder.phase == .idle {
            settleFinishedCase()
        } else {
            saveCurrent()
        }
    }

    func retrySave() {
        if current?.state == .finished {
            settleFinishedCase()
        } else {
            saveCurrent()
        }
    }

    func chooseWindow() {
        guard let store, let current, current.state == .timing else { return }
        let id = UUID()
        recorder.choose(caseID: current.id, clipID: id, url: store.clipURL(caseID: current.id, clipID: id))
    }

    func stopClip() { recorder.stop(at: elapsedMS) }

    func openClip(caseID: UUID, clipID: UUID) {
        guard let url = store?.clipURL(caseID: caseID, clipID: clipID),
              FileManager.default.fileExists(atPath: url.path) else {
            notice = "The saved clip file could not be found."
            return
        }
        let workspace = NSWorkspace.shared
        guard let player = workspace.urlForApplication(withBundleIdentifier: "com.apple.QuickTimePlayerX") else {
            notice = "QuickTime Player is unavailable. The clip is saved at \(url.path)."
            return
        }
        workspace.open([url], withApplicationAt: player, configuration: NSWorkspace.OpenConfiguration()) { [weak self] _, error in
            if let detail = error?.localizedDescription {
                Task { @MainActor in self?.notice = "The clip could not open. \(detail)" }
            }
        }
    }

    func recordWindow(_ window: SCWindow) {
        guard let store, let current, current.state == .timing else { return }
        let id = UUID()
        let path = store.clipURL(caseID: current.id, clipID: id)
        recorder.record(window: window, caseID: current.id, clipID: id, url: path)
    }

    func updateInterval(caseID: UUID, startMS: Int64, kind: ActivityKind, label: String) -> Bool {
        guard let store, let index = cases.firstIndex(where: { $0.id == caseID }) else { return false }
        var reviewed = cases[index]
        guard reviewed.correct(interval: startMS, to: StudyActivity(kind, label)) else { return false }
        do {
            try store.save(reviewed)
            cases[index] = reviewed
            notice = nil
            return true
        } catch {
            notice = "The correction could not be saved. \(error.localizedDescription)"
            return false
        }
    }

    func exportWorkflow() {
        let sessions = relatedCases
        guard current == nil, !sessions.isEmpty else { return }
        let panel = NSSavePanel()
        panel.allowedContentTypes = [.commaSeparatedText]
        panel.nameFieldStringValue = "study-activities.csv"
        guard panel.runModal() == .OK, let url = panel.url else { return }
        do {
            try Data(StudyExport.csv(for: sessions).utf8).write(to: url, options: .atomic)
            notice = "CSV saved with \(sessions.count) \(sessions.count == 1 ? "case" : "cases")."
        } catch {
            notice = "The CSV could not be saved. \(error.localizedDescription)"
        }
    }

    func prepareToQuit() -> Bool {
        stop()
        return current == nil && recorder.phase == .idle
    }

    private var activity: StudyActivity { StudyActivity(category, label) }

    private func beginObserving() {
        let workspace = NSWorkspace.shared
        let center = workspace.notificationCenter
        workspaceObservers.append(center.addObserver(
            forName: NSWorkspace.didActivateApplicationNotification, object: nil, queue: .main
        ) { [weak self] notification in
            guard let app = notification.userInfo?[NSWorkspace.applicationUserInfoKey] as? NSRunningApplication,
                  let name = app.localizedName ?? app.bundleIdentifier else { return }
            let bundleID = app.bundleIdentifier
            MainActor.assumeIsolated {
                self?.observe(name, bundleID: bundleID)
            }
        })
        for (name, reason) in [
            (NSWorkspace.willSleepNotification, "Computer slept"),
            (NSWorkspace.sessionDidResignActiveNotification, "Desktop session became inactive"),
        ] {
            workspaceObservers.append(center.addObserver(forName: name, object: nil, queue: .main) { [weak self] _ in
                MainActor.assumeIsolated { self?.pause(reason) }
            })
        }
        if let app = workspace.frontmostApplication, let name = app.localizedName ?? app.bundleIdentifier {
            observe(name, bundleID: app.bundleIdentifier)
        }
    }

    private func stopObserving() {
        let center = NSWorkspace.shared.notificationCenter
        for observer in workspaceObservers { center.removeObserver(observer) }
        workspaceObservers.removeAll()
    }

    private func observe(_ name: String, bundleID: String?) {
        guard current?.state == .timing else { return }
        let offset = elapsedMS
        if current?.observeApplication(name, bundleID: bundleID, at: offset) == true {
            saveCurrent()
        }
    }

    private func attach(caseID: UUID, clip: StudyClip) -> Bool {
        let offset = elapsedMS
        guard current?.id == caseID, current?.attach(clip, at: offset) == true else { return false }
        saveCurrent()
        return true
    }

    @discardableResult
    private func saveCurrent() -> Bool {
        guard let store, let current else { return false }
        do {
            try store.save(current)
            if needsSave { notice = nil }
            needsSave = false
            return true
        } catch {
            notice = "The latest case changes still need saving. \(error.localizedDescription)"
            needsSave = true
            return false
        }
    }

    private func settleFinishedCase() {
        guard recorder.phase == .idle, let current, current.state == .finished, saveCurrent() else { return }
        cases.insert(current, at: 0)
        selectedID = current.id
        self.current = nil
        clockStart = nil
    }

    private func loadCases() throws {
        guard let store else { return }
        let result = try store.load()
        var unreadable = result.unreadable
        var recovered = 0
        for var session in result.sessions {
            if session.state != .finished {
                session.finishInterruptedRun()
                do {
                    try store.save(session)
                    recovered += 1
                } catch {
                    unreadable += 1
                    continue
                }
            }
            cases.append(session)
        }
        selectedID = cases.first?.id
        if unreadable > 0 || recovered > 0 {
            notice = "Recovered \(recovered) interrupted cases. \(unreadable) case files could not be opened."
        }
    }

    private static func dataDirectory(arguments: [String]) throws -> URL {
        if let flag = arguments.firstIndex(of: "--data-directory") {
            guard arguments.indices.contains(flag + 1), arguments[flag + 1].hasPrefix("/") else {
                throw CocoaError(.fileReadInvalidFileName)
            }
            return URL(fileURLWithPath: arguments[flag + 1], isDirectory: true)
        }
        return try FileManager.default.url(
            for: .applicationSupportDirectory, in: .userDomainMask, appropriateFor: nil, create: true
        ).appendingPathComponent("Aegis/Study", isDirectory: true)
    }
}
