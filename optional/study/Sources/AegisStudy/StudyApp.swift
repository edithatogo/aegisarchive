import AppKit
import SwiftUI

@main
struct StudyEntryPoint {
    @MainActor
    static func main() {
        let arguments = Array(CommandLine.arguments.dropFirst())
        if arguments.first == "--cli" {
            StudyCLI.run(Array(arguments.dropFirst()))
        } else {
            StudyApp.main()
        }
    }
}

struct StudyApp: App {
    @ViewState private var controller = StudyController(arguments: CommandLine.arguments)
    @NSApplicationDelegateAdaptor private var delegate: StudyAppDelegate
    @Environment(\.openWindow) private var openWindow

    var body: some Scene {
        Window("Aegis Study", id: "study") {
            StudyView(controller: controller)
                .frame(minWidth: 780, minHeight: 550)
                .onAppear {
                    delegate.canQuit = { [weak controller = controller] in controller?.prepareToQuit() ?? true }
                }
                .onDisappear { controller.pause("Study window closed") }
        }
        .defaultSize(width: 980, height: 730)

        MenuBarExtra {
            Button("Show Study") { openWindow(id: "study") }
            if controller.current?.state == .timing {
                Button("Mark current step", action: controller.mark)
                Button("Pause timing") { controller.pause() }
            }
            if controller.current?.state == .paused {
                Button("Resume timing", action: controller.resume)
            }
            if controller.current != nil {
                Button("Stop and save case", action: controller.stop)
            }
        } label: {
            let phase = controller.recorder.phase
            let recording = phase == .starting || phase == .recording || phase == .finishing
            Label(recording ? "Aegis Study \(phase.title)" : "Aegis Study \(controller.status)",
                  systemImage: recording ? "record.circle.fill" :
                      (controller.current?.state == .timing ? "stopwatch.fill" : "stopwatch"))
        }
    }
}

@MainActor
final class StudyAppDelegate: NSObject, NSApplicationDelegate {
    var canQuit: () -> Bool = { true }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        canQuit() ? .terminateNow : .terminateCancel
    }
}
