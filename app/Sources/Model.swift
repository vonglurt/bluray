// What the window shows, and the actions behind its buttons. Every action is one bluray.py command.
import AppKit
import SwiftUI

struct Notice: Identifiable {
    enum Kind { case done, warning, failed, info }
    let id = UUID()
    var kind: Kind
    var title: String
    var detail: String = ""
    var reveal: [String] = []
}

struct PendingAdd: Identifiable {
    let id = UUID()
    var urls: [URL]
    var target: StagedFolder?          // nil = a new disc folder
}

@MainActor
final class AppModel: ObservableObject {
    @Published var drive: DriveReport?
    @Published var folders: FoldersReport?
    @Published var plan: PlanReport?
    @Published var planError: String?
    @Published var planStale = false               // files moved since this plan was made
    @Published var planning = false
    @Published var planProgress = ""
    @Published var planStarted: Date?
    @Published var foldersLoading = false
    @Published var foldersError: String?
    @Published var action: String?                 // a move in progress: Make / Add / Move Back
    @Published var actionProgress = ""
    @Published var actionStarted: Date?
    @Published var notice: Notice?
    @Published var adviceFolder: StagedFolder?    // a burn of this folder just failed: show what to try next
    @Published var includePartial = false
    @Published var queueOverride: String?
    @Published var sources: SourcesReport?        // what SharedVM and Pictures hold, for the suggestions
    @Published var pollDate = Date()               // when `drive` was last read (burn timers count from it)

    private var planRun: ToolRun?
    private var pollTimer: Timer?
    private var driveLoading = false
    private var started = false

    // MARK: derived

    var queuePath: String { queueOverride ?? plan?.queue ?? folders?.queue ?? Tool.sharedVM }
    var splittingPictures: Bool { Tool.samePath(queuePath, Tool.pictures) }
    /// The other folders with something to archive: shown when this one has no full disc.
    var otherSources: [SourceInfo] {
        (sources?.sources ?? []).filter { !$0.current && $0.exists && $0.error == nil && $0.files > 0 }
    }
    func source(_ path: String) -> SourceInfo? {
        sources?.sources.first { Tool.samePath($0.path, path) }
    }
    var queueName: String { URL(fileURLWithPath: queuePath).lastPathComponent }
    var queueArgs: [String] { queueOverride.map { ["--queue", $0] } ?? [] }
    var burning: [BurnRun] { drive?.burning ?? folders?.burning ?? [] }
    var busy: Bool { action != nil }

    func burnRun(for f: StagedFolder) -> BurnRun? {
        let path = URL(fileURLWithPath: f.folder).standardizedFileURL.path
        return burning.first { URL(fileURLWithPath: $0.folder).standardizedFileURL.path == path }
    }

    // MARK: loading

    func start() {
        guard !started else { return }
        started = true
        Task { await refreshAll() }
        pollTimer = Timer.scheduledTimer(withTimeInterval: 8, repeats: true) { [weak self] _ in
            Task { @MainActor in await self?.poll() }
        }
    }

    func refreshAll() async {
        async let a: Void = refreshDrive()
        async let b: Void = refreshFolders()
        async let c: Void = runPlan()
        async let d: Void = refreshSources()
        _ = await (a, b, c, d)
    }

    /// Quick (no measuring): how much SharedVM and Pictures hold, for the suggestions.
    func refreshSources() async {
        let r = await ToolRun().run(["sources", "--json"] + queueArgs)
        if r.ok, let s = try? JSONDecoder().decode(SourcesReport.self, from: r.out) { sources = s }
    }

    /// Quick: the drive, or the burn that is running. Never touches the drive during a burn.
    func refreshDrive() async {
        guard !driveLoading else { return }
        driveLoading = true
        defer { driveLoading = false }
        let r = await ToolRun().run(["drive", "--json"] + queueArgs)
        if r.ok, let d = try? JSONDecoder().decode(DriveReport.self, from: r.out) {
            let wasBurning = Set(burning.map(\.folder))
            drive = d
            pollDate = Date()
            // A burn just ended: its folder moved to Burned (or stayed, if it failed). Show that.
            let ended = wasBurning.subtracting(d.burning.map(\.folder))
            if !ended.isEmpty {
                await refreshFolders()
                // Still waiting, with a failure on record: the burn failed. Open the checklist.
                if let f = folders?.folders.first(where: { ended.contains($0.folder) && $0.failed?.advice != nil }) {
                    adviceFolder = f
                }
            }
        }
    }

