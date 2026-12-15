import AppKit
import SwiftUI
import Testing
@testable import VideoShadowsCore
@testable import VideoShadowsUI

@MainActor
@Suite("App model")
struct AppModelTests {
    @Test func taskEventsDriveCandidatesProgressAndStatus() {
        let model = AppModel(engine: nil)
        model.handle(EngineEvent(name: "task.started", task: "t1", data: ["kind": "inspect"]))
        #expect(model.activities["t1"]?.title == "Inspecting")
        model.handle(EngineEvent(name: "task.event", task: "t1", data: ["type": "candidate", "candidate": ["ref": "c9", "title": "Clip", "url": "https://e.org/v"]]))
        model.handle(EngineEvent(name: "task.event", task: "t1", data: ["type": "candidate", "candidate": ["ref": "c10", "title": "Dup", "url": "https://e.org/v"]]))
        #expect(model.candidates.map(\.ref) == ["c9"])
        #expect(model.checkedCandidates == ["c9"])
        model.handle(EngineEvent(name: "task.event", task: "t1", data: ["type": "progress", "job_id": "j1", "percent": 42, "speed": 1000, "eta": 7]))
        #expect(model.progress["j1"]?.fraction == 0.42)
        #expect(model.activities["t1"]?.fraction == 0.42)
        model.handle(EngineEvent(name: "task.event", task: "t1", data: ["type": "discovery_error", "url": "https://bad", "message": "Nope"]))
        #expect(model.discoveryErrors.count == 1)
        model.handle(EngineEvent(name: "task.finished", task: "t1", data: ["kind": "inspect", "status": "completed"]))
        #expect(model.activities.isEmpty)
    }

    /// Regression: a row selected in Queue stayed selected after switching to Library, so the
    /// inspector said "2 Items Selected" with one visible row and commands acted on hidden items.
    @Test func changingSectionClearsTheRowSelection() {
        let model = Fixtures.model(selection: .queue)
        model.selectedJobs = Set(model.jobs.prefix(1).map(\.id))
        #expect(!model.selectedJobs.isEmpty)
        model.selection = .queue
        #expect(!model.selectedJobs.isEmpty, "re-selecting the same section keeps the selection")
        model.selection = .library
        #expect(model.selectedJobs.isEmpty)
    }

    @Test func engineRestartClearsRunningState() {
        let model = Fixtures.model()
        #expect(model.isQueueRunning)
        model.handle(.state(.restarting(attempt: 1, after: 0.5)))
        #expect(!model.isQueueRunning)
        #expect(model.progress.isEmpty)
        #expect(model.notices.last?.kind == .warning)
    }

    @Test func filtersAndSidebarGroups() {
        let model = Fixtures.model()
        #expect(model.projects == ["Civic Archive", "Coastal Survey"])
        #expect(model.tags.contains("harbor"))
        #expect(model.libraryJobs.count == 3)
        #expect(model.clipJobs.count == 1)
        model.queueFilter = .failed
        #expect(model.queueJobs.map(\.id) == ["a4"])
        model.queueFilter = .active
        model.searchText = "ferry"
        #expect(model.queueJobs.map(\.id) == ["a2"])
        #expect(model.jobs(for: .project("Coastal Survey")).isEmpty)  // search still applies
        model.searchText = ""
        #expect(model.jobs(for: .project("Coastal Survey")).count == 3)
        #expect(model.activeCount == 3)
    }

    @Test func addingURLsKeepsOnlyWebAddressesAndDeduplicates() {
        let model = AppModel(engine: nil)
        model.addURLs(from: "https://a.example/1\nnot a url\nhttps://a.example/1\nhttp://b.example/2")
        #expect(model.urlsInField == ["https://a.example/1", "http://b.example/2"])
        model.addURLs(from: "https://c.example/3")
        #expect(model.urlsInField.count == 3)
    }

    @Test func sidebarSelectionRoundTrips() {
        for item in SidebarItem.fixed + [.project("Civic Archive"), .tag("harbor")] {
            #expect(ContentView.decode(ContentView.encode(item)) == item)
        }
        #expect(ContentView.decode("garbage") == .discover)
    }
}

/// Renders the main views offscreen in light and dark and writes PNGs when
/// VIDEOSHADOWS_SCREENSHOT_DIR is set.
@MainActor
@Suite("Rendering and accessibility", .serialized)
struct RenderingTests {
    static let outputDir = ProcessInfo.processInfo.environment["VIDEOSHADOWS_SCREENSHOT_DIR"].map(URL.init(fileURLWithPath:))

