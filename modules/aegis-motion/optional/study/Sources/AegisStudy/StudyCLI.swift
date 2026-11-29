import AppKit
import CoreGraphics
import Foundation
@preconcurrency import ScreenCaptureKit
import StudyCore

private struct Request: Decodable {
    let id: String?
    let command: String
    let workflow: String?
    let label: String?
    let category: ActivityKind?
    let caseId: UUID?
    let startMs: Int64?
    let ownerBundleId: String?
    let windowId: UInt32?
    let output: String?
}

private struct LiveStatus: Encodable {
    let state: String
    let caseId: UUID?
    let elapsedMs: Int64
    let activity: StudyActivity?
    let clipState: WindowRecorder.Phase.RawValue
    let needsSave: Bool
    let notice: String?
    let clipNotice: String?
}

private struct CaseSummary: Encodable {
    let caseId: UUID
    let workflow: String
    let startedAt: Date
    let elapsedMs: Int64
    let durationsMs: [String: Int64]
    let recovered: Bool

    init(_ study: StudySession) {
        caseId = study.id
        workflow = study.workflow
        startedAt = study.startedAt
        elapsedMs = study.checkpointMS
        durationsMs = Dictionary(uniqueKeysWithValues: ActivityKind.allCases.map { ($0.rawValue, study.duration(for: $0)) })
        recovered = study.recovered
    }
}

private struct WindowChoice: Encodable {
    let windowId: UInt32
    let ownerBundleId: String
    let title: String?
}

private struct Media: Encodable {
    let clip: StudyClip
    let path: String
    let exists: Bool
}

private struct Response: Encodable {
    let id: String?
    var ok = true
    var error: CommandError?
    var status: LiveStatus?
    var cases: [CaseSummary]?
    var record: StudySession?
    var windows: [WindowChoice]?
    var clips: [Media]?
    var csv: String?
    var output: String?
    var commands: [String]?
}

private struct CommandError: Error, Encodable {
    let code: String
    let message: String

    init(_ code: String, _ message: String) {
        self.code = code
        self.message = message
    }
}

@MainActor
final class StudyCLI {
    private static let commands = [
        "help", "status", "start", "mark", "pause", "resume", "stop", "retry-save",
        "cases", "case", "edit", "export", "clips", "windows", "record", "stop-clip", "quit",
    ]

    private static let usage = """
    Usage:
      AegisStudy --cli [--data-directory /absolute/path] --stdio
      AegisStudy --cli [--data-directory /absolute/path] --request '<JSON object>'
      AegisStudy --cli --help

    Send one JSON object per line with "command" and optional string "id".
    Replies are JSON and echo the id. Read the Study README for command fields.
    Commands: \(commands.joined(separator: ", ")).
    Live timing and recording commands require --stdio. EOF ends the current case.
    Window recording uses an existing macOS Screen Recording permission.
    """

    private let controller: StudyController
    private let encode = JSONEncoder()
    private let decode = JSONDecoder()
    private var closing = false

    private init(arguments: [String]) {
        controller = StudyController(arguments: arguments)
        encode.dateEncodingStrategy = .millisecondsSince1970
        encode.keyEncodingStrategy = .convertToSnakeCase
        encode.outputFormatting = [.sortedKeys, .withoutEscapingSlashes]
        decode.keyDecodingStrategy = .convertFromSnakeCase
    }

    static func run(_ arguments: [String]) {
        if arguments.isEmpty || arguments == ["--help"] || arguments == ["-h"] {
            print(usage)
            return
        }
        var args = arguments
        var storage: [String] = []
        if let flag = args.firstIndex(of: "--data-directory"), flag + 1 < args.count {
            storage = Array(args[flag...(flag + 1)])
            args.removeSubrange(flag...(flag + 1))
        }
        let persistent = args == ["--stdio"]
        let request = args.count == 2 && args.first == "--request" ? args[1] : nil
        guard persistent || request != nil else {
            FileHandle.standardError.write(Data((usage + "\n").utf8))
            exit(64)
        }

        let runner = StudyCLI(arguments: storage)
        let app = NSApplication.shared
        app.setActivationPolicy(.prohibited)
        let signals = [SIGINT, SIGTERM].map { reason in
            signal(reason, SIG_IGN)
            let source = DispatchSource.makeSignalSource(signal: reason, queue: .main)
            source.setEventHandler {
                Task { @MainActor in await runner.finish(code: 128 + reason) }
            }
            source.resume()
            return source
        }

        Task.detached {
            if let request {
                let result = await runner.respond(request, persistent: false)
                await runner.finish(code: result.success ? 0 : 1)
                return
            }
            while let line = readLine() {
                let result = await runner.respond(line, persistent: true)
                if result.quit { break }
            }
            await runner.finish(code: 0)
        }
        withExtendedLifetime(signals) { app.run() }
    }

