import AVFoundation
import Foundation
import Observation
@preconcurrency import ScreenCaptureKit
import StudyCore

@MainActor
@Observable
final class WindowRecorder: NSObject, SCStreamDelegate, SCRecordingOutputDelegate {
    enum Phase: String {
        case idle, choosing, starting, recording, finishing

        var title: String {
            switch self {
            case .idle: "Timing only"
            case .choosing: "Choose a window in the system picker"
            case .starting: "Starting clip"
            case .recording: "Recording window"
            case .finishing: "Finishing clip"
            }
        }
    }

    @MainActor
    private final class Capture {
        let caseID: UUID
        let id: UUID
        let url: URL
        var stream: SCStream?
        var output: SCRecordingOutput?
        var startedMS: Int64?
        var cutoffMS: Int64?
        var streamStarted = false
        var stopping = false

        init(caseID: UUID, id: UUID, url: URL) {
            self.caseID = caseID
            self.id = id
            self.url = url
        }
    }

    private(set) var phase = Phase.idle
    private(set) var notice: String?
    @ObservationIgnored var offsetMS: () -> Int64? = { nil }
    @ObservationIgnored var addClip: (UUID, StudyClip) -> Bool = { _, _ in false }
    @ObservationIgnored var onIdle: () -> Void = {}
    @ObservationIgnored private var capture: Capture?
    @ObservationIgnored private var selection: WindowSelection?
    @ObservationIgnored private var deadline: Task<Void, Never>?

    func clearNotice() { notice = nil }

    func choose(caseID: UUID, clipID: UUID, url: URL) {
        guard phase == .idle else { return }
        let picker = SCContentSharingPicker.shared
        let selected = WindowSelection(
            choose: { [weak self] filter in self?.begin(filter: filter, id: clipID) },
            abort: { [weak self] message in
                guard self?.capture?.id == clipID, self?.phase == .choosing else { return }
                self?.finish(message)
            }
        )
        capture = Capture(caseID: caseID, id: clipID, url: url)
        selection = selected
        notice = nil
        phase = .choosing
        var config = SCContentSharingPickerConfiguration()
        config.allowedPickerModes = [.singleWindow]
        config.allowsChangingSelectedContent = false
        picker.defaultConfiguration = config
        picker.maximumStreamCount = 1
        picker.add(selected)
        picker.isActive = true
        picker.present(using: .window)
    }

    func record(window: SCWindow, caseID: UUID, clipID: UUID, url: URL) {
        guard phase == .idle else { return }
        capture = Capture(caseID: caseID, id: clipID, url: url)
        notice = nil
        phase = .choosing
        begin(filter: SCContentFilter(desktopIndependentWindow: window), id: clipID)
    }

    func stop(at cutoffMS: Int64) {
        guard let capture, phase != .finishing else { return }
        if phase == .choosing {
            finish("Window selection cancelled.")
            return
        }
        capture.cutoffMS = cutoffMS
        phase = .finishing
        // Detach the writer at the timing boundary, including when stream startup is in flight.
        if let output = capture.output { try? capture.stream?.removeRecordingOutput(output) }
        stopStream(capture)
        armDeadline(capture.id)
    }

    private func begin(filter: SCContentFilter, id: UUID) {
        guard let capture, capture.id == id, phase == .choosing else { return }
        guard filter.style == .window else {
            finish("Choose a single window to record a clip.")
            return
        }
        if #available(macOS 15.2, *), filter.includedWindows.count != 1 {
            finish("Choose a single window to record a clip.")
            return
        }

        let size = filter.contentRect.size
        let pixelScale = CGFloat(filter.pointPixelScale)
        guard size.width.isFinite, size.height.isFinite, size.width > 0, size.height > 0,
              pixelScale.isFinite, pixelScale > 0 else {
            finish("The selected window could not be recorded.")
            return
        }
        let scale = min(pixelScale, 1920 / size.width, 1080 / size.height)
        let config = SCStreamConfiguration()
        config.width = max(2, Int(size.width * scale) / 2 * 2)
        config.height = max(2, Int(size.height * scale) / 2 * 2)
        config.minimumFrameInterval = CMTime(value: 1, timescale: 15)
        config.capturesAudio = false
        config.captureMicrophone = false
        config.ignoreShadowsSingleWindow = true