    func refreshFolders() async {
        foldersLoading = true
        defer { foldersLoading = false }
        let r = await ToolRun().run(["folders", "--json"] + queueArgs)
        if r.ok, let f = try? JSONDecoder().decode(FoldersReport.self, from: r.out) {
            folders = f
            foldersError = nil
        } else {
            foldersError = r.message
        }
    }

    func runPlan() async {
        guard !planning else { return }
        planning = true
        planError = nil
        planProgress = "Starting…"
        planStarted = Date()
        let run = ToolRun()
        planRun = run
        let r = await run.run(["plan", "--json", "--items"] + queueArgs) { line in
            Task { @MainActor [weak self] in self?.planProgress = line }
        }
        planRun = nil
        planning = false
        planStarted = nil
        if r.ok {
            do {
                plan = try JSONDecoder().decode(PlanReport.self, from: r.out)
                planStale = false
            } catch {
                planError = "Couldn't read the plan: \(error)"
            }
        } else {
            planError = r.interrupted ? "Stopped. Click Check Again to measure the discs." : r.message
        }
    }

    func stopPlan() { planRun?.interrupt() }

    private func poll() async {
        guard NSApp.isActive || !burning.isEmpty else { return }
        await refreshDrive()
    }

    // MARK: actions that move files (one at a time)

    private func begin(_ what: String) async -> Bool {
        guard action == nil else { return false }
        action = what
        if planning {                          // a plan being measured would be out of date: stop it
            stopPlan()
            while planning { try? await Task.sleep(nanoseconds: 100_000_000) }
        }
        actionProgress = what
        actionStarted = Date()
        notice = nil
        return true
    }

    private func end() {
        action = nil
        actionStarted = nil
    }

    private func runAction(_ args: [String]) async -> ToolResult {
        await ToolRun().run(args) { line in
            Task { @MainActor [weak self] in self?.actionProgress = line }
        }
    }

    private func afterMove() async {
        planStale = true
        await refreshFolders()
        await refreshSources()
        await runPlan()
    }

    func makeDiscFolders(includePartial: Bool) async {
        guard await begin("Making disc folders…") else { return }
        let r = await runAction(["stage", "--json"] + (includePartial ? ["--include-partial"] : []) + queueArgs)
        end()
        if r.ok, let s = try? JSONDecoder().decode(StageResult.self, from: r.out) {
            let names = s.folders.map { URL(fileURLWithPath: $0).lastPathComponent }
            notice = Notice(kind: .done,
                            title: "Made \(plural(names.count, "disc folder")): \(names.joined(separator: ", ")). Nothing was burned.",
                            detail: s.text, reveal: s.folders)
        } else if r.status == 2 {
            notice = Notice(kind: .warning, title: "No disc folders were made.", detail: r.message)
        } else {
            notice = Notice(kind: .failed, title: "Making disc folders stopped with a problem.", detail: r.message)
        }
        await afterMove()
    }

    func add(_ urls: [URL], to target: StagedFolder?) async {
        guard await begin("Adding to \(target?.name ?? "a new disc folder")…") else { return }
        var args = ["add", "--json"] + urls.map(\.path) + queueArgs
        if let t = target { args += ["--to", t.folder] }
        let r = await runAction(args)
        end()
        if r.ok, let a = try? JSONDecoder().decode(AddResult.self, from: r.out) {
            notice = Notice(kind: .done, title: a.text.components(separatedBy: "\n").first ?? "Added.",
                            detail: a.text, reveal: [a.folder])
        } else {
            let lines = r.message.components(separatedBy: "\n")
            notice = Notice(kind: .warning, title: lines.first ?? "Nothing was added.",
                            detail: lines.dropFirst().joined(separator: "\n"))
        }
        await afterMove()
    }

