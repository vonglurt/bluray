// The Burn sheet (checks, speed, start) and the list of what goes on one disc.
import SwiftUI

struct CheckRow: View {
    enum State { case ok, bad, info }
    var state: State
    var text: String

    var body: some View {
        Label {
            Text(text).fixedSize(horizontal: false, vertical: true)
        } icon: {
            switch state {
            case .ok: Image(systemName: "checkmark.circle.fill").foregroundStyle(.green)
            case .bad: Image(systemName: "xmark.circle.fill").foregroundStyle(.red)
            case .info: Image(systemName: "circle.fill").foregroundStyle(.secondary).font(.system(size: 6))
                    .frame(width: 16)
            }
        }
    }
}

/// The checklist after a failed burn: what the drive said, then what to try, one box per step.
/// From the second failure in a row it turns red and carries the hardware checks as well.
struct AdviceBox: View {
    var failed: FailedBurn
    var presetNote = false                // in the Burn sheet: say that speed and method are already set
    @State private var done: Set<Int> = []

    var body: some View {
        let a = failed.advice
        let count = a?.count ?? 1
        let tint: Color = count >= 2 ? .red : .orange
        VStack(alignment: .leading, spacing: 8) {
            Label {
                Text(count >= 2 ? "This folder has failed \(times(count)). What to try next" : "The last burn failed. What to try next")
                    .font(.headline)
            } icon: { Image(systemName: count >= 2 ? "exclamationmark.octagon.fill" : "exclamationmark.triangle.fill").foregroundStyle(tint) }
            Text(a?.title ?? "Burn the folder again to a new blank disc.")
                .fixedSize(horizontal: false, vertical: true)
            Text("\(failed.when.replacingOccurrences(of: "T", with: " ")), \(failed.speed)x, \(failed.method == "image" ? "image first" : "from the folder"). The drive said: \(a?.what ?? failed.said)")
                .font(.caption).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
                .textSelection(.enabled)
            ForEach(Array((a?.steps ?? []).enumerated()), id: \.offset) { i, step in
                Toggle(isOn: Binding(get: { done.contains(i) },
                                     set: { if $0 { done.insert(i) } else { done.remove(i) } })) {
                    Text(step).fixedSize(horizontal: false, vertical: true)
                        .strikethrough(done.contains(i), color: .secondary)
                        .foregroundStyle(done.contains(i) ? .secondary : .primary)
                }
                .toggleStyle(.checkbox)
            }
            if presetNote, let a {
                Text("The speed (\(a.speed)x) and the method (\(a.image ? "image first" : "from the folder")) are already set below.")
                    .font(.caption).foregroundStyle(.secondary)
            }
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 9).fill(tint.opacity(0.09)))
        .overlay(RoundedRectangle(cornerRadius: 9).strokeBorder(tint.opacity(0.45)))
    }

    private func times(_ n: Int) -> String { n == 2 ? "twice" : "\(n) times in a row" }
}

/// Opens by itself when a burn fails, and from “What to try” on a disc folder's row.
struct AdviceSheet: View {
    @Environment(\.dismiss) private var dismiss
    let folder: StagedFolder
    @Binding var burnFolder: StagedFolder?
    var canBurn = true

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack(spacing: 14) {
                Image(systemName: "opticaldisc")
                    .font(.system(size: 40))
                    .foregroundStyle(.secondary)
                VStack(alignment: .leading, spacing: 3) {
                    Text("\(folder.name) did not burn").font(.title2.weight(.semibold))
                    Text("The folder is untouched and still waiting in step 3.")
                        .foregroundStyle(.secondary)
                }
            }
            if let f = folder.failed { AdviceBox(failed: f).font(.callout) }
            HStack {
                if let chart = folder.failed?.advice?.chart {
                    Button("Open the Chart") { NSWorkspace.shared.open(URL(fileURLWithPath: chart)) }
                        .help("The decision chart and the drive's error codes: docs/Burn Troubleshooting.md")
                }
                Spacer()
                Button("Close") { dismiss() }.keyboardShortcut(.cancelAction)
                Button {
                    dismiss()
                    let f = folder
                    DispatchQueue.main.asyncAfter(deadline: .now() + 0.4) { burnFolder = f }   // after this sheet has closed
                } label: { Text("Burn Again…").padding(.horizontal, 6) }
                .keyboardShortcut(.defaultAction)
                .buttonStyle(.borderedProminent)
                .disabled(!canBurn)
            }
        }
        .padding(24)
        .frame(width: 540)
    }
}