    func host<V: View>(_ view: V, size: CGSize, dark: Bool) -> (NSWindow, NSView) {
        _ = NSApplication.shared
        let hosting = NSHostingView(rootView: view.frame(width: size.width, height: size.height))
        let window = NSWindow(contentRect: CGRect(origin: .zero, size: size), styleMask: [.titled, .resizable, .fullSizeContentView], backing: .buffered, defer: false)
        window.isReleasedWhenClosed = false
        window.appearance = NSAppearance(named: dark ? .darkAqua : .aqua)
        window.contentView = hosting
        hosting.layoutSubtreeIfNeeded()
        RunLoop.main.run(until: Date().addingTimeInterval(0.3))
        hosting.layoutSubtreeIfNeeded()
        return (window, hosting)
    }

    func snapshot(_ view: NSView) -> NSBitmapImageRep? {
        guard let rep = view.bitmapImageRepForCachingDisplay(in: view.bounds) else { return nil }
        view.cacheDisplay(in: view.bounds, to: rep)
        return rep
    }

    func save(_ rep: NSBitmapImageRep, _ name: String) throws {
        guard let dir = Self.outputDir else { return }
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        try rep.representation(using: .png, properties: [:])?.write(to: dir.appendingPathComponent(name + ".png"))
    }

    /// Distinct colours in a coarse sample: a blank render has one or two.
    func colourVariety(_ rep: NSBitmapImageRep) -> Int {
        var colours = Set<String>()
        for x in stride(from: 0, to: rep.pixelsWide, by: max(1, rep.pixelsWide / 40)) {
            for y in stride(from: 0, to: rep.pixelsHigh, by: max(1, rep.pixelsHigh / 40)) {
                if let c = rep.colorAt(x: x, y: y) { colours.insert(String(format: "%.1f%.1f%.1f", c.redComponent, c.greenComponent, c.blueComponent)) }
            }
        }
        return colours.count
    }

    struct Case {
        var name: String
        var selection: SidebarItem
    }

    static let cases = [Case(name: "discover", selection: .discover), Case(name: "queue", selection: .queue),
                        Case(name: "library", selection: .library), Case(name: "clips", selection: .clips)]

    @Test(arguments: [false, true])
    func mainViewsRender(dark: Bool) throws {
        for item in Self.cases {
            let model = Fixtures.model(selection: item.selection)
            model.selectedJobs = item.selection == .library ? ["b1"] : item.selection == .queue ? ["a1"] : []
            model.focusedCandidate = item.selection == .discover ? "c1" : nil
            let view = NavigationSplitView {
                SidebarView(model: model)
            } detail: {
                detail(model, item.selection)
                    .safeAreaInset(edge: .bottom, spacing: 0) { ActivityBar(model: model) }
            }
            .inspector(isPresented: .constant(true)) { InspectorView(model: model) }
            let (window, hosted) = host(view, size: CGSize(width: 1180, height: 700), dark: dark)
            let rep = try #require(snapshot(hosted))
            #expect(colourVariety(rep) > 3, "\(item.name) rendered blank")
            try save(rep, "\(item.name)-\(dark ? "dark" : "light")")
            window.close()
        }
    }

    @ViewBuilder func detail(_ model: AppModel, _ item: SidebarItem) -> some View {
        switch item {
        case .discover: DiscoverPreview(model: model)
        case .queue: QueueView(model: model)
        default: LibraryView(model: model, item: item)
        }
    }

    @Test(arguments: [false, true])
    func settingsRender(dark: Bool) throws {
        let model = Fixtures.model()
        for (name, view) in [("settings-downloads", AnyView(DownloadSettings(model: model))), ("settings-tools", AnyView(ToolsSettings(model: model)))] {
            let (window, hosted) = host(view, size: CGSize(width: 560, height: 640), dark: dark)
            let rep = try #require(snapshot(hosted))
            #expect(colourVariety(rep) > 4)
            try save(rep, "\(name)-\(dark ? "dark" : "light")")
            window.close()
        }
    }

    @Test func statusIsNotColourOnly() {
        for status in JobStatus.allCases {
            #expect(!status.label.isEmpty && !status.symbol.isEmpty)
        }
        #expect(Set(JobStatus.allCases.map(\.symbol)).count == JobStatus.allCases.count)
    }
}

/// Discover with its URL editor bound to a throwaway focus state (FocusState needs a view).
struct DiscoverPreview: View {
    var model: AppModel
    @FocusState private var focused: Bool
    var body: some View { DiscoverView(model: model, urlFieldFocused: $focused) }
}
