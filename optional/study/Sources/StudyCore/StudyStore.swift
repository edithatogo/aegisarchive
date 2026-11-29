import Darwin
import Foundation

public enum StudyStoreError: LocalizedError {
    case alreadyOpen
    case invalidSession

    public var errorDescription: String? {
        switch self {
        case .alreadyOpen: "Another copy of Study has this data folder open."
        case .invalidSession: "The case file has an unsupported format or inconsistent timeline."
        }
    }
}

public final class StudyStore {
    public let root: URL
    private let lock: Int32
    private let files = FileManager.default

    public init(root: URL) throws {
        self.root = root
        try FileManager.default.createDirectory(
            at: root, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700]
        )
        let path = root.appendingPathComponent(".lock").path
        let descriptor = Darwin.open(path, O_WRONLY | O_CREAT | O_NOFOLLOW | O_CLOEXEC, 0o600)
        guard descriptor >= 0 else { throw POSIXError(POSIXErrorCode(rawValue: errno) ?? .EIO) }
        guard flock(descriptor, LOCK_EX | LOCK_NB) == 0 else {
            let failure = errno
            Darwin.close(descriptor)
            if failure == EWOULDBLOCK {
                throw StudyStoreError.alreadyOpen
            }
            throw POSIXError(POSIXErrorCode(rawValue: failure) ?? .EIO)
        }
        lock = descriptor
    }

    deinit { Darwin.close(lock) }

    public func clipURL(caseID: UUID, clipID: UUID) -> URL {
        directory(for: caseID).appendingPathComponent(clipID.uuidString + ".mp4")
    }

    public func save(_ session: StudySession) throws {
        guard session.isConsistent else { throw StudyStoreError.invalidSession }
        let folder = directory(for: session.id)
        try files.createDirectory(
            at: folder, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700]
        )
        let attributes = try folder.resourceValues(forKeys: [.isDirectoryKey, .isSymbolicLinkKey])
        guard attributes.isDirectory == true, attributes.isSymbolicLink != true else {
            throw StudyStoreError.invalidSession
        }
        let encoder = JSONEncoder()
        encoder.dateEncodingStrategy = .millisecondsSince1970
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        try encoder.encode(session).write(to: folder.appendingPathComponent("case.json"), options: .atomic)
    }

    public func load() throws -> (sessions: [StudySession], unreadable: Int) {
        let folders = try files.contentsOfDirectory(
            at: root, includingPropertiesForKeys: [.isDirectoryKey, .isSymbolicLinkKey],
            options: .skipsHiddenFiles
        )
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .millisecondsSince1970
        var sessions: [StudySession] = []
        var unreadable = 0
        for folder in folders {
            guard let id = UUID(uuidString: folder.lastPathComponent) else { continue }
            do {
                let attrs = try folder.resourceValues(forKeys: [.isDirectoryKey, .isSymbolicLinkKey])
                guard attrs.isDirectory == true, attrs.isSymbolicLink != true else {
                    throw StudyStoreError.invalidSession
                }
                let file = folder.appendingPathComponent("case.json")
                guard try file.resourceValues(forKeys: [.isSymbolicLinkKey]).isSymbolicLink != true else {
                    throw StudyStoreError.invalidSession
                }
                let session = try decoder.decode(StudySession.self, from: Data(contentsOf: file))
                guard session.id == id, session.isConsistent else { throw StudyStoreError.invalidSession }
                sessions.append(session)
            } catch {
                unreadable += 1
            }
        }
        return (sessions.sorted { $0.startedAt > $1.startedAt }, unreadable)
    }

    private func directory(for id: UUID) -> URL {
        root.appendingPathComponent(id.uuidString, isDirectory: true)
    }
}