struct BurnSheet: View {
    @EnvironmentObject var model: AppModel
    @Environment(\.dismiss) private var dismiss
    let folder: StagedFolder
    @State var check: BurnCheck? = nil
    @State private var error: String?
    @State private var checking = false
    @State private var status = ""
    @State private var speed = "4"
    @State private var image = false
    @State private var starting = false

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            HStack(spacing: 14) {
                Image(systemName: "opticaldisc.fill")
                    .font(.system(size: 40))
                    .foregroundStyle(Color.accentColor)
                VStack(alignment: .leading, spacing: 3) {
                    Text("Burn \(folder.name)").font(.title2.weight(.semibold))
                    Text("Write, verify, then eject. It runs in a Terminal window you can watch.")
                        .foregroundStyle(.secondary)
                }
            }
            VStack(alignment: .leading, spacing: 9) {
                if checking {
                    HStack(spacing: 8) {
                        ProgressView().controlSize(.small)
                        Text(status.isEmpty ? "Checking the drive and measuring the folder…" : status)
                    }
                } else if let c = check {
                    if let f = c.last_failed { AdviceBox(failed: f, presetNote: true) }
                    ForEach(c.problems, id: \.self) { CheckRow(state: .bad, text: capitalized($0)) }
                    if c.problems.isEmpty {
                        CheckRow(state: .ok, text: "Blank \(c.media ?? "disc") in the drive, \(fmtBytes(Int64(c.free_blocks) * 2048)) free.")
                        CheckRow(state: .ok, text: "It fits: \(String(format: "%.1f", 100 * Double(blocks(c)) / Double(max(1, c.free_blocks))))% of the disc, measured \(image ? "as the image" : "as macOS writes it").")
                    }
                    CheckRow(state: c.problems.isEmpty ? .ok : .info,
                             text: "\(plural(c.files, "file")), \(fmtBytes(c.bytes))\((folder.subfolders ?? []).isEmpty ? "" : ", folder paths kept").")
                } else if let error {
                    CheckRow(state: .bad, text: error)
                }
            }
            .font(.callout)

            if let c = check, c.problems.isEmpty {
                Divider()
                HStack(spacing: 12) {
                    Text("Speed")
                    Picker("Speed", selection: $speed) {
                        ForEach(speeds(c), id: \.self) { Text("\($0)x").tag($0) }
                    }
                    .pickerStyle(.segmented)
                    .labelsHidden()
                    .fixedSize()
                    Text(speed == "4" ? "the default" : "4x is the default").font(.caption).foregroundStyle(.secondary)
                }
                VStack(alignment: .leading, spacing: 4) {
                    Toggle("Build the image first", isOn: $image)
                        .disabled(c.iso_room == false && !image)
                    Text(imageNote(c)).font(.caption).foregroundStyle(c.iso_room == false ? .red : .secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
                Text("About \(plural(burnMinutes(blocks: blocks(c), speed: speed) + (image ? imageMinutes(c) : 0), "minute")). Leave the disc in and the Mac on until the notification says it is burned and verified."
                     + (c.already_burned ? "" : " Then the folder moves to Burned. Label the disc \(folder.name)."))
                    .font(.callout).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }

            HStack {
                if check.map({ !$0.problems.isEmpty }) == true || error != nil {
                    Button("Check Again") { Task { await recheck() } }.disabled(checking)
                }
                Spacer()
                Button("Cancel") { dismiss() }.keyboardShortcut(.cancelAction)
                Button {
                    Task { await start() }
                } label: {
                    Text(starting ? "Starting…" : "Burn at \(speed)x\(image ? ", image first" : "")").padding(.horizontal, 6)
                }
                .keyboardShortcut(.defaultAction)
                .buttonStyle(.borderedProminent)
                .disabled(!(check?.problems.isEmpty ?? false) || checking || starting)
            }
        }
        .padding(24)
        .frame(width: 540)
        .task { if let c = check { preset(c) } else { await recheck() } }
    }

