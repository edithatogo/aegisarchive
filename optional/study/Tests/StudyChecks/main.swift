import Foundation
import StudyCore

struct CheckFailure: Error, CustomStringConvertible {
    let description: String
}

func require(_ condition: Bool, _ message: String) throws {
    guard condition else { throw CheckFailure(description: message) }
}

func exerciseTimeline() throws -> StudySession {
    let importData = StudyActivity(.work, "Import")
    let wait = StudyActivity(.wait, "Generate")
    let start = Date(timeIntervalSince1970: 1_700_000_000)
    var session = StudySession(workflow: "=SUM(1,2)", startedAt: start, activity: importData)

    // Independent scripted reference: 1.2 s work, 2 s wait, 2 s paused, 0.8 s interruption, 1 s work.
    try require(session.observeApplication("Fixture", bundleID: "fixture.one", at: 0), "initial app")
    try require(!session.observeApplication("Fixture", bundleID: "fixture.one", at: 100), "deduplicate foreground")
    try require(session.observeApplication("Fixture", bundleID: "fixture.two", at: 250), "distinct app identity")
    try require(session.mark(wait, at: 1_200), "mark wait")
    try require(!session.mark(importData, at: 1_199), "discard stale transition")
    try require(session.pause("Paused", at: 3_200), "pause")
    try require(!session.observeApplication("Outside session", at: 3_900), "discard app while paused")
    try require(!session.mark(importData, at: 4_000), "discard mark while paused")
    try require(session.resume(StudyActivity(.interruption, "Call"), at: 5_200), "resume")
    try require(session.observeApplication("Fixture", bundleID: "fixture.two", at: 5_200), "app after pause")
    try require(session.mark(StudyActivity(.work, "Review"), at: 6_000), "mark review")
    try require(session.finish(at: 7_000), "finish")
    try require(!session.observeApplication("After session", at: 7_001), "discard app after stop")
    try require(session.applications.map(\.offsetMS) == [0, 250, 5_200], "retained application offsets")
    try require(session.intervals.map(\.durationMS) == [1_200, 2_000, 2_000, 800, 1_000], "partition")
    try require(session.intervals.map(\.isGap) == [false, false, true, false, false], "pause attribution")
    let totals = ActivityKind.allCases.map { session.duration(for: $0) }
    try require(totals == [2_200, 2_000, 800, 2_000] && totals.reduce(0, +) == 7_000, "duration totals")

    let clip = StudyClip(id: UUID(), startMS: 500, endMS: 2_700)
    let overlap = StudyClip(id: UUID(), startMS: 3_100, endMS: 3_300)
    try require(session.attach(clip, at: 7_000), "within-case clip")
    try require(!session.attach(clip, at: 7_000), "duplicate clip")
    try require(!session.attach(overlap, at: 7_000), "clip crossed pause")
    try require(!session.correct(interval: 3_200, to: importData), "gap stays unobserved")
    try require(session.correct(interval: 0, to: StudyActivity(.wait, "Reviewed, \"import\"\nrows")), "review edit")
    try require(session.intervals[0].observed == importData, "preserve observed value on edit")
    try require(session.duration(for: .work) == 1_000, "review recomputes category totals")

    let csv = StudyExport.csv(for: [session])
    try require(csv.contains(",\"'=SUM(1,2)\","), "guard spreadsheet workflow")
    try require(csv.contains("2023-11-14T22:13:20.000Z,2023-11-14T22:13:21.200Z,1200"), "export absolute time")
    try require(csv.contains("\"Reviewed, \"\"import\"\"\nrows\",wait,Import,work,participant,complete"), "CSV and provenance")
    try require(csv.contains("Paused,unobserved,Paused,unobserved,gap,complete"), "include pause in CSV")
    return session
}

func exerciseStore(_ completed: StudySession) throws {
    let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
    defer { try? FileManager.default.removeItem(at: root) }
    let store = try StudyStore(root: root)
    do {
        _ = try StudyStore(root: root)
        throw CheckFailure(description: "duplicate writer opened the same store")
    } catch StudyStoreError.alreadyOpen {
        // An existing writer keeps its checkpoint.
    }

    try store.save(completed)
    let clip = completed.clips[0]
    let path = store.clipURL(caseID: completed.id, clipID: clip.id)
    try require(path.lastPathComponent == clip.id.uuidString + ".mp4", "stable case-relative clip path")
    var interrupted = StudySession(
        workflow: "Fixture", startedAt: completed.startedAt.addingTimeInterval(10),
        activity: StudyActivity(.work, "Import")
    )
    interrupted.observeApplication("Fixture", at: 700)
    try store.save(interrupted)
    let corrupt = root.appendingPathComponent(UUID().uuidString, isDirectory: true)
    try FileManager.default.createDirectory(at: corrupt, withIntermediateDirectories: false)
    try Data("broken".utf8).write(to: corrupt.appendingPathComponent("case.json"))
    let firstRead = try store.load()
    try require(firstRead.sessions == [interrupted, completed] && firstRead.unreadable == 1, "reload and isolate corruption")
    interrupted = firstRead.sessions[0]
    interrupted.finishInterruptedRun()
    try require(interrupted.recovered && interrupted.state == .finished, "recover interrupted case")
    try require(interrupted.intervals[0].durationMS == 700, "stop recovery at checkpoint")
    try store.save(interrupted)
    let recovered = try store.load()
    try require(recovered.sessions == [interrupted, completed], "recovered case retained")
    let export = StudyExport.csv(for: recovered.sessions)
    try require(export.contains(",participant,recovered\r\n"), "recovery visible in CSV")
    try require(export.contains(interrupted.id.uuidString) && export.contains(completed.id.uuidString), "separate case IDs")

    var instant = StudySession(
        workflow: "Fixture", startedAt: Date(), activity: StudyActivity(.work, "Instant")
    )
    try require(instant.finish(at: 0), "instant run should close")
    try require(instant.intervals.count == 1 && instant.intervals[0].durationMS == 0, "export instant case")
}

do {
    let completed = try exerciseTimeline()
    try exerciseStore(completed)
    print("Study checks passed: timeline, pause, correction, CSV, clip range, storage and interrupted case recovery")
} catch {
    FileHandle.standardError.write(Data("Study checks failed: \(error)\n".utf8))
    exit(1)
}