    func moveBack(_ f: StagedFolder) async {
        guard await begin("Moving \(f.name) back to \(queueName)…") else { return }
        let r = await runAction(["unstage", f.folder] + queueArgs)
        end()
        if r.ok {
            notice = Notice(kind: .done, title: r.outText.components(separatedBy: "\n").first ?? "Moved back.",
                            detail: r.outText)
        } else {
            notice = Notice(kind: .failed, title: "Couldn't move \(f.name) back.", detail: r.message)
        }
        await afterMove()
    }

    func preview() async {
        guard await begin("Making the preview folder…") else { return }
        let r = await runAction(["preview", "--json"] + queueArgs)
        end()
        struct P: Decodable { var preview: String }
        if r.ok, let p = try? JSONDecoder().decode(P.self, from: r.out) {
            NSWorkspace.shared.open(URL(fileURLWithPath: p.preview))
            notice = Notice(kind: .info, title: "Opened the preview in Finder: aliases only, nothing moved. Select one and press Space to play it.")
        } else {
            notice = Notice(kind: .failed, title: "Couldn't make the preview.", detail: r.message)
        }
    }

    // MARK: burning (free: it doesn't move files until the burn has verified)

    func burnCheck(_ f: StagedFolder, progress: @escaping @Sendable (String) -> Void = { _ in }) async -> Result<BurnCheck, Error> {
        let r = await ToolRun().run(["burn", f.folder, "--dry-run", "--json"] + queueArgs, progress: progress)
        if r.ok, let c = try? JSONDecoder().decode(BurnCheck.self, from: r.out) { return .success(c) }
        return .failure(NSError(domain: "bluray", code: Int(r.status), userInfo: [NSLocalizedDescriptionKey: r.message]))
    }

    func startBurn(_ f: StagedFolder, speed: String, image: Bool = false) async -> String? {
        let r = await ToolRun().run(["burn", f.folder, "--speed", speed, "--terminal"] + (image ? ["--iso"] : []) + queueArgs)
        guard r.ok else { return r.message }
        notice = Notice(kind: .info,
                        title: "Burning \(f.name) at \(speed)x\(image ? ", image first," : "") in a Terminal window. Leave the disc in and the Mac on until the “burned, verified” notification.")
        for _ in 0..<6 {                       // the Terminal window takes a moment to start the burn
            try? await Task.sleep(nanoseconds: 1_500_000_000)
            await refreshDrive()
            if burnRun(for: f) != nil { break }
        }
        return nil
    }

    // MARK: Finder

    func reveal(_ paths: [String]) {
        NSWorkspace.shared.activateFileViewerSelecting(paths.map { URL(fileURLWithPath: $0) })
    }

    func open(_ path: String) { NSWorkspace.shared.open(URL(fileURLWithPath: path)) }

    func chooseSource() {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = true
        panel.canChooseFiles = false
        panel.prompt = "Split This Folder"
        panel.message = "Choose the folder to split into discs (normally SharedVM or Pictures)."
        panel.directoryURL = URL(fileURLWithPath: queuePath)
        if panel.runModal() == .OK, let url = panel.url {
            Task { await split(url.path) }
        }
    }

    func resetSource() { Task { await split(Tool.sharedVM) } }

    /// Split another folder: SharedVM (the default), Pictures, or any folder. A plan still being
    /// measured for the old folder is stopped first.
    func split(_ path: String, refresh: Bool = true) async {
        guard !busy else { return }
        let target: String? = Tool.samePath(path, Tool.sharedVM) ? nil : path
        guard target != queueOverride else { return }
        if planning {
            stopPlan()
            while planning { try? await Task.sleep(nanoseconds: 100_000_000) }
        }
        queueOverride = target
        plan = nil
        planError = nil
        planStale = false
        notice = nil
        includePartial = false
        if refresh { await refreshAll() }
    }

    func chooseFilesToAdd(to target: StagedFolder?) -> PendingAdd? {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = true
        panel.canChooseFiles = true
        panel.allowsMultipleSelection = true
        panel.prompt = "Choose"
        panel.message = "Choose videos or folders to put on \(target?.name ?? "a new disc"). Their same-name .txt files come along."
        panel.directoryURL = URL(fileURLWithPath: queuePath)
        guard panel.runModal() == .OK, !panel.urls.isEmpty else { return nil }
        return PendingAdd(urls: panel.urls, target: target)
    }
}
