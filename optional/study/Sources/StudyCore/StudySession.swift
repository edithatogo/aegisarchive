import Foundation

public enum ActivityKind: String, Codable, CaseIterable, Sendable {
    case work, wait, interruption, unobserved

    public var title: String {
        switch self {
        case .work: "Work"
        case .wait: "Waiting"
        case .interruption: "Interruption"
        case .unobserved: "Unobserved"
        }
    }
}

public struct StudyActivity: Codable, Equatable, Sendable {
    public let kind: ActivityKind
    public let label: String

    public init(_ kind: ActivityKind, _ label: String) {
        let trimmed = label.trimmingCharacters(in: .whitespacesAndNewlines)
        self.kind = kind
        self.label = trimmed.isEmpty ? kind.title : trimmed
    }
}

public struct StudyInterval: Codable, Identifiable, Equatable, Sendable {
    public var id: Int64 { startMS }
    public let startMS: Int64
    public let endMS: Int64
    public let observed: StudyActivity
    public let isGap: Bool
    public fileprivate(set) var correction: StudyActivity?

    public var activity: StudyActivity { correction ?? observed }
    public var durationMS: Int64 { endMS - startMS }
}

public struct ApplicationObservation: Codable, Equatable, Sendable {
    public let offsetMS: Int64
    public let name: String
    public let bundleID: String?
}

public struct StudyClip: Codable, Identifiable, Equatable, Sendable {
    public let id: UUID
    public let startMS: Int64
    public let endMS: Int64

    public init(id: UUID, startMS: Int64, endMS: Int64) {
        self.id = id
        self.startMS = startMS
        self.endMS = endMS
    }
}

public struct StudySession: Codable, Identifiable, Equatable, Sendable {
    public enum State: String, Codable, Sendable {
        case timing, paused, finished
    }

    public let id: UUID
    public let version: Int
    public let workflow: String
    public let startedAt: Date
    public private(set) var state: State = .timing
    public private(set) var checkpointMS: Int64 = 0
    public private(set) var recovered = false
    public private(set) var intervals: [StudyInterval] = []
    public private(set) var applications: [ApplicationObservation] = []
    public private(set) var clips: [StudyClip] = []
    public private(set) var currentActivity: StudyActivity
    private var currentStartMS: Int64 = 0
    private var lastApp: String?

    public init(workflow: String, startedAt: Date, activity: StudyActivity, id: UUID = UUID()) {
        self.id = id
        self.version = 1
        self.workflow = workflow
        self.startedAt = startedAt
        self.currentActivity = activity
    }

    @discardableResult
    public mutating func mark(_ activity: StudyActivity, at offsetMS: Int64) -> Bool {
        guard state == .timing, offsetMS >= checkpointMS else { return false }
        closeInterval(at: offsetMS)
        currentActivity = activity
        return true
    }

    @discardableResult
    public mutating func observeApplication(_ name: String, bundleID: String? = nil, at offsetMS: Int64) -> Bool {
        let identity = bundleID ?? name
        guard state == .timing, offsetMS >= checkpointMS, !name.isEmpty, identity != lastApp else {
            return false
        }
        applications.append(ApplicationObservation(offsetMS: offsetMS, name: name, bundleID: bundleID))
        lastApp = identity
        checkpointMS = offsetMS
        return true
    }

    @discardableResult
    public mutating func pause(_ reason: String, at offsetMS: Int64) -> Bool {
        guard state == .timing, offsetMS >= checkpointMS else { return false }
        closeInterval(at: offsetMS)
        state = .paused
        currentActivity = StudyActivity(.unobserved, reason)
        lastApp = nil
        return true
    }

    @discardableResult
    public mutating func resume(_ activity: StudyActivity, at offsetMS: Int64) -> Bool {
        guard state == .paused, offsetMS >= checkpointMS else { return false }
        closeInterval(at: offsetMS)
        state = .timing
        currentActivity = activity
        return true
    }