    private func speeds(_ c: BurnCheck) -> [String] {
        let s = (c.speeds ?? "2x, 4x, 6x").split(separator: ",")
            .map { $0.trimmingCharacters(in: .whitespaces).replacingOccurrences(of: "x", with: "") }
            .filter { !$0.isEmpty }
        return s.isEmpty ? ["4"] : s
    }

    /// The usual 4x from the folder, or after a failed burn what its checklist suggests.
    private func preset(_ c: BurnCheck) {
        let s = speeds(c)
        speed = s.contains("4") ? "4" : (s.first ?? "4")
        if let a = c.last_failed?.advice {
            if s.contains(a.speed) { speed = a.speed }
            image = a.image && c.iso_room != false
        }
    }

    private func blocks(_ c: BurnCheck) -> Int { image ? (c.iso_blocks ?? c.need_blocks) : c.need_blocks }

    /// Building the image reads the whole folder once, about 2.5 GB a minute on this Mac.
    private func imageMinutes(_ c: BurnCheck) -> Int { max(1, Int((Double(blocks(c)) * 2048 / 2.5e9).rounded())) }

    private func imageNote(_ c: BurnCheck) -> String {
        guard let need = c.iso_need_bytes, let free = c.iso_free_bytes else {
            return "Makes the whole disc as one file, then burns that. Steadier for a full disc of many files."
        }
        let dir = c.iso_dir ?? ""
        let place = dir.isEmpty || dir.hasPrefix("/var/folders") || dir.hasPrefix("/private/var/folders")
            ? "the Mac's temporary folder" : displayPath(dir)
        let room = "Needs \(fmtBytes(need)) free (the image and 1 GiB to spare) in \(place); \(fmtBytes(free)) is free."
        if c.iso_room == false { return room + " Not enough room: clear some space first." }
        return "Makes the whole disc as one file, about \(plural(imageMinutes(c), "minute")), then burns that and deletes it. "
             + "Steadier for a full disc of many files: the films disc burned this way after three failures. " + room
    }

    private func capitalized(_ s: String) -> String { s.prefix(1).uppercased() + s.dropFirst() + "." }

    private func recheck() async {
        checking = true
        error = nil
        let result = await model.burnCheck(folder) { line in
            Task { @MainActor in status = line }
        }
        checking = false
        switch result {
        case .success(let c):
            check = c
            preset(c)
        case .failure(let e):
            check = nil
            error = e.localizedDescription
        }
    }

    private func start() async {
        starting = true
        if let e = await model.startBurn(folder, speed: speed, image: image) {
            starting = false
            error = e
            check = nil
        } else {
            dismiss()
        }
    }
}

struct DiscDetailView: View {
    @EnvironmentObject var model: AppModel
    @Environment(\.dismiss) private var dismiss
    let ref: DiscRef
    @State private var search = ""
    @State private var selection = Set<PlanEntry.ID>()

