// Test mode: drives the same model the window uses, without showing a window, and saves PNGs of
// the views. Used to test the app against a scratch queue and to make the guide's pictures.
//
//   BLURAY_SNAPSHOT=<dir> BLURAY_SNAPSHOT_STEPS="load,shot:main,make,shot:made" "Blu-ray Archiver"
//
// Steps: load | split:sharedvm|pictures|PATH (then load) | shot:NAME[:WxH] | detail:I:NAME |
//        burnsheet:I:NAME | advice:I:NAME (the checklist after a failed burn) | make | make-partial | add:I|new:PATH | moveback:I |
//        burnstart:I (only with a mock BLURAY_TOOL) | fakeburn:I:SECONDS | dump
import AppKit
import SwiftUI

@MainActor
enum Snapshot {
    static func run(dir: String) {
        setvbuf(stdout, nil, _IOLBF, 0)
        let app = NSApplication.shared
        app.setActivationPolicy(.accessory)
        let model = AppModel()
        let out = URL(fileURLWithPath: dir)
        try? FileManager.default.createDirectory(at: out, withIntermediateDirectories: true)
        let steps = (ProcessInfo.processInfo.environment["BLURAY_SNAPSHOT_STEPS"] ?? "load,shot:main")
            .split(separator: ",").map(String.init)
        Task { @MainActor in
            for step in steps {
                print("step:", step)
                await perform(step, model: model, out: out)
            }
            exit(0)
        }
        app.run()
    }

    private static func perform(_ step: String, model: AppModel, out: URL) async {
        let a = step.split(separator: ":", maxSplits: 2).map(String.init)
        let staged = model.folders?.folders ?? []
        func folder(_ s: String) -> StagedFolder? { Int(s).flatMap { $0 < staged.count ? staged[$0] : nil } }
        switch a[0] {
        case "load":
            await model.refreshAll()
        case "split":
            let path = a[1] == "pictures" ? Tool.pictures : a[1] == "sharedvm" ? Tool.sharedVM : a[1]
            await model.split(path, refresh: false)
        case "shot":
            let size = a.count > 2 ? parseSize(a[2]) : CGSize(width: 920, height: 1250)
            await render(ContentView().environmentObject(model), size: size, name: a[1], out: out)
        case "detail":
            guard let plan = model.plan, let i = Int(a[1]), i < plan.parts.count else { return fail(step) }
            await render(DiscDetailView(ref: DiscRef(index: i + 1, part: plan.parts[i])).environmentObject(model),
                         size: CGSize(width: 780, height: 580), name: a[2], out: out)
        case "burnsheet":
            guard let f = folder(a[1]) else { return fail(step) }
            let r = await model.burnCheck(f)
            guard case .success(let c) = r else { print("burn check failed:", r); return }
            print("burn check problems:", c.problems)
            await render(BurnSheet(folder: f, check: c).environmentObject(model),
                         size: CGSize(width: 540, height: 400), name: a[2], out: out, fit: true)
        case "advice":
            guard let f = folder(a[1]), f.failed != nil else { return fail(step) }
            await render(AdviceSheet(folder: f, burnFolder: .constant(nil)).environmentObject(model),
                         size: CGSize(width: 540, height: 400), name: a[2], out: out, fit: true)
        case "make", "make-partial":
            await model.makeDiscFolders(includePartial: a[0] == "make-partial")
        case "add":
            let target = a[1] == "new" ? nil : folder(a[1])
            await model.add([URL(fileURLWithPath: a[2])], to: target)
        case "moveback":
            guard let f = folder(a[1]) else { return fail(step) }
            await model.moveBack(f)
        case "burnstart":
            guard Tool.script.contains("mock"), let f = folder(a[1]) else {
                print("burnstart refused: BLURAY_TOOL must be the mock burner")
                exit(3)
            }
            print("startBurn:", await model.startBurn(f, speed: "4") ?? "ok")
        case "fakeburn":                       // pictures only: show a folder as if it were burning
            guard let f = folder(a[1]), var d = model.drive else { return fail(step) }
            d.burning = [BurnRun(pid: 1, folder: f.folder, speed: "4", elapsed_s: Int(a[2]) ?? 600)]
            model.drive = d
            model.pollDate = Date()
        case "dump":
            dump(model)
        default:
            fail(step)
        }
    }

    private static func fail(_ step: String) { print("step failed:", step) }

    private static func parseSize(_ s: String) -> CGSize {
        let p = s.split(separator: "x").compactMap { Double($0) }
        return p.count == 2 ? CGSize(width: p[0], height: p[1]) : CGSize(width: 920, height: 1250)
    }

    private static func dump(_ m: AppModel) {
        print("plan:", m.plan.map { "\($0.parts.count) parts, \($0.full_parts) full, ready \($0.ready_files) files" } ?? "none",
              "| error:", m.planError ?? "-", "| stale:", m.planStale)
        for p in m.plan?.parts ?? [] { print("  part", p.folder, p.fill_pct, p.full, p.files, p.entries?.count ?? -1) }
        print("folders:", (m.folders?.folders ?? []).map { "\($0.name) \($0.fill_pct ?? 0)% \($0.files) files" },
              "| next:", m.folders?.next_folder ?? "-", "| burned:", (m.folders?.burned ?? []).map(\.name))
        print("drive:", m.drive.map { "\($0.drive) burning=\($0.burning)" } ?? "none")
        print("splitting:", m.queuePath, "| libraries:", m.plan?.libraries ?? [], "| removes empty:", m.plan?.removes_empty_folders ?? false)
        for s in m.sources?.sources ?? [] {
            print("  source", s.name, s.current ? "(current)" : "", sourceSummary(s), "| left alone:", s.libraries)
        }
        print("suggested:", m.otherSources.map(\.name))
        if let n = m.notice { print("notice:", n.kind, n.title, "\n  detail:", n.detail.replacingOccurrences(of: "\n", with: "\n  ")) }
    }

    /// Draws a view offscreen, in light and dark, to NAME-light.png and NAME-dark.png.
    private static func render<V: View>(_ view: V, size: CGSize, name: String, out: URL, fit: Bool = false) async {
        for (suffix, appearance) in [("light", NSAppearance.Name.aqua), ("dark", .darkAqua)] {
            let host = NSHostingView(rootView: view)
            host.frame = CGRect(origin: .zero, size: size)
            if fit {
                let ideal = host.fittingSize
                host.frame.size = CGSize(width: size.width, height: max(ideal.height, 50))
            }
            let window = NSWindow(contentRect: host.frame, styleMask: [.borderless], backing: .buffered, defer: false)
            window.appearance = NSAppearance(named: appearance)
            window.contentView = host
            window.layoutIfNeeded()
            try? await Task.sleep(nanoseconds: 600_000_000)
            host.layoutSubtreeIfNeeded()
            host.display()
            guard let rep = host.bitmapImageRepForCachingDisplay(in: host.bounds) else { continue }
            host.cacheDisplay(in: host.bounds, to: rep)
            let url = out.appendingPathComponent("\(name)-\(suffix).png")
            try? rep.representation(using: .png, properties: [:])?.write(to: url)
            print("wrote", url.path)
            window.contentView = nil
        }
    }
}
