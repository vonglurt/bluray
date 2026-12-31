// The main window: one page, three steps (Preview, Make Disc Folders, Burn), then what is burned.
import SwiftUI
import UniformTypeIdentifiers

struct DiscRef: Identifiable {
    var index: Int
    var part: PlanPart
    var id: String { part.id }
}

struct ContentView: View {
    @EnvironmentObject var model: AppModel
    @State private var detail: DiscRef?
    @State private var burnFolder: StagedFolder?
    @State private var confirmMake = false
    @State private var moveBack: StagedFolder?
    @State private var pendingAdd: PendingAdd?

    var body: some View {
        VStack(spacing: 0) {
            HeaderBar()
            Divider()
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    if let n = model.notice { NoticeBanner(notice: n) }
                    PreviewCard(detail: $detail)
                    MakeCard(confirmMake: $confirmMake)
                    BurnCard(burnFolder: $burnFolder, moveBack: $moveBack, pendingAdd: $pendingAdd)
                    BurnedCard()
                }
                .padding(20)
                .frame(maxWidth: 900)
                .frame(maxWidth: .infinity)
            }
            if model.busy || model.planning {
                Divider()
                ActivityBar()
            }
        }
        .frame(minWidth: 700, minHeight: 520)
        .background(Color(nsColor: .windowBackgroundColor))
        .sheet(item: $detail) { DiscDetailView(ref: $0) }
        .sheet(item: $burnFolder) { BurnSheet(folder: $0) }
        .sheet(item: $model.adviceFolder) {
            AdviceSheet(folder: $0, burnFolder: $burnFolder, canBurn: model.burning.isEmpty && !model.busy)
        }
        .confirmationDialog(makeTitle, isPresented: $confirmMake, titleVisibility: .visible) {
            Button(makeButton) { Task { await model.makeDiscFolders(includePartial: model.includePartial) } }
            Button("Cancel", role: .cancel) {}
        } message: {
            Text("The files move out of \(model.queueName) into the disc folders. \(emptiedNote)Nothing is burned. "
                 + "“Move Back to \(model.queueName)” in step 3 undoes it.")
        }
        .confirmationDialog(moveBack.map { "Move the files in \($0.name) back to \(model.queueName)?" } ?? "",
                            isPresented: Binding(get: { moveBack != nil }, set: { if !$0 { moveBack = nil } }),
                            titleVisibility: .visible, presenting: moveBack) { f in
            Button("Move Back") { Task { await model.moveBack(f) } }
            Button("Cancel", role: .cancel) {}
        } message: { f in
            Text("\(plural(f.files, "file")) go back to where they came from, and the empty folder \(f.name) is removed.")
        }
        .confirmationDialog(pendingAdd.map(addTitle) ?? "",
                            isPresented: Binding(get: { pendingAdd != nil }, set: { if !$0 { pendingAdd = nil } }),
                            titleVisibility: .visible, presenting: pendingAdd) { p in
            Button("Add") { Task { await model.add(p.urls, to: p.target) } }
            Button("Cancel", role: .cancel) {}
        } message: { p in
            Text(p.urls.prefix(6).map(\.lastPathComponent).joined(separator: "\n")
                 + (p.urls.count > 6 ? "\n… and \(p.urls.count - 6) more" : "")
                 + "\n\nSame-name .txt files come along. Anything that doesn't fit stays where it is.")
        }
    }

    private var makeCount: Int {
        guard let p = model.plan else { return 0 }
        return p.full_parts + (model.includePartial && p.parts.count > p.full_parts ? 1 : 0)
    }
    private var makeTitle: String { "Make \(plural(makeCount, "disc folder"))?" }
    private var emptiedNote: String {
        guard model.plan?.removes_empty_folders == true else { return "" }
        let libs = model.plan?.libraries ?? []
        return "Folders in \(model.queueName) left empty are removed"
            + (libs.isEmpty ? ". " : "; \(libs.joined(separator: ", ")) is not touched. ")
    }
    private var makeButton: String { "Make \(plural(makeCount, "Disc Folder"))" }

    private func addTitle(_ p: PendingAdd) -> String {
        "Add \(plural(p.urls.count, "item")) to \(p.target?.name ?? "a new disc folder")?"
    }
}