    private var entries: [PlanEntry] { ref.part.entries ?? [] }
    private var rows: [PlanEntry] {
        search.isEmpty ? entries : entries.filter { $0.name.localizedCaseInsensitiveContains(search) }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(alignment: .firstTextBaseline) {
                VStack(alignment: .leading, spacing: 3) {
                    Text("Disc \(ref.index): \(ref.part.folder)").font(.title2.weight(.semibold))
                    Text("\(plural(ref.part.items, "item")) · \(plural(ref.part.files, "file")) · \(fmtBytes(ref.part.bytes)) · \(String(format: "%.1f", ref.part.fill_pct))% of the disc"
                         + (ref.part.full ? "" : " · not full: stays in \(model.queueName) unless you include it"))
                        .foregroundStyle(.secondary)
                }
                Spacer()
                TextField("Search", text: $search)
                    .textFieldStyle(.roundedBorder)
                    .frame(width: 200)
            }
            if !groups.isEmpty {
                HStack(spacing: 8) {
                    ForEach(groups, id: \.name) { g in
                        Label("\(g.name): \(fmtCount(g.count)), \(fmtBytes(g.bytes))",
                              systemImage: g.name == "Top level" ? "film.stack" : "folder")
                            .font(.caption)
                            .padding(.horizontal, 8).padding(.vertical, 4)
                            .background(Capsule().fill(Color.primary.opacity(0.07)))
                    }
                }
            }
            Table(rows, selection: $selection) {
                TableColumn("Name") { e in
                    HStack(spacing: 6) {
                        Image(systemName: icon(e)).foregroundStyle(.secondary).frame(width: 16)
                        Text(e.name).lineLimit(1).truncationMode(.middle)
                        if !e.kinds.isEmpty {
                            Text(e.kinds.joined(separator: " ")).foregroundStyle(.tertiary)
                        }
                    }
                }
                TableColumn("Files") { e in Text(fmtCount(e.files)).monospacedDigit().foregroundStyle(.secondary) }
                    .width(50)
                TableColumn("Size") { e in Text(fmtBytes(e.bytes)).monospacedDigit() }
                    .width(80)
            }
            .contextMenu(forSelectionType: PlanEntry.ID.self) { ids in
                Button("Show in Finder") { model.reveal(paths(ids)) }
                Button("Open") { paths(ids).forEach(model.open) }
            } primaryAction: { ids in
                model.reveal(paths(ids))
            }
            HStack {
                Text("Double-click a row to show it in Finder. Nothing has moved yet.")
                    .font(.caption).foregroundStyle(.secondary)
                Spacer()
                Button("Done") { dismiss() }.keyboardShortcut(.defaultAction)
            }
        }
        .padding(20)
        .frame(width: 780, height: 580)
    }

    private struct Group { var name: String; var count: Int; var bytes: Int64 }

    private var groups: [Group] {
        var order: [String] = []
        var acc: [String: Group] = [:]
        for e in entries {
            let parts = e.name.split(separator: "/", maxSplits: 1)
            let key = parts.count > 1 || e.dir ? String(parts[0]) : "Top level"
            if acc[key] == nil { order.append(key); acc[key] = Group(name: key, count: 0, bytes: 0) }
            acc[key]!.count += max(1, e.files)
            acc[key]!.bytes += e.bytes
        }
        return order.compactMap { acc[$0] }
    }

    private func paths(_ ids: Set<PlanEntry.ID>) -> [String] {
        entries.filter { ids.contains($0.id) }.map(\.path)
    }

    private func icon(_ e: PlanEntry) -> String {
        if e.dir { return "folder" }
        let k = Set(e.kinds)
        if !k.isDisjoint(with: [".mp4", ".mkv", ".mov", ".webm", ".m4v", ".avi"]) { return "film" }
        if !k.isDisjoint(with: [".jpg", ".jpeg", ".png", ".heic", ".gif", ".tiff", ".webp"]) { return "photo" }
        if !k.isDisjoint(with: [".mp3", ".m4a", ".wav", ".flac", ".opus"]) { return "waveform" }
        if !k.isDisjoint(with: [".txt", ".md", ".pdf", ".rtf", ".doc", ".docx"]) { return "doc.text" }
        return "doc"
    }
}
