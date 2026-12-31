// Runs bluray.py and decodes what it prints. All the checking, sizing and moving happens there;
// this app only shows it.
import Foundation

enum Tool {
    static let python = "/usr/bin/python3"

    /// bluray.py: $BLURAY_TOOL (tests), else the path build.sh wrote into Info.plist.
    static var script: String {
        if let s = ProcessInfo.processInfo.environment["BLURAY_TOOL"], !s.isEmpty { return s }
        if let s = Bundle.main.object(forInfoDictionaryKey: "BlurayTool") as? String, !s.isEmpty { return s }
        return NSString(string: "~/code/bluray/bluray.py").expandingTildeInPath
    }
    static var projectDir: URL { URL(fileURLWithPath: script).deletingLastPathComponent() }
    static var logsDir: URL {
        if let s = ProcessInfo.processInfo.environment["BLURAY_LOGS"], !s.isEmpty { return URL(fileURLWithPath: s) }
        return projectDir.appendingPathComponent("logs")
    }
    static var guide: URL { projectDir.appendingPathComponent("docs/Blu-ray Archiver Guide.md") }
    /// The two folders the app offers, the same defaults bluray.py uses.
    static var sharedVM: String { folder("BLURAY_QUEUE", "~/Downloads/SharedVM") }
    static var pictures: String { folder("BLURAY_PICTURES", "~/Pictures") }
    /// $key if it is set and not empty (as bluray.py reads it), else `fallback`; ~ expanded.
    private static func folder(_ key: String, _ fallback: String) -> String {
        let v = ProcessInfo.processInfo.environment[key] ?? ""
        return NSString(string: v.isEmpty ? fallback : v).expandingTildeInPath
    }
    static func samePath(_ a: String, _ b: String) -> Bool {
        URL(fileURLWithPath: a).standardizedFileURL.resolvingSymlinksInPath().path
            == URL(fileURLWithPath: b).standardizedFileURL.resolvingSymlinksInPath().path
    }
}

struct ToolResult {
    var status: Int32
    var out: Data
    var err: String
    var interrupted: Bool
    var ok: Bool { status == 0 && !interrupted }
    var outText: String { String(decoding: out, as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines) }
    /// What went wrong, in bluray.py's own words.
    var message: String {
        let e = err.trimmingCharacters(in: .whitespacesAndNewlines)
        if !e.isEmpty { return e }
        if !outText.isEmpty { return outText }
        return interrupted ? "Stopped." : "bluray.py stopped with exit code \(status)."
    }
}

private final class Box: @unchecked Sendable {
    var out = Data()
    var err = ""
}

/// One run of bluray.py. Progress lines ("@progress …" on stderr) are passed on as they arrive.
final class ToolRun: @unchecked Sendable {
    private let process = Process()
    private(set) var interrupted = false

    func interrupt() {
        interrupted = true
        if process.isRunning { process.interrupt() }        // SIGINT: Python cleans up its sizing folder
    }