    private nonisolated func respond(_ line: String, persistent: Bool) async -> (success: Bool, quit: Bool) {
        let (data, success, quit) = await prepareReply(line, persistent: persistent)
        if let data { FileHandle.standardOutput.write(data + Data([10])) }
        return (success, quit)
    }

    private func prepareReply(_ line: String, persistent: Bool) async -> (Data?, Bool, Bool) {
        var response = Response(id: nil)
        var wantsQuit = false
        do {
            guard line.utf8.count <= 256 * 1024 else {
                throw CommandError("invalid_request", "Request is larger than 256 KiB.")
            }
            let request: Request
            do {
                request = try decode.decode(Request.self, from: Data(line.utf8))
            } catch {
                throw CommandError("invalid_request", "Supply a command object with documented field types.")
            }
            response = Response(id: request.id)
            guard !closing else { throw CommandError("shutting_down", "Study is finishing the current case.") }
            try await execute(request, response: &response, persistent: persistent)
            wantsQuit = request.command == "quit"
        } catch let error as CommandError {
            response.ok = false
            response.error = error
        } catch {
            response.ok = false
            response.error = CommandError("operation_failed", error.localizedDescription)
        }
        return (try? encode.encode(response), response.ok, wantsQuit)
    }

    private func execute(_ request: Request, response: inout Response, persistent: Bool) async throws {
        if request.command == "help" {
            response.commands = Self.commands
            return
        }
        guard let store = controller.store else {
            throw CommandError("store_unavailable", controller.notice ?? "Study data folder is unavailable.")
        }
        let liveOnly = ["start", "mark", "pause", "resume", "stop", "retry-save", "record", "stop-clip", "quit"]
        if liveOnly.contains(request.command) && !persistent {
            throw CommandError("stdio_required", "Use --stdio for live commands.")
        }
        switch request.command {
        case "status":
            break
        case "start":
            guard controller.current == nil else { throw wrongState("Finish the current case first.") }
            let name = try requiredText(request.workflow, "workflow")
            let activity = try requiredActivity(request)
            controller.workflow = name
            apply(activity)
            controller.start()
            try checkSaved()
            guard controller.current != nil else {
                throw CommandError("start_failed", controller.notice ?? "The case did not start.")
            }
        case "mark":
            guard controller.current?.state == .timing else { throw wrongState("A timing case is required.") }
            apply(try requiredActivity(request))
            controller.mark()
            try checkSaved()
        case "pause":
            guard controller.current?.state == .timing else { throw wrongState("A timing case is required.") }
            controller.pause()
            await waitForClipToFinish()
            try checkSaved()
        case "resume":
            guard controller.current?.state == .paused else { throw wrongState("A paused case is required.") }
            if request.label != nil || request.category != nil { apply(try requiredActivity(request)) }
            controller.resume()
            try checkSaved()
        case "stop", "quit":
            let id = controller.current?.id
            if id == nil && request.command == "stop" { throw wrongState("There is no current case.") }
            controller.stop()
            await waitForClipToFinish()
            try checkSaved()
            response.record = controller.cases.first { $0.id == id }
        case "retry-save":
            controller.retrySave()
            try checkSaved()
        case "cases":
            response.cases = controller.cases.filter { request.workflow == nil || $0.workflow == request.workflow }
                .map(CaseSummary.init)
        case "case":
            response.record = try caseFor(request)
        case "edit":
            let record = try caseFor(request)
            let activity = try requiredActivity(request)
            guard let offset = request.startMs, record.intervals.contains(where: { $0.startMS == offset && !$0.isGap }) else {
                throw CommandError("invalid_interval", "Choose a recorded interval by start_ms.")
            }
            guard controller.updateInterval(caseID: record.id, startMS: offset, kind: activity.kind, label: activity.label) else {
                throw CommandError("save_failed", controller.notice ?? "The correction could not be saved.")
            }
            response.record = try caseFor(request)
        case "export":
            let name = try requiredText(request.workflow, "workflow")
            let cases = controller.cases.filter { $0.workflow == name }
            guard !cases.isEmpty else { throw CommandError("unknown_workflow", "No saved cases match that workflow.") }
            let csv = StudyExport.csv(for: cases)
            if let output = request.output {
                guard output.hasPrefix("/") else { throw CommandError("invalid_path", "Use an absolute output path.") }
                try Data(csv.utf8).write(to: URL(fileURLWithPath: output), options: .withoutOverwriting)
                response.output = output
            } else {
                response.csv = csv
            }
        case "clips":
            let record = try caseFor(request)
            response.clips = record.clips.map { clip in
                let path = store.clipURL(caseID: record.id, clipID: clip.id).path
                return Media(clip: clip, path: path, exists: FileManager.default.fileExists(atPath: path))
            }
        case "windows":
            let owner = try requiredText(request.ownerBundleId, "owner_bundle_id")
            response.windows = try await windows(owner: owner).map {
                WindowChoice(windowId: $0.windowID, ownerBundleId: owner, title: $0.title)
            }
        case "record":
            guard controller.current?.state == .timing, controller.recorder.phase == .idle else {
                throw wrongState("A timing case with no active clip is required.")
            }
            let owner = try requiredText(request.ownerBundleId, "owner_bundle_id")
            guard let id = request.windowId else { throw CommandError("missing_field", "Provide window_id.") }
            guard let window = try await windows(owner: owner).first(where: { $0.windowID == id }) else {
                throw CommandError("unknown_window", "The exact window and owner are no longer available.")
            }
            guard !closing else { throw CommandError("shutting_down", "Study is finishing the current case.") }
            controller.recordWindow(window)
            while controller.recorder.phase == .starting {
                try await Task.sleep(for: .milliseconds(40))
            }
            guard controller.recorder.phase == .recording else {
                throw CommandError("recording_failed", controller.recorder.notice ?? "Recording did not start.")
            }
        case "stop-clip":
            guard controller.recorder.phase != .idle else { throw wrongState("There is no active clip.") }
            let previousCount = controller.current?.clips.count ?? 0
            controller.stopClip()
            await waitForClipToFinish()
            try checkSaved()
            guard (controller.current?.clips.count ?? 0) > previousCount else {
                throw CommandError("recording_failed", controller.recorder.notice ?? "No clip was saved.")
            }
            response.record = controller.current
        default:
            throw CommandError("unknown_command", "Use help to list commands.")
        }
        response.status = status()
    }