// MARK: - Header: the drive, and the folder being split

struct HeaderBar: View {
    @EnvironmentObject var model: AppModel

    var body: some View {
        HStack(spacing: 14) {
            Image(systemName: "opticaldiscdrive")
                .font(.system(size: 26, weight: .light))
                .foregroundStyle(.secondary)
                .frame(width: 34)
            VStack(alignment: .leading, spacing: 2) {
                HStack(spacing: 6) {
                    Circle().fill(state.color).frame(width: 8, height: 8)
                    Text(state.title).font(.headline)
                }
                Text(state.detail).font(.caption).foregroundStyle(.secondary).lineLimit(1)
            }
            Spacer(minLength: 12)
            VStack(alignment: .trailing, spacing: 2) {
                Text("Splitting").font(.caption).foregroundStyle(.secondary)
                Menu {
                    Button { Task { await model.split(Tool.sharedVM) } } label: { item("SharedVM", Tool.sharedVM) }
                    Button { Task { await model.split(Tool.pictures) } } label: { item("Pictures", Tool.pictures) }
                    Divider()
                    Button("Other Folder…") { model.chooseSource() }
                } label: {
                    Text(displayPath(model.queuePath)).lineLimit(1).truncationMode(.middle)
                }
                .menuStyle(.borderlessButton)
                .fixedSize(horizontal: displayPath(model.queuePath).count < 40, vertical: false)
                .frame(maxWidth: 320, alignment: .trailing)
                .disabled(model.busy)
                .help("Split SharedVM, Pictures or another folder into discs")
            }
            Button { Task { await model.refreshAll() } } label: {
                Image(systemName: "arrow.clockwise")
            }
            .help("Check everything again (⌘R)")
            .disabled(model.planning || model.busy)
        }
        .padding(.horizontal, 20)
        .padding(.vertical, 12)
        .background(.bar)
    }

    @ViewBuilder private func item(_ title: String, _ path: String) -> some View {
        let text = model.source(path).map { "\(title): \(sourceSummary($0))" } ?? title
        if Tool.samePath(model.queuePath, path) {
            Label(text, systemImage: "checkmark")
        } else {
            Text(text)
        }
    }

    private var state: (title: String, detail: String, color: Color) {
        guard let r = model.drive else { return ("Checking the drive…", " ", .gray) }
        let d = r.drive
        if let b = r.burning.first {
            return ("Burning \(URL(fileURLWithPath: b.folder).lastPathComponent)",
                    "At \(b.speed)x, in a Terminal window. The drive is left alone until it ejects.", .blue)
        }
        if d.present != true { return ("No Blu-ray burner found", d.error ?? "Plug in the drive.", .red) }
        let name = d.name ?? "Drive"
        if d.blank == true, let free = d.free_blocks {
            return ("Blank \(d.media ?? "disc") in the drive",
                    "\(name) · \(fmtBytes(Int64(free) * 2048)) free · speeds \(d.speeds ?? "?")", .green)
        }
        if let m = d.media, !m.isEmpty { return ("The disc in the drive isn't blank", "\(name) · \(m)", .orange) }
        return ("No disc in the drive", "\(name) · insert a blank BD-R to burn", .orange)
    }
}

// MARK: - Building blocks