        let file = SCRecordingOutputConfiguration()
        file.outputURL = capture.url
        let output = SCRecordingOutput(configuration: file, delegate: self)
        let stream = SCStream(filter: filter, configuration: config, delegate: self)
        do {
            try stream.addRecordingOutput(output)
        } catch {
            finish("The clip writer could not start. \(error.localizedDescription)")
            return
        }
        capture.output = output
        capture.stream = stream
        phase = .starting
        armDeadline(id)
        let stopAbandoned: @MainActor @Sendable () -> Void = { [weak stream] in
            stream?.stopCapture(completionHandler: nil)
        }
        stream.startCapture { [weak self] error in
            let detail = error?.localizedDescription
            Task { @MainActor in
                guard let self, self.capture?.id == id else {
                    if detail == nil { stopAbandoned() }
                    return
                }
                self.streamStarted(id: id, error: detail)
            }
        }
    }

    private func streamStarted(id: UUID, error: String?) {
        guard let capture, capture.id == id else { return }
        if let error {
            finish("The window could not be recorded. \(error)")
            return
        }
        capture.streamStarted = true
        if phase == .finishing { stopStream(capture) }
    }

    private func stopStream(_ capture: Capture) {
        guard capture.streamStarted, !capture.stopping, let stream = capture.stream else { return }
        capture.stopping = true
        let id = capture.id
        stream.stopCapture { [weak self] error in
            guard let detail = error?.localizedDescription else { return }
            Task { @MainActor in
                guard self?.capture?.id == id else { return }
                self?.notice = "Screen capture reported a stop error. \(detail)"
            }
        }
    }

    nonisolated func recordingOutputDidStartRecording(_ recordingOutput: SCRecordingOutput) {
        let id = ObjectIdentifier(recordingOutput)
        Task { @MainActor in
            guard let capture = self.capture, let output = capture.output,
                  ObjectIdentifier(output) == id, self.phase == .starting else { return }
            capture.startedMS = self.offsetMS()
            self.deadline?.cancel()
            self.phase = .recording
        }
    }

    nonisolated func recordingOutputDidFinishRecording(_ recordingOutput: SCRecordingOutput) {
        let id = ObjectIdentifier(recordingOutput)
        let duration = recordingOutput.recordedDuration.seconds
        Task { @MainActor in self.recordingFinished(outputID: id, seconds: duration) }
    }

    private func recordingFinished(outputID: ObjectIdentifier, seconds: Double) {
        guard let capture, let output = capture.output, ObjectIdentifier(output) == outputID else { return }
        stopStream(capture)
        guard let start = capture.startedMS, let cutoff = capture.cutoffMS ?? offsetMS(),
              seconds.isFinite, seconds > 0,
              let length = Int64(exactly: (seconds * 1000).rounded()), length > 0,
              cutoff > start,
              let fileSize = try? capture.url.resourceValues(forKeys: [.fileSizeKey]).fileSize,
              fileSize > 0 else {
            finish("No usable video was saved for this case.")
            return
        }
        let end = start + min(length, cutoff - start)
        let clip = StudyClip(id: capture.id, startMS: start, endMS: end)
        guard addClip(capture.caseID, clip) else {
            finish("The clip was outside the observed case interval.")
            return
        }
        finish("Window clip saved.", keepFile: true)
    }

    nonisolated func recordingOutput(_ recordingOutput: SCRecordingOutput, didFailWithError error: any Error) {
        let id = ObjectIdentifier(recordingOutput)
        let detail = error.localizedDescription
        Task { @MainActor in
            guard let output = self.capture?.output, ObjectIdentifier(output) == id else { return }
            self.finish("Window recording stopped. \(detail)")
        }
    }

    nonisolated func stream(_ stream: SCStream, didStopWithError error: any Error) {
        let id = ObjectIdentifier(stream)
        let detail = error.localizedDescription
        Task { @MainActor in
            guard let capture = self.capture, let stream = capture.stream,
                  ObjectIdentifier(stream) == id else { return }
            if self.phase == .starting {
                self.finish("The window could not be recorded. \(detail)")
            } else {
                capture.cutoffMS = capture.cutoffMS ?? self.offsetMS()
                capture.stopping = true
                self.phase = .finishing
                self.armDeadline(capture.id)
            }
        }
    }

    private func armDeadline(_ id: UUID) {
        deadline?.cancel()
        deadline = Task { [weak self] in
            do { try await Task.sleep(for: .seconds(12)) } catch { return }
            guard self?.capture?.id == id else { return }
            self?.finish("Screen capture did not finish. No clip was attached.")
        }
    }

    private func finish(_ message: String, keepFile: Bool = false) {
        deadline?.cancel()
        deadline = nil
        if let selection {
            let picker = SCContentSharingPicker.shared
            picker.remove(selection)
            picker.isActive = false
        }
        selection = nil
        if let capture, !keepFile {
            if let output = capture.output { try? capture.stream?.removeRecordingOutput(output) }
            capture.stream?.stopCapture(completionHandler: nil)
            try? FileManager.default.removeItem(at: capture.url)
        }
        capture = nil
        notice = message
        phase = .idle
        onIdle()
    }
}

private final class WindowSelection: NSObject, SCContentSharingPickerObserver {
    let choose: @MainActor @Sendable (SCContentFilter) -> Void
    let abort: @MainActor @Sendable (String) -> Void

    init(
        choose: @escaping @MainActor @Sendable (SCContentFilter) -> Void,
        abort: @escaping @MainActor @Sendable (String) -> Void
    ) {
        self.choose = choose
        self.abort = abort
    }

    func contentSharingPicker(_ picker: SCContentSharingPicker, didUpdateWith filter: SCContentFilter, for stream: SCStream?) {
        guard stream == nil else { return }
        Task { @MainActor [choose] in choose(filter) }
    }

    func contentSharingPicker(_ picker: SCContentSharingPicker, didCancelFor stream: SCStream?) {
        guard stream == nil else { return }
        Task { @MainActor [abort] in abort("Window selection cancelled. Timing remains available.") }
    }

    func contentSharingPickerStartDidFailWithError(_ error: any Error) {
        let detail = error.localizedDescription
        Task { @MainActor [abort] in abort("The window picker is unavailable. \(detail)") }
    }
}