    private func windows(owner: String) async throws -> [SCWindow] {
        guard CGPreflightScreenCaptureAccess() else {
            throw CommandError("screen_permission_required", "macOS screen recording permission is required for this CLI host.")
        }
        return try await SCShareableContent.excludingDesktopWindows(true, onScreenWindowsOnly: true).windows
            .filter { $0.owningApplication?.bundleIdentifier == owner }
    }

    private func status() -> LiveStatus {
        LiveStatus(
            state: controller.current?.state.rawValue ?? "idle", caseId: controller.current?.id,
            elapsedMs: controller.elapsedMS, activity: controller.current?.currentActivity,
            clipState: controller.recorder.phase.rawValue, needsSave: controller.needsSave,
            notice: controller.notice, clipNotice: controller.recorder.notice
        )
    }

    private func caseFor(_ request: Request) throws -> StudySession {
        guard let id = request.caseId else { throw CommandError("missing_field", "Provide case_id.") }
        guard let result = controller.cases.first(where: { $0.id == id }) else {
            throw CommandError("unknown_case", "No saved case has the given ID.")
        }
        return result
    }

    private func requiredText(_ value: String?, _ field: String) throws -> String {
        guard let text = value?.trimmingCharacters(in: .whitespacesAndNewlines), !text.isEmpty else {
            throw CommandError("missing_field", "Provide \(field).")
        }
        return text
    }

    private func requiredActivity(_ request: Request) throws -> StudyActivity {
        guard let category = request.category else { throw CommandError("missing_field", "Provide category.") }
        return try StudyActivity(category, requiredText(request.label, "label"))
    }

    private func apply(_ activity: StudyActivity) {
        controller.label = activity.label
        controller.category = activity.kind
    }

    private func wrongState(_ message: String) -> CommandError { CommandError("invalid_state", message) }

    private func checkSaved() throws {
        if controller.needsSave {
            throw CommandError("save_failed", controller.notice ?? "The current case could not be written.")
        }
    }

    private func waitForClipToFinish() async {
        while controller.recorder.phase != .idle {
            try? await Task.sleep(for: .milliseconds(40))
        }
    }

    private func finish(code: Int32) async {
        guard !closing else { return }
        closing = true
        controller.stop()
        await waitForClipToFinish()
        if controller.needsSave {
            FileHandle.standardError.write(Data("Study ended before the latest checkpoint could be saved.\n".utf8))
            exit(1)
        }
        exit(code)
    }
}