struct StepCard<Content: View>: View {
    var number: Int?
    var title: String
    var subtitle: String
    @ViewBuilder var content: Content

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack(alignment: .top, spacing: 10) {
                if let number {
                    Text("\(number)")
                        .font(.system(size: 13, weight: .bold, design: .rounded))
                        .foregroundStyle(.white)
                        .frame(width: 22, height: 22)
                        .background(Circle().fill(Color.accentColor))
                        .padding(.top, 1)
                }
                VStack(alignment: .leading, spacing: 2) {
                    Text(title).font(.title3.weight(.semibold))
                    Text(subtitle).font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                }
            }
            content
        }
        .padding(16)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 12).fill(Color(nsColor: .controlBackgroundColor)))
        .overlay(RoundedRectangle(cornerRadius: 12).strokeBorder(Color(nsColor: .separatorColor).opacity(0.6)))
    }
}

struct FillBar: View {
    var fraction: Double
    var tint: Color

    var body: some View {
        GeometryReader { g in
            ZStack(alignment: .leading) {
                Capsule().fill(Color.primary.opacity(0.09))
                Capsule().fill(tint).frame(width: max(6, g.size.width * min(1, max(0, fraction))))
            }
        }
        .frame(height: 7)
    }
}

struct ElapsedText: View {
    var since: Date
    var body: some View {
        TimelineView(.periodic(from: .now, by: 1)) { ctx in
            let s = max(0, Int(ctx.date.timeIntervalSince(since)))
            Text(String(format: "%d:%02d", s / 60, s % 60)).monospacedDigit()
        }
    }
}

struct NoticeBanner: View {
    @EnvironmentObject var model: AppModel
    var notice: Notice
    @State private var showDetail = false

    var body: some View {
        HStack(alignment: .top, spacing: 10) {
            Image(systemName: icon).font(.title3).foregroundStyle(color)
            VStack(alignment: .leading, spacing: 6) {
                Text(notice.title).font(.callout.weight(.medium)).fixedSize(horizontal: false, vertical: true)
                if showDetail, !notice.detail.isEmpty {
                    Text(notice.detail)
                        .font(.system(.caption, design: .monospaced))
                        .textSelection(.enabled)
                        .fixedSize(horizontal: false, vertical: true)
                }
                if !notice.detail.isEmpty || !notice.reveal.isEmpty {
                    HStack(spacing: 14) {
                        if !notice.detail.isEmpty {
                            Button(showDetail ? "Hide Details" : "Details") { showDetail.toggle() }
                        }
                        if !notice.reveal.isEmpty {
                            Button("Show in Finder") { model.reveal(notice.reveal) }
                        }
                    }
                    .buttonStyle(.link)
                    .font(.callout)
                }
            }
            Spacer(minLength: 0)
            Button { model.notice = nil } label: { Image(systemName: "xmark").foregroundStyle(.secondary) }
                .buttonStyle(.plain)
                .help("Dismiss")
        }
        .padding(12)
        .background(RoundedRectangle(cornerRadius: 10).fill(color.opacity(0.12)))
        .overlay(RoundedRectangle(cornerRadius: 10).strokeBorder(color.opacity(0.35)))
    }

    private var icon: String {
        switch notice.kind {
        case .done: return "checkmark.circle.fill"
        case .warning: return "exclamationmark.triangle.fill"
        case .failed: return "xmark.octagon.fill"
        case .info: return "info.circle.fill"
        }
    }
    private var color: Color {
        switch notice.kind {
        case .done: return .green
        case .warning: return .orange
        case .failed: return .red
        case .info: return .accentColor
        }
    }
}

struct ActivityBar: View {
    @EnvironmentObject var model: AppModel

    var body: some View {
        HStack(spacing: 10) {
            ProgressView().controlSize(.small)
            Text(model.busy ? model.actionProgress : model.planProgress)
                .lineLimit(1)
                .truncationMode(.middle)
            Spacer()
            if let since = model.busy ? model.actionStarted : model.planStarted {
                ElapsedText(since: since).foregroundStyle(.secondary)
            }
            if model.planning && !model.busy {
                Button("Stop") { model.stopPlan() }.controlSize(.small)
            }
        }
        .font(.callout)
        .padding(.horizontal, 20)
        .padding(.vertical, 8)
        .background(.bar)
    }
}

// MARK: - 1 Preview

