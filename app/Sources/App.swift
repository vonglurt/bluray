// Blu-ray Archiver: one window for splitting SharedVM or Pictures into Blu-ray discs and burning them.
// bluray.py does the work; see docs/Blu-ray Archiver Guide.md.
import AppKit
import SwiftUI

@main
enum Entry {
    static func main() {
        if let dir = ProcessInfo.processInfo.environment["BLURAY_SNAPSHOT"], !dir.isEmpty {
            MainActor.assumeIsolated { Snapshot.run(dir: dir) }      // tests and the guide's pictures
        } else {
            BlurayApp.main()
        }
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate {
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
}

struct BlurayApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) private var delegate
    @StateObject private var model = AppModel()

    var body: some Scene {
        Window("Blu-ray Archiver", id: "main") {
            ContentView()
                .environmentObject(model)
                .onAppear { model.start() }
        }
        .defaultSize(width: 920, height: 860)
        .commands {
            CommandGroup(replacing: .newItem) {
                Button("Check Again") { Task { await model.refreshAll() } }
                    .keyboardShortcut("r")
                    .disabled(model.planning || model.busy)
                Divider()
                Button("Split SharedVM") { model.resetSource() }
                    .disabled(model.queueOverride == nil || model.busy)
                Button("Split Pictures") { Task { await model.split(Tool.pictures) } }
                    .disabled(model.splittingPictures || model.busy)
                Button("Split Another Folder…") { model.chooseSource() }
                    .disabled(model.busy)
                Divider()
                Button("Show Burned Folder") {
                    model.reveal([model.folders?.burned_dir ?? NSHomeDirectory() + "/Downloads/Burned"])
                }
                Button("Show Move Logs") { NSWorkspace.shared.open(Tool.logsDir) }
            }
            CommandGroup(replacing: .help) {
                Button("Blu-ray Archiver Guide") { NSWorkspace.shared.open(Tool.guide) }
            }
        }
    }
}