    func run(_ args: [String], progress: @escaping @Sendable (String) -> Void = { _ in }) async -> ToolResult {
        await withCheckedContinuation { (cont: CheckedContinuation<ToolResult, Never>) in
            let p = process
            p.executableURL = URL(fileURLWithPath: Tool.python)
            p.arguments = [Tool.script] + args
            var env = ProcessInfo.processInfo.environment
            env["BLURAY_PROGRESS"] = "1"
            env["PYTHONUNBUFFERED"] = "1"
            if env["PATH"] == nil { env["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin" }
            p.environment = env
            let outPipe = Pipe(), errPipe = Pipe()
            p.standardOutput = outPipe
            p.standardError = errPipe
            p.standardInput = FileHandle.nullDevice
            // Done = the process has exited and both pipes are read to the end. (No waitUntilExit:
            // called off the main thread it can miss the exit and wait forever.)
            let box = Box()
            let group = DispatchGroup()
            group.enter()
            p.terminationHandler = { _ in group.leave() }
            do { try p.run() } catch {
                cont.resume(returning: ToolResult(status: -1, out: Data(),
                                                  err: "Couldn't start \(Tool.python): \(error.localizedDescription)",
                                                  interrupted: false))
                return
            }
            group.enter()
            DispatchQueue.global().async {
                box.out = outPipe.fileHandleForReading.readDataToEndOfFile()
                group.leave()
            }
            group.enter()
            DispatchQueue.global().async {
                let h = errPipe.fileHandleForReading
                var buffer = Data()
                var err = ""
                func take(_ line: String) {
                    if line.hasPrefix("@progress ") { progress(String(line.dropFirst(10))) } else { err += line + "\n" }
                }
                while true {
                    let chunk = h.availableData
                    if chunk.isEmpty { break }
                    buffer.append(chunk)
                    while let nl = buffer.firstIndex(of: 10) {
                        take(String(decoding: buffer[buffer.startIndex..<nl], as: UTF8.self))
                        buffer = Data(buffer[(nl + 1)...])
                    }
                }
                if !buffer.isEmpty { take(String(decoding: buffer, as: UTF8.self)) }
                box.err = err
                group.leave()
            }
            group.notify(queue: .global()) {
                cont.resume(returning: ToolResult(status: p.terminationStatus, out: box.out, err: box.err,
                                                  interrupted: self.interrupted))
            }
        }
    }
}

// MARK: - What bluray.py prints with --json

struct DriveInfo: Decodable, Equatable {
    var present: Bool?
    var busy: Bool?
    var name: String?
    var media: String?
    var blank: Bool?
    var free_blocks: Int?
    var speeds: String?
    var error: String?
}

struct BurnRun: Decodable, Equatable, Identifiable {
    var pid: Int
    var folder: String
    var speed: String
    var elapsed_s: Int
    var id: Int { pid }
}

struct DriveReport: Decodable {
    var drive: DriveInfo
    var burning: [BurnRun]
    var capacity_blocks: Int
    var capacity_source: String
}

struct StagedFolder: Decodable, Identifiable, Equatable {
    var folder: String
    var name: String
    var files: Int
    var bytes: Int64
    var blocks: Int
    var fill_pct: Double?
    var fits: Bool?
    var subfolders: [String]?
    var failed: FailedBurn?               // its last burn failed; gone once one verifies
    var id: String { folder }
}

struct BurnedFolder: Decodable, Identifiable, Equatable {
    var folder: String
    var name: String
    var mtime: Double
    var id: String { folder }
}

struct FoldersReport: Decodable {
    var dest: String
    var queue: String
    var capacity_source: String
    var next_folder: String
    var folders: [StagedFolder]
    var burned: [BurnedFolder]
    var burned_dir: String
    var burning: [BurnRun]
}

struct PlanEntry: Decodable, Identifiable {
    var name: String
    var dir: Bool
    var files: Int
    var bytes: Int64
    var path: String
    var kinds: [String]
    var id: String { name }
}

struct PlanPart: Decodable, Identifiable {
    var folder: String
    var items: Int
    var files: Int
    var bytes: Int64
    var blocks: Int
    var fill_pct: Double
    var full: Bool
    var first: String
    var last: String
    var subfolders: [String]
    var entries: [PlanEntry]?
    var id: String { folder }
}

struct WaitingItem: Decodable, Hashable {
    var item: String
    var why: [String]
}

struct PlanReport: Decodable {
    var capacity_blocks: Int
    var capacity_source: String
    var margin_blocks: Int
    var queue: String
    var parts: [PlanPart]
    var full_parts: Int
    var ready_items: Int
    var ready_files: Int
    var ready_bytes: Int64
    var waiting_detail: [WaitingItem]
    var too_big_for_disc: [String]
    var orphans: [String]
    var other: [String]
    var libraries: [String]?               // photo libraries left alone (Pictures)
    var removes_empty_folders: Bool?       // Pictures: emptied export folders go too
    var text: String
}

/// One folder the app offers to split (`sources --json`): a quick estimate, before exact measuring.
struct SourceInfo: Decodable, Identifiable, Equatable {
    var name: String
    var kind: String                       // SharedVM, Pictures or other
    var path: String
    var current: Bool
    var exists: Bool
    var files: Int
    var bytes: Int64
    var waiting: Int
    var libraries: [String]
    var discs: Double
    var full_discs: Int
    var removes_empty_folders: Bool
    var error: String?
    var id: String { path }
}

struct SourcesReport: Decodable {
    var capacity_source: String
    var sources: [SourceInfo]
}

struct BurnCheck: Decodable {
    var folder: String
    var name: String
    var files: Int
    var bytes: Int64
    var need_blocks: Int
    var free_blocks: Int
    var media: String?
    var speeds: String?
    var already_burned: Bool
    var burned_dir: String
    var problems: [String]
    var text: String
    // Building the image first (--iso): its size, and whether the Mac has room for it.
    var iso_blocks: Int?
    var iso_dir: String?
    var iso_need_bytes: Int64?
    var iso_free_bytes: Int64?
    var iso_room: Bool?
    var last_failed: FailedBurn?          // the last burn of this folder failed; gone once one verifies
}

struct FailedBurn: Decodable, Equatable {
    var when: String
    var speed: String
    var method: String                    // "folder" (drutil) or "image" (hdiutil)
    var said: String
    var advice: BurnAdvice?               // the checklist for the next attempt (bluray.py burn_advice)
}

/// What to try after a failed burn: bluray.py works it out from the drive's error code, the method
/// and how many times in a row the folder has failed (docs/Burn Troubleshooting.md has the chart).
struct BurnAdvice: Decodable, Equatable {
    var title: String
    var what: String                      // the drive's own words, e.g. "3/73/03 Medium Error, …"
    var steps: [String]
    var speed: String                     // the speed and method the Burn sheet starts with
    var image: Bool
    var count: Int                        // failures in a row
    var kind: String
    var chart: String?                    // path of the troubleshooting document
}

struct StageResult: Decodable {
    var folders: [String]
    var text: String
}

struct AddResult: Decodable {
    var folder: String
    var added: Int
    var text: String
}

// MARK: - Formatting, the same way bluray.py prints sizes

func fmtBytes(_ n: Int64) -> String {
    let units: [(String, Double)] = [("GiB", 1_073_741_824), ("MiB", 1_048_576), ("KiB", 1024)]
    for (u, size) in units where Double(n) >= size {
        return String(format: "%.2f %@", Double(n) / size, u)
    }
    return "\(n) B"
}

func fmtCount(_ n: Int) -> String {
    let f = NumberFormatter()
    f.numberStyle = .decimal
    return f.string(from: NSNumber(value: n)) ?? "\(n)"
}

func plural(_ n: Int, _ one: String, _ many: String? = nil) -> String {
    "\(fmtCount(n)) \(n == 1 ? one : (many ?? one + "s"))"
}

/// Minutes for write + verify, the same estimate the old Burn Disc app used.
func burnMinutes(blocks: Int, speed: String) -> Int {
    let x = Double(speed) ?? 4
    return max(1, Int((2 * Double(blocks) * 2048 / (4.5e6 * x) / 60).rounded()))
}

func displayPath(_ path: String) -> String {
    // Pictures for the guide: show the demo folder as ~/Downloads, or a demo home as ~.
    let env = ProcessInfo.processInfo.environment
    if let root = env["BLURAY_SHOW_AS_DOWNLOADS"], !root.isEmpty, path.hasPrefix(root) {
        return "~/Downloads" + path.dropFirst(root.count)
    }
    if let root = env["BLURAY_SHOW_AS_HOME"], !root.isEmpty, path.hasPrefix(root) {
        return "~" + path.dropFirst(root.count)
    }
    let home = NSHomeDirectory()
    return path.hasPrefix(home) ? "~" + path.dropFirst(home.count) : path
}