struct PreviewCard: View {
    @EnvironmentObject var model: AppModel
    @Binding var detail: DiscRef?

    var body: some View {
        StepCard(number: 1, title: "Preview",
                 subtitle: "How \(model.queueName) splits into discs, in alphabetical order. Nothing moves yet. Click a disc to see what's on it.") {
            if let plan = model.plan {
                VStack(alignment: .leading, spacing: 12) {
                    Text(summary(plan)).font(.callout)
                    VStack(spacing: 0) {
                        ForEach(Array(plan.parts.enumerated()), id: \.element.id) { i, part in
                            if i > 0 { Divider().padding(.leading, 44) }
                            Button { detail = DiscRef(index: i + 1, part: part) } label: {
                                PlanDiscRow(index: i + 1, part: part, queueName: model.queueName)
                            }
                            .buttonStyle(.plain)
                        }
                    }
                    .opacity(model.planStale ? 0.45 : 1)
                    if plan.parts.isEmpty {
                        Label("Nothing in \(model.queueName) is ready to go on a disc.", systemImage: "tray")
                            .foregroundStyle(.secondary)
                    }
                    let waiting = plan.waiting_detail
                    ForEach(Array(waiting.prefix(waiting.count > 5 ? 3 : 5)), id: \.self) { w in
                        Label {
                            Text("Not finished yet (downloading or just changed), left for a later disc: ").foregroundStyle(.secondary)
                                + Text(w.item) + Text(" (\(w.why.joined(separator: ", ")))").foregroundStyle(.secondary)
                        } icon: { Image(systemName: "hourglass").foregroundStyle(.orange) }
                        .font(.callout)
                        .lineLimit(2)
                    }
                    if waiting.count > 5 {
                        Label("… and \(plural(waiting.count - 3, "more item")) not finished yet: still arriving, or changed in the last 5 minutes. "
                              + "Click Check Again once the copying has stopped.", systemImage: "hourglass")
                            .font(.callout).foregroundStyle(.secondary)
                    }
                    ForEach(plan.too_big_for_disc, id: \.self) { t in
                        Label("Too big for one disc, left out: \(t)", systemImage: "exclamationmark.triangle.fill")
                            .foregroundStyle(.red).font(.callout)
                    }
                    if !plan.other.isEmpty {
                        Label("\(plural(plan.other.count, "alias", "aliases")) or special files are skipped.",
                              systemImage: "arrowshape.turn.up.right").font(.callout).foregroundStyle(.secondary)
                    }
                    if let libs = plan.libraries, !libs.isEmpty {
                        Label("Left alone: \(libs.joined(separator: ", ")). A photo library stays whole with its app; "
                              + "the exported folders and screenshots around it go on the discs.",
                              systemImage: "lock.shield").font(.callout).foregroundStyle(.secondary)
                    }
                    if plan.full_parts == 0 {
                        SourceSuggestions(empty: plan.parts.isEmpty)
                    }
                }
            } else if model.planning {
                HStack(spacing: 10) {
                    ProgressView().controlSize(.small)
                    VStack(alignment: .leading, spacing: 2) {
                        Text("Measuring the discs exactly as macOS will burn them…")
                        Text("About 2 minutes for 30,000 files. \(model.planProgress)")
                            .font(.caption).foregroundStyle(.secondary).lineLimit(1)
                    }
                }
            }
            if let e = model.planError {
                Label(e, systemImage: "exclamationmark.triangle.fill")
                    .foregroundStyle(.orange).font(.callout).textSelection(.enabled)
            }
            HStack {
                Button("Show as Aliases in Finder") { Task { await model.preview() } }
                    .help("Makes ~/Downloads/Blu-ray Preview: one folder of aliases per disc. Press Space on one to play it.")
                    .disabled(model.busy || model.planning)
                Spacer()
                if model.planning && model.plan != nil {
                    ProgressView().controlSize(.small)
                    Text("Updating…").font(.callout).foregroundStyle(.secondary)
                } else {
                    Button("Check Again") { Task { await model.runPlan() } }
                        .disabled(model.busy || model.planning)
                }
            }
        }
    }

