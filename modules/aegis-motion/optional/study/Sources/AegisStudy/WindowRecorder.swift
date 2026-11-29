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
        var frameObserver: FirstWindowFrame?
        var startedMS: Int64?
        var cutoffMS: Int64?
        var streamStarted = false
        var firstFrameReady = false
        var writerAttached = false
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
        guard capture.writerAttached else {
            finish("Clip ended before recording began.")
            return
        }
        capture.cutoffMS = cutoffMS
        phase = .finishing
        // Let ScreenCaptureKit stop the stream and complete its recording output together.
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
        let firstFrame = FirstWindowFrame { [weak self] in self?.receivedFrame(for: id) }
        do {
            try stream.addStreamOutput(firstFrame, type: .screen, sampleHandlerQueue: firstFrame.queue)
        } catch {
            finish("Window frames could not be requested. \(error.localizedDescription)")
            return
        }
        capture.output = output
        capture.stream = stream
        capture.frameObserver = firstFrame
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
        attachWriterWhenReady(capture)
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

    private func receivedFrame(for id: UUID) {
        guard let capture, capture.id == id, phase == .starting else { return }
        capture.firstFrameReady = true
        attachWriterWhenReady(capture)
    }

    private func attachWriterWhenReady(_ capture: Capture) {
        guard capture.streamStarted, capture.firstFrameReady, !capture.writerAttached,
              let output = capture.output, let stream = capture.stream else { return }
        // A suspended or blank first sample must not reach the file writer.
        do {
            try stream.addRecordingOutput(output)
            capture.writerAttached = true
        } catch {
            finish("The clip writer could not start. \(error.localizedDescription)")
        }
    }

    nonisolated func recordingOutputDidFinishRecording(_ recordingOutput: SCRecordingOutput) {
        let id = ObjectIdentifier(recordingOutput)
        Task { @MainActor in await self.recordingFinished(outputID: id) }
    }

    private func recordingFinished(outputID: ObjectIdentifier) async {
        guard let capture, let output = capture.output, ObjectIdentifier(output) == outputID else { return }
        let cutoff = capture.cutoffMS ?? offsetMS()
        phase = .finishing
        armDeadline(capture.id)
        stopStream(capture)
        let asset = AVURLAsset(url: capture.url)
        let measured = try? await durationMS(asset)
        guard self.capture?.id == capture.id else { return }
        guard let start = capture.startedMS, let cutoff,
              var length = measured, length > 0,
              cutoff > start,
              let fileSize = try? capture.url.resourceValues(forKeys: [.fileSizeKey]).fileSize,
              fileSize > 0 else {
            finish("No usable video was saved for this case.")
            return
        }
        if length > cutoff - start {
            do {
                length = try await boundVideo(asset, capture: capture, maximumMS: cutoff - start)
            } catch {
                if self.capture?.id == capture.id {
                    finish("The video exceeded the recording cutoff and could not be shortened. No clip was kept.")
                }
                return
            }
        }
        let clip = StudyClip(id: capture.id, startMS: start, endMS: start + length)
        guard addClip(capture.caseID, clip) else {
            finish("The clip was outside the observed case interval.")
            return
        }
        finish("Window clip saved.", keepFile: true)
    }

    private func durationMS(_ asset: AVURLAsset) async throws -> Int64 {
        let seconds = try await asset.load(.duration).seconds
        guard let length = Int64(exactly: (seconds * 1000).rounded(.up)) else {
            throw CocoaError(.fileReadCorruptFile)
        }
        return length
    }

    private func boundVideo(_ asset: AVURLAsset, capture: Capture, maximumMS: Int64) async throws -> Int64 {
        let temporary = capture.url.deletingPathExtension().appendingPathExtension("bounded.mp4")
        defer { try? FileManager.default.removeItem(at: temporary) }
        guard let exporter = AVAssetExportSession(asset: asset, presetName: AVAssetExportPresetHighestQuality) else {
            throw CocoaError(.fileWriteUnknown)
        }
        // Re-encode the permitted range so the result does not retain frames
        // from a later keyframe group outside the requested interval.
        exporter.timeRange = CMTimeRange(start: .zero, duration: CMTime(value: maximumMS, timescale: 1000))
        try await exporter.export(to: temporary, as: .mp4)
        let length = try await durationMS(AVURLAsset(url: temporary))
        guard self.capture?.id == capture.id, length > 0, length <= maximumMS else {
            throw CocoaError(.fileReadCorruptFile)
        }
        _ = try FileManager.default.replaceItemAt(capture.url, withItemAt: temporary)
        return length
    }

    nonisolated func recordingOutput(_ recordingOutput: SCRecordingOutput, didFailWithError error: any Error) {
        let id = ObjectIdentifier(recordingOutput)
        let detail = error.localizedDescription
        Task { @MainActor in
            guard let capture = self.capture, let output = capture.output,
                  ObjectIdentifier(output) == id else { return }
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
            guard let self, let capture = self.capture, capture.id == id else { return }
            if self.phase == .starting && !capture.firstFrameReady {
                self.finish("macOS supplied no usable window frames. Timing remains available.")
            } else {
                self.finish("Screen capture did not finish. No clip was attached.")
            }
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
            if capture.writerAttached, let output = capture.output {
                try? capture.stream?.removeRecordingOutput(output)
            }
            capture.stream?.stopCapture(completionHandler: nil)
            try? FileManager.default.removeItem(at: capture.url)
        }
        capture = nil
        notice = message
        phase = .idle
        onIdle()
    }
}

// Callbacks are serialized on queue and only the first complete frame is reported.
private final class FirstWindowFrame: NSObject, SCStreamOutput, @unchecked Sendable {
    let queue = DispatchQueue(label: "org.aegisarchive.study.first-window-frame")
    private let report: @MainActor @Sendable () -> Void
    private var reported = false

    init(report: @escaping @MainActor @Sendable () -> Void) {
        self.report = report
    }

    func stream(_ stream: SCStream, didOutputSampleBuffer sample: CMSampleBuffer, of type: SCStreamOutputType) {
        guard !reported, type == .screen, sample.isValid, sample.imageBuffer != nil,
              let attachments = CMSampleBufferGetSampleAttachmentsArray(sample, createIfNecessary: false)
                as? [[SCStreamFrameInfo: Any]],
              attachments.first?[.status] as? Int == SCFrameStatus.complete.rawValue else { return }
        reported = true
        Task { @MainActor [report] in report() }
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