    @discardableResult
    public mutating func finish(at offsetMS: Int64) -> Bool {
        guard state != .finished, offsetMS >= checkpointMS else { return false }
        closeInterval(at: offsetMS)
        if intervals.isEmpty {
            intervals.append(StudyInterval(
                startMS: 0, endMS: 0, observed: currentActivity, isGap: state == .paused
            ))
        }
        state = .finished
        lastApp = nil
        return true
    }

    public mutating func finishInterruptedRun() {
        if finish(at: checkpointMS) {
            recovered = true
        }
    }

    @discardableResult
    public mutating func correct(interval startMS: Int64, to activity: StudyActivity) -> Bool {
        guard state == .finished,
              let index = intervals.firstIndex(where: { $0.startMS == startMS }),
              !intervals[index].isGap else { return false }
        intervals[index].correction = activity == intervals[index].observed ? nil : activity
        return true
    }

    @discardableResult
    public mutating func attach(_ clip: StudyClip, at offsetMS: Int64) -> Bool {
        let upperBound = state == .timing ? max(checkpointMS, offsetMS) : checkpointMS
        guard clip.startMS >= 0, clip.endMS > clip.startMS,
              clip.endMS <= upperBound, !clips.contains(where: { $0.id == clip.id }),
              !intervals.contains(where: { $0.isGap && $0.startMS < clip.endMS && $0.endMS > clip.startMS })
        else { return false }
        clips.append(clip)
        if state == .timing {
            checkpointMS = upperBound
        }
        return true
    }

    public func duration(for kind: ActivityKind) -> Int64 {
        intervals.filter { $0.activity.kind == kind }.reduce(0) { $0 + $1.durationMS }
    }

    private mutating func closeInterval(at offsetMS: Int64) {
        if offsetMS > currentStartMS {
            intervals.append(StudyInterval(
                startMS: currentStartMS, endMS: offsetMS, observed: currentActivity, isGap: state == .paused
            ))
        }
        currentStartMS = offsetMS
        checkpointMS = offsetMS
    }

    var isConsistent: Bool {
        guard version == 1, checkpointMS >= 0, currentStartMS <= checkpointMS else { return false }
        var boundary: Int64 = 0
        for interval in intervals {
            guard interval.startMS == boundary, interval.endMS >= boundary,
                  interval.endMS <= checkpointMS else { return false }
            boundary = interval.endMS
        }
        return boundary == currentStartMS && (state != .finished || currentStartMS == checkpointMS)
    }
}

public enum StudyExport {
    public static func csv(for sessions: [StudySession]) -> String {
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        var rows = [
            "case_id,workflow,started_at_utc,ended_at_utc,duration_ms,activity,category,observed_activity,observed_category,source,case_status"
        ]
        for session in sessions where session.state == .finished {
            for interval in session.intervals {
                let start = session.startedAt.addingTimeInterval(Double(interval.startMS) / 1000)
                let end = session.startedAt.addingTimeInterval(Double(interval.endMS) / 1000)
                let fields = [
                    session.id.uuidString, spreadsheetText(session.workflow),
                    formatter.string(from: start), formatter.string(from: end), String(interval.durationMS),
                    spreadsheetText(interval.activity.label), interval.activity.kind.rawValue,
                    spreadsheetText(interval.observed.label), interval.observed.kind.rawValue,
                    interval.isGap ? "gap" : "participant", session.recovered ? "recovered" : "complete",
                ]
                rows.append(fields.map(escape).joined(separator: ","))
            }
        }
        return rows.joined(separator: "\r\n") + "\r\n"
    }

    private static func spreadsheetText(_ value: String) -> String {
        let trimmed = value.trimmingCharacters(in: .whitespacesAndNewlines)
        if value.first == "\t" || value.first == "\r"
            || trimmed.first.map({ "=+-@".contains($0) }) == true {
            return "'" + value
        }
        return value
    }

    private static func escape(_ value: String) -> String {
        if value.rangeOfCharacter(from: CharacterSet(charactersIn: ",\"\r\n")) != nil {
            return "\"" + value.replacingOccurrences(of: "\"", with: "\"\"") + "\""
        }
        return value
    }
}