    private func summary(_ p: PlanReport) -> String {
        let usable = fmtBytes(Int64(p.capacity_blocks - p.margin_blocks) * 2048)
        let discs = p.full_parts == 0 ? (p.parts.isEmpty ? "nothing yet" : "part of one disc")
            : plural(p.full_parts, "full disc") + (p.parts.count > p.full_parts ? " and part of another" : "")
        return "Ready: \(plural(p.ready_files, "file")), \(fmtBytes(p.ready_bytes)) = \(discs). "
            + "Sized for \(p.capacity_source) (\(usable) usable)."
    }
}

struct PlanDiscRow: View {
    var index: Int
    var part: PlanPart
    var queueName: String

    var body: some View {
        HStack(spacing: 12) {
            Image(systemName: "opticaldisc")
                .font(.system(size: 24, weight: .light))
                .foregroundStyle(part.full ? Color.accentColor : .orange)
                .frame(width: 32)
            VStack(alignment: .leading, spacing: 5) {
                HStack(alignment: .firstTextBaseline) {
                    Text("Disc \(index)").font(.headline)
                    Text(part.folder).foregroundStyle(.secondary)
                    Spacer()
                    Text(String(format: "%.1f%%", part.fill_pct)).font(.headline).monospacedDigit()
                }
                FillBar(fraction: part.fill_pct / 100, tint: part.full ? .accentColor : .orange)
                HStack {
                    Text(details).foregroundStyle(.secondary).lineLimit(1).truncationMode(.tail)
                    Spacer()
                    if !part.full {
                        Text("Not full: stays in \(queueName) for now").foregroundStyle(.orange)
                    }
                }
                .font(.caption)
            }
            Image(systemName: "chevron.right").foregroundStyle(.tertiary)
        }
        .padding(.vertical, 8)
        .contentShape(Rectangle())
    }

    private var details: String {
        var s = "\(plural(part.files, "file")) · \(fmtBytes(part.bytes))"
        if !part.subfolders.isEmpty { s += " · folders: " + part.subfolders.joined(separator: ", ") }
        return s
    }
}

/// Shown when the folder being split has no full disc: the other folders with something to archive.
struct SourceSuggestions: View {
    @EnvironmentObject var model: AppModel
    var empty: Bool

    var body: some View {
        let others = model.otherSources
        if !others.isEmpty {
            VStack(alignment: .leading, spacing: 8) {
                Text(empty ? "Also waiting to be archived:" : "\(model.queueName) doesn't fill a disc yet. Also waiting to be archived:")
                    .font(.callout).foregroundStyle(.secondary)
                ForEach(others) { s in
                    HStack(spacing: 12) {
                        Image(systemName: s.kind == "Pictures" ? "photo.on.rectangle.angled" : "tray.full")
                            .font(.system(size: 22, weight: .light))
                            .foregroundStyle(Color.accentColor)
                            .frame(width: 32)
                        VStack(alignment: .leading, spacing: 3) {
                            Text("\(s.name)  ").font(.headline)
                                + Text(displayPath(s.path)).font(.caption).foregroundStyle(.secondary)
                            Text(sourceSummary(s)).font(.callout)
                            if !s.libraries.isEmpty {
                                Text("Left alone: \(s.libraries.joined(separator: ", ")).")
                                    .font(.caption).foregroundStyle(.secondary)
                            }
                        }
                        Spacer()
                        Button("Split \(s.name)") { Task { await model.split(s.path) } }
                            .buttonStyle(.borderedProminent)
                            .disabled(model.busy)
                    }
                    .padding(10)
                    .background(RoundedRectangle(cornerRadius: 9).fill(Color.accentColor.opacity(0.08)))
                    .overlay(RoundedRectangle(cornerRadius: 9).strokeBorder(Color.accentColor.opacity(0.3)))
                }
            }
            .padding(.top, 4)
        }
    }
}

/// "2,506 files, 35.18 GiB · about 1.5 discs (1 full disc)": a quick estimate, before measuring.
func sourceSummary(_ s: SourceInfo) -> String {
    if let e = s.error { return e }
    if s.files == 0 { return "nothing waiting" }
    let discs = s.full_discs == 0 ? "about \(Int((s.discs * 100).rounded()))% of a disc"
        : "about \(String(format: "%.1f", s.discs)) discs (\(plural(s.full_discs, "full disc")))"
    return "\(plural(s.files, "file")), \(fmtBytes(s.bytes)) · \(discs)"
}

// MARK: - 2 Make Disc Folders

struct MakeCard: View {
    @EnvironmentObject var model: AppModel
    @Binding var confirmMake: Bool

    var body: some View {
        StepCard(number: 2, title: "Make Disc Folders",
                 subtitle: "Moves each disc's files out of \(model.queueName) into its own folder in Downloads, ready to burn. Folder paths are kept."
                    + (model.plan?.removes_empty_folders == true ? " Folders in \(model.queueName) that end up empty go too." : "")) {
            if let plan = model.plan, !plan.parts.isEmpty {
                let partial = plan.parts.count > plan.full_parts ? plan.parts.last : nil
                VStack(alignment: .leading, spacing: 10) {
                    if plan.full_parts > 0 {
                        Text(names(Array(plan.parts.prefix(plan.full_parts + (model.includePartial && partial != nil ? 1 : 0)))))
                            .font(.callout)
                    } else if let p = partial {
                        Text("The ready files fill only \(String(format: "%.1f", p.fill_pct))% of a disc. Wait for more downloads, or make it anyway.")
                            .font(.callout)
                    }
                    HStack {
                        if let p = partial, plan.full_parts > 0 {
                            Toggle("Also make the partial disc (\(String(format: "%.1f", p.fill_pct))% full)", isOn: $model.includePartial)
                        }
                        Spacer()
                        Button {
                            if plan.full_parts == 0 { model.includePartial = true }
                            confirmMake = true
                        } label: {
                            Text(buttonTitle(plan)).padding(.horizontal, 6)
                        }
                        .buttonStyle(.borderedProminent)
                        .controlSize(.large)
                        .disabled(model.busy || model.planning || model.planStale)
                    }
                }
            } else {
                Text(model.planning ? "Waiting for the preview…" : "Nothing to make yet.")
                    .font(.callout).foregroundStyle(.secondary)
            }
        }
    }

    private func names(_ parts: [PlanPart]) -> String {
        let n = parts.map(\.folder)
        let list = n.count <= 2 ? n.joined(separator: " and ")
            : n.dropLast().joined(separator: ", ") + " and " + (n.last ?? "")
        return "Makes \(list). Nothing is burned."
    }

    private func buttonTitle(_ p: PlanReport) -> String {
        if p.full_parts == 0 { return "Make Partial Disc Folder" }
        let n = p.full_parts + (model.includePartial && p.parts.count > p.full_parts ? 1 : 0)
        return "Make \(plural(n, "Disc Folder"))"
    }
}

// MARK: - 3 Burn

struct BurnCard: View {
    @EnvironmentObject var model: AppModel
    @Binding var burnFolder: StagedFolder?
    @Binding var moveBack: StagedFolder?
    @Binding var pendingAdd: PendingAdd?

    var body: some View {
        StepCard(number: 3, title: "Burn",
                 subtitle: "One disc at a time, at 4x: write, verify, eject. A verified disc's folder moves to Burned. Drop files on a folder to add them.") {
            let staged = model.folders?.folders ?? []
            VStack(spacing: 8) {
                if staged.isEmpty {
                    HStack(spacing: 8) {
                        if model.foldersLoading { ProgressView().controlSize(.small) }
                        Text(model.foldersLoading ? "Looking for disc folders…" : "No disc folders are waiting. Make them in step 2.")
                            .foregroundStyle(.secondary)
                        Spacer()
                    }
                    .font(.callout)
                }
                ForEach(staged) { f in
                    StagedRow(folder: f, burnFolder: $burnFolder, moveBack: $moveBack, pendingAdd: $pendingAdd)
                }
                NewDiscDropZone(pendingAdd: $pendingAdd)
            }
            if let e = model.foldersError {
                Label(e, systemImage: "exclamationmark.triangle.fill").foregroundStyle(.orange).font(.callout)
            }
        }
    }
}

struct StagedRow: View {
    @EnvironmentObject var model: AppModel
    var folder: StagedFolder
    @Binding var burnFolder: StagedFolder?
    @Binding var moveBack: StagedFolder?
    @Binding var pendingAdd: PendingAdd?
    @State private var targeted = false

    var body: some View {
        let run = model.burnRun(for: folder)
        let pct = folder.fill_pct ?? 0
        HStack(spacing: 12) {
            Image(systemName: run == nil ? "folder.fill" : "opticaldisc.fill")
                .font(.system(size: 24))
                .foregroundStyle(run == nil ? Color.accentColor : .blue)
                .frame(width: 32)
            VStack(alignment: .leading, spacing: 5) {
                HStack(alignment: .firstTextBaseline) {
                    Text(folder.name).font(.headline)
                    Spacer()
                    Text(String(format: "%.1f%%", pct)).font(.headline).monospacedDigit()
                }
                FillBar(fraction: pct / 100, tint: folder.fits == false ? .red : .accentColor)
                if let run {
                    BurnProgressLine(run: run, blocks: folder.blocks)
                } else {
                    Text(details).font(.caption).foregroundStyle(folder.fits == false ? .red : .secondary).lineLimit(1)
                    if let n = folder.failed?.advice?.count {
                        Button { model.adviceFolder = folder } label: {
                            Label(n >= 2 ? "Failed \(n == 2 ? "twice" : "\(n) times"): what to try next" : "The last burn failed: what to try next",
                                  systemImage: n >= 2 ? "exclamationmark.octagon.fill" : "exclamationmark.triangle.fill")
                        }
                        .buttonStyle(.link).font(.caption)
                        .foregroundStyle(n >= 2 ? .red : .orange)
                    }
                }
            }
            if run == nil {
                Button("Burn…") { burnFolder = folder }
                    .buttonStyle(.borderedProminent)
                    .disabled(!model.burning.isEmpty || model.busy)
                    .help(model.burning.isEmpty ? "Check the disc, pick the speed, then burn" : "The drive is busy burning another disc")
                Menu {
                    Button("Show in Finder") { model.reveal([folder.folder]) }
                    Button("Add Files…") { pendingAdd = model.chooseFilesToAdd(to: folder) }
                    Divider()
                    Button("Move Back to \(model.queueName)…") { moveBack = folder }
                } label: { Image(systemName: "ellipsis.circle") }
                .menuStyle(.borderlessButton)
                .menuIndicator(.hidden)
                .fixedSize()
                .disabled(model.busy)
            }
        }
        .padding(10)
        .background(RoundedRectangle(cornerRadius: 9).fill(targeted ? Color.accentColor.opacity(0.14) : Color.primary.opacity(0.035)))
        .overlay(RoundedRectangle(cornerRadius: 9)
            .strokeBorder(targeted ? Color.accentColor : .clear, style: StrokeStyle(lineWidth: 2, dash: [5, 3])))
        .dropDestination(for: URL.self) { urls, _ in
            guard run == nil, !model.busy, !urls.isEmpty else { return false }
            pendingAdd = PendingAdd(urls: urls, target: folder)
            return true
        } isTargeted: { targeted = $0 && run == nil }
    }

    private var details: String {
        var s = "\(plural(folder.files, "file")) · \(fmtBytes(folder.bytes))"
        if let sub = folder.subfolders, !sub.isEmpty { s += " · folders: " + sub.joined(separator: ", ") }
        if folder.fits == false { s = "Too big for the disc. Move some files back. · " + s }
        return s
    }
}

struct BurnProgressLine: View {
    @EnvironmentObject var model: AppModel
    var run: BurnRun
    var blocks: Int

    var body: some View {
        TimelineView(.periodic(from: .now, by: 5)) { ctx in
            let total = Double(burnMinutes(blocks: blocks, speed: run.speed) * 60)
            let done = Double(run.elapsed_s) + ctx.date.timeIntervalSince(model.pollDate)
            HStack(spacing: 8) {
                ProgressView(value: min(done, total), total: total).frame(maxWidth: 220)
                Text("Burning at \(run.speed)x in Terminal · \(Int(done / 60)) of about \(Int(total / 60)) min (write, then verify)")
                    .font(.caption).foregroundStyle(.blue).lineLimit(1)
            }
        }
    }
}

struct NewDiscDropZone: View {
    @EnvironmentObject var model: AppModel
    @Binding var pendingAdd: PendingAdd?
    @State private var targeted = false

    var body: some View {
        HStack(spacing: 10) {
            Image(systemName: "plus.rectangle.on.folder").foregroundStyle(.secondary)
            Text("Drop videos or folders here to start a new disc folder\(next)")
                .foregroundStyle(.secondary)
            Spacer()
            Button("Choose…") { pendingAdd = model.chooseFilesToAdd(to: nil) }
                .disabled(model.busy)
        }
        .font(.callout)
        .padding(10)
        .background(RoundedRectangle(cornerRadius: 9).fill(targeted ? Color.accentColor.opacity(0.14) : .clear))
        .overlay(RoundedRectangle(cornerRadius: 9)
            .strokeBorder(targeted ? Color.accentColor : Color.secondary.opacity(0.35),
                          style: StrokeStyle(lineWidth: targeted ? 2 : 1, dash: [5, 3])))
        .dropDestination(for: URL.self) { urls, _ in
            guard !model.busy, !urls.isEmpty else { return false }
            pendingAdd = PendingAdd(urls: urls, target: nil)
            return true
        } isTargeted: { targeted = $0 }
    }

    private var next: String { model.folders.map { " (\($0.next_folder))" } ?? "" }
}

// MARK: - Burned

struct BurnedCard: View {
    @EnvironmentObject var model: AppModel
    @State private var showAll = false

    var body: some View {
        let burned = model.folders?.burned ?? []
        StepCard(number: nil, title: "Burned",
                 subtitle: "Verified discs. Their folders are kept in \(displayPath(model.folders?.burned_dir ?? "~/Downloads/Burned")); nothing is deleted.") {
            if burned.isEmpty {
                Text("Nothing here yet.").font(.callout).foregroundStyle(.secondary)
            } else {
                VStack(spacing: 0) {
                    ForEach(Array((showAll ? burned : Array(burned.prefix(4))).enumerated()), id: \.element.id) { i, b in
                        if i > 0 { Divider().padding(.leading, 30) }
                        HStack(spacing: 10) {
                            Image(systemName: "checkmark.seal.fill").foregroundStyle(.green).frame(width: 20)
                            Text(b.name)
                            Spacer()
                            Text(Date(timeIntervalSince1970: b.mtime), format: .dateTime.month(.abbreviated).day().hour().minute())
                                .foregroundStyle(.secondary).monospacedDigit()
                            Button { model.reveal([b.folder]) } label: { Image(systemName: "magnifyingglass") }
                                .buttonStyle(.borderless)
                                .help("Show in Finder")
                        }
                        .font(.callout)
                        .padding(.vertical, 6)
                    }
                }
                if burned.count > 4 {
                    Button(showAll ? "Show Fewer" : "Show All \(burned.count)") { showAll.toggle() }
                        .buttonStyle(.link).font(.callout)
                }
            }
        }
    }
}
