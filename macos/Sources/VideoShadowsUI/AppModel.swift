import AppKit
import Foundation
import Observation
import UserNotifications
import VideoShadowsCore

/// Sidebar destinations. Fixed items have ⌘1…⌘5; projects and tags are listed below them.
public enum SidebarItem: Hashable, Codable, Sendable {
    case discover, queue, library, clips, transcripts
    case project(String)
    case tag(String)

    public static let fixed: [SidebarItem] = [.discover, .queue, .library, .clips, .transcripts]

    public var title: String {
        switch self {
        case .discover: "Discover"
        case .queue: "Queue"
        case .library: "Library"
        case .clips: "Clips"
        case .transcripts: "Transcripts"
        case .project(let name): name
        case .tag(let name): name
        }
    }

    public var symbol: String {
        switch self {
        case .discover: "magnifyingglass"
        case .queue: "arrow.down.circle"
        case .library: "film.stack"
        case .clips: "scissors"
        case .transcripts: "text.quote"
        case .project: "folder"
        case .tag: "tag"
        }
    }
}

/// A unit of long-running engine work shown in the activity area.
public struct ActivityTask: Identifiable, Equatable, Sendable {
    public var id: String
    public var kind: String
    public var title: String
    public var phase: String = ""
    public var fraction: Double?
    public var jobID: String?
}

public struct LogLine: Identifiable, Equatable, Sendable {
    public let id = UUID()
    public var date = Date()
    public var level: String
    public var message: String
}

/// A plain-language message with an optional next step, shown in the window (never a modal for routine errors).
public struct Notice: Identifiable, Equatable, Sendable {
    public enum Kind: Sendable { case info, success, warning, error }
    public let id = UUID()
    public var kind: Kind
    public var title: String
    public var detail: String = ""
}

public struct DiscoveryError: Identifiable, Equatable, Sendable {
    public let id = UUID()
    public var url: String
    public var message: String
}

public enum QueueFilter: String, CaseIterable, Identifiable, Sendable {
    case active = "Active", queued = "Queued", running = "Downloading", failed = "Failed", cancelled = "Cancelled", done = "Done", removed = "Removed"
    public var id: String { rawValue }

    func matches(_ job: Job) -> Bool {
        switch self {
        case .active: job.status != .completed
        case .queued: job.status == .queued
        case .running: job.status == .running
        case .failed: job.status == .failed
        case .cancelled: job.status == .cancelled
        case .done: job.status == .completed
        case .removed: true
        }
    }
}

/// The single source of truth for the main window. All engine work goes through `EngineClient`;
/// nothing here blocks the main actor.
@MainActor
@Observable
public final class AppModel {
    // Engine
    public let engine: EngineClient?
    public private(set) var engineState: EngineState = .stopped
    public private(set) var hello: HelloInfo?
    public private(set) var tools: ToolsStatus?

    // Data
    public private(set) var jobs: [Job] = []
    public private(set) var removedJobs: [Job] = []
    public private(set) var progress: [String: VideoShadowsCore.Progress] = [:]
    public private(set) var activities: [String: ActivityTask] = [:]
    public private(set) var queueTask: String?
    public private(set) var log: [LogLine] = []
    public var notices: [Notice] = []

    // Discover
    public var urlText = ""
    public private(set) var candidates: [Candidate] = []
    public var checkedCandidates: Set<String> = []
    public private(set) var discoveryErrors: [DiscoveryError] = []
    public private(set) var inspectTask: String?
    public private(set) var lastInspectedURLs: [String] = []

    // Settings mirrored from the engine
    public var options = OutputOptions()
    public private(set) var profiles: [String: OutputOptions] = [:]
    public var notifications = false
    public var autoRun = true
    public var theme = "system"
    public var toolPath = ""
    public var metalModel = ""
    public var onboarded = true
    public var auth = SessionAuth()  // session only, never persisted
    public private(set) var watches: [WatchedSource] = []
    public private(set) var background: BackgroundStatus?
    public private(set) var diagnosticsReport: JSONValue?
    public private(set) var verification: [String: Bool] = [:]

    // UI state
    /// The sidebar section. Changing it clears the row selection, so the inspector and the
    /// selection commands never act on items that are not visible in the new section.
    public var selection: SidebarItem? = .discover {
        didSet { if selection != oldValue { selectedJobs = [] } }
    }
    public var searchText = ""
    public var queueFilter: QueueFilter = .active
    public var selectedJobs: Set<String> = []
    public var showInspector = true
    public var showLog = false
    public var focusURLField = false
    public var focusSearch = false
    public var focusedCandidate: String?
    public var toolbarURL = ""
    public var editingJob: Job?
    public var schedulingJobs: [Job] = []
    public var confirmRemove: [Job] = []
    public var confirmCleanPartials: [PartialDownload] = []
    public var transcriptQuery = ""
    public var transcriptWords = false
    public private(set) var transcriptHits: [TranscriptHit] = []
    public var playerRequest: PlayerRequest?

    private var thumbnails: [String: NSImage] = [:]
    private var thumbnailOrder: [String] = []
    private var listenTask: Task<Void, Never>?
    private var schedulerTask: Task<Void, Never>?
    private var wakeObserver: (any NSObjectProtocol)?
    public private(set) var refreshingJobs = false
    public private(set) var queueRefreshFailed = false
    private var refreshAgain = false
    private var refreshPending = false
    private var taskWaiters: [String: CheckedContinuation<String, Never>] = [:]
    private var taskResults: [String: JSONValue] = [:]
    private var finishedTasks: [String: String] = [:]

    public init(engine: EngineClient?) {
        self.engine = engine
        guard let engine else { return }
        listenTask = Task { [weak self] in
            for await message in engine.messages {
                guard let self else { return }
                self.handle(message)
            }
        }
    }

    /// Start the engine and the 5-second scheduler. Called once when the main window appears.
    public func start() async {
        guard let engine else { return }
        do {
            try await engine.start()
        } catch {
            post(.error, "VideoShadows could not start its engine.", error.localizedDescription)
        }
        if wakeObserver == nil {
            // After sleep the network and disks may have changed: refresh, and let the scheduler pick up due items.
            wakeObserver = NSWorkspace.shared.notificationCenter.addObserver(forName: NSWorkspace.didWakeNotification, object: nil, queue: .main) { [weak self] _ in
                Task { @MainActor in
                    await self?.refreshJobs()
                    await self?.refreshTools()
                }
            }
        }
        if schedulerTask == nil {
            schedulerTask = Task { [weak self] in
                while !Task.isCancelled {
                    try? await Task.sleep(for: .seconds(5))
                    await self?.schedulerTick()
                }
            }
        }
    }

    public func shutdown() async {
        schedulerTask?.cancel()
        listenTask?.cancel()
        await engine?.stop()
    }

    // MARK: Derived data

    public var queueJobs: [Job] {
        let source = queueFilter == .removed ? removedJobs : jobs.filter { !$0.isClip || $0.status != .completed }
        return filtered(source.filter { queueFilter.matches($0) })
    }

    public var libraryJobs: [Job] { filtered(jobs.filter { $0.status == .completed && !$0.isClip }) }
    public var clipJobs: [Job] { filtered(jobs.filter { $0.status == .completed && $0.isClip }) }

    public func jobs(for item: SidebarItem) -> [Job] {
        switch item {
        case .project(let name): filtered(jobs.filter { $0.project == name })
        case .tag(let name): filtered(jobs.filter { $0.tagList.contains(name) })
        case .library: libraryJobs
        case .clips: clipJobs
        default: queueJobs
        }
    }

    public var projects: [String] { Array(Set(jobs.map(\.project).filter { !$0.isEmpty })).sorted { $0.localizedStandardCompare($1) == .orderedAscending } }
    public var tags: [String] { Array(Set(jobs.flatMap(\.tagList))).sorted { $0.localizedStandardCompare($1) == .orderedAscending } }
    public var activeCount: Int { jobs.filter { $0.status == .queued || $0.status == .running }.count }
    public var libraryCount: Int { jobs.filter { $0.status == .completed && !$0.isClip }.count }
    public var isQueueRunning: Bool { queueTask != nil }
    public var isInspecting: Bool { inspectTask != nil }
    public var dueJobs: [Job] { jobs.filter { $0.status == .queued && !$0.isScheduled } }

    public func job(_ id: String) -> Job? { jobs.first { $0.id == id } ?? removedJobs.first { $0.id == id } }
    public var selectedJobList: [Job] { selectedJobs.compactMap(job) }

    private func filtered(_ list: [Job]) -> [Job] {
        let query = searchText.trimmingCharacters(in: .whitespaces)
        guard !query.isEmpty else { return list }
        return list.filter { job in
            [job.title, job.project, job.tags, job.output, job.id, job.creator, job.url].contains { $0.localizedCaseInsensitiveContains(query) }
        }
    }

    public var urlsInField: [String] {
        urlText.split(whereSeparator: \.isNewline).map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
    }

    // MARK: Engine messages

    func handle(_ message: EngineMessage) {
        switch message {
        case .state(let state):
            engineState = state
            switch state {
            case .running(let info):
                hello = info
                Task { await self.didConnect(info) }
            case .restarting:
                queueTask = nil
                inspectTask = nil
                activities = [:]
                progress = [:]
                post(.warning, "The engine stopped unexpectedly and is restarting.", "Running downloads were interrupted and will be retried from where they stopped.")
            case .failed(let message):
                post(.error, "The VideoShadows engine is not available.", message)
            default: break
            }
        case .event(let event):
            handle(event)
        }
    }

    func handle(_ event: EngineEvent) {
        switch event.name {
        case "jobs.changed":
            scheduleRefresh()
        case "task.started":
            let kind = event.data["kind"]?.string ?? "task"
            if let id = event.task { activities[id] = ActivityTask(id: id, kind: kind, title: Self.taskTitle(kind)) }
        case "task.finished":
            guard let id = event.task else { return }
            let status = event.data["status"]?.string ?? "failed"
            let kind = event.data["kind"]?.string ?? ""
            activities[id] = nil
            if id == queueTask {
                queueTask = nil
                progress = [:]
                queueFinished(status: status)
            }
            if id == inspectTask { inspectTask = nil }
            if status == "cancelled" { appendLog("info", "\(Self.taskTitle(kind)) stopped.") }
            scheduleRefresh()
            if let waiter = taskWaiters.removeValue(forKey: id) { waiter.resume(returning: status) } else { finishedTasks[id] = status }
        case "task.event":
            handleTaskEvent(event)
        case "log":
            appendLog(event.data["level"]?.string ?? "info", event.data["message"]?.string ?? "")
        default:
            break
        }
    }

    private func handleTaskEvent(_ event: EngineEvent) {
        let data = event.data
        let task = event.task ?? ""
        switch event.type {
        case "candidate":
            if let candidate: Candidate = try? data["candidate"]?.decode(), !candidates.contains(where: { $0.url == candidate.url }) {
                candidates.append(candidate)
                checkedCandidates.insert(candidate.ref)
            }
        case "discovery_error":
            let url = data["url"]?.string ?? ""
            let message = data["message"]?.string ?? "Could not read this address."
            discoveryErrors.append(DiscoveryError(url: url, message: message))
            appendLog("warning", "\(url): \(message)")
        case "progress":
            let fraction = data["percent"]?.double.map { min(1, max(0, $0 / 100)) }
            let phase = data["phase"]?.string ?? "Downloading"
            if let jobID = data["job_id"]?.string {
                progress[jobID] = .init(fraction: fraction, bytesPerSecond: data["speed"]?.double, eta: data["eta"]?.double, phase: phase)
            }
            activities[task]?.fraction = fraction
            activities[task]?.phase = phase
        case "phase":
            activities[task]?.phase = data["phase"]?.string ?? ""
            if let jobID = data["job_id"]?.string { progress[jobID, default: .init()].phase = data["phase"]?.string ?? "" }
        case "job":
            if let jobID = data["job_id"]?.string, let status = data["status"]?.string {
                if status != "running" { progress[jobID] = nil }
                if status == "failed", let error = data["error"]?.string { appendLog("error", error) }
            }
            scheduleRefresh()
        case "queued":
            scheduleRefresh()
        case "log":
            appendLog(data["level"]?.string ?? "info", data["message"]?.string ?? "")
        case "result":
            taskResults[task] = data
            if let message = data["message"]?.string, !message.isEmpty { appendLog("info", message) }
        case "error":
            taskResults[task] = data
            let message = data["message"]?.string ?? "The operation failed."
            appendLog("error", message)
            post(.error, "\(activities[task]?.title ?? "The operation") failed.", message)
        case "diagnostics":
            diagnosticsReport = data["report"]
        case "verification":
            if let id = data["job_id"]?.string { verification[id] = data["ok"]?.bool ?? false }
            if data["ok"]?.bool == false {
                post(.error, "A library item failed verification.", data["errors"]?.array?.compactMap(\.string).joined(separator: "\n") ?? "")
            }
        case "relink":
            appendLog(data["ok"]?.bool == true ? "info" : "warning", (data["output"]?.string ?? data["error"]?.string) ?? "")
        default:
            break
        }
    }

    static func taskTitle(_ kind: String) -> String {
        [
            "run": "Downloading", "quick_download": "Quick Download", "inspect": "Inspecting", "clip": "Exporting clip",
            "transcribe": "Transcribing", "verify": "Verifying", "relink": "Relinking", "import_bundles": "Importing bundles",
            "export_collection": "Exporting collection", "export_excerpts": "Exporting excerpts", "doctor": "Checking tools",
            "correct_transcript": "Saving transcript",
        ][kind] ?? "Working"
    }

    private func didConnect(_ info: HelloInfo) async {
        if let migration = info.migration, migration.status == "migrated" {
            post(.success, "Your VideoBot library was copied to VideoShadows.", "The original VideoBot folder was left untouched.")
        }
        if !info.ready {
            post(.error, "Your VideoBot library could not be opened yet.", info.migration?.message ?? "Quit VideoBot, then reopen VideoShadows.")
            return
        }
        await loadSettings()
        await refreshJobs()
        await refreshTools()
        await refreshBackground()
    }

    // MARK: Refresh

    private func scheduleRefresh() {
        guard !refreshPending else { return }
        refreshPending = true
        Task {
            try? await Task.sleep(for: .milliseconds(150))
            refreshPending = false
            await refreshJobs()
        }
    }

    public func refreshJobs() async {
        guard let engine else { return }
        if refreshingJobs {
            refreshAgain = true
            return
        }
        refreshingJobs = true
        defer {
            refreshingJobs = false
            if refreshAgain {
                refreshAgain = false
                scheduleRefresh()
            }
        }
        let all: [Job]
        do {
            all = try await engine.jobSnapshot()
            try Task.checkCancellation()
        } catch is CancellationError {
            return
        } catch {
            queueRefreshFailed = true
            return
        }
        queueRefreshFailed = false
        jobs = all.filter { !$0.removed }.sorted { ($0.status.sortOrder, -$0.priority, $0.created) < ($1.status.sortOrder, -$1.priority, $1.created) }
        removedJobs = all.filter(\.removed)
        selectedJobs.formIntersection(Set(all.map(\.id)))
    }

    public func refreshTools() async {
        guard let engine else { return }
        tools = try? await engine.request("tools.status", as: ToolsStatus.self)
    }

    public func refreshBackground() async {
        guard let engine else { return }
        background = try? await engine.request("background.status", as: BackgroundStatus.self)
    }

    func loadSettings() async {
        guard let engine else { return }
        if let values = try? await engine.request("settings.get", ["keys": JSONValue(["options", "notifications", "auto_run", "theme", "tool_path", "metal_model", "onboarded"])]) {
            let v = values["values"]
            if let o: OutputOptions = try? v?["options"]?.decode() { options = o }
            notifications = v?["notifications"]?.bool ?? false
            autoRun = v?["auto_run"]?.bool ?? true
            theme = v?["theme"]?.string ?? "system"
            toolPath = v?["tool_path"]?.string ?? ""
            metalModel = v?["metal_model"]?.string ?? ""
            onboarded = v?["onboarded"]?.bool ?? false
            applyTheme()
        }
        await loadProfiles()
        await loadWatches()
    }

    func loadProfiles() async {
        guard let engine, let result = try? await engine.request("profiles.list") else { return }
        profiles = (result["profiles"]?.object ?? [:]).compactMapValues { try? $0.decode(OutputOptions.self) }
    }

    func loadWatches() async {
        if let list: [WatchedSource] = await call("watches.list", key: "watches", quiet: true) { watches = list }
    }

    // MARK: Calls

    /// Send a request; on failure show a plain message (unless `quiet`) and return nil.
    @discardableResult
    func call(_ method: String, _ params: JSONValue = [:], quiet: Bool = false) async -> JSONValue? {
        guard let engine else { return nil }
        do {
            return try await engine.request(method, params)
        } catch is CancellationError {
            return nil
        } catch {
            if !quiet { post(.error, "That didn’t work.", error.localizedDescription) }
            return nil
        }
    }

    func call<T: Decodable>(_ method: String, _ params: JSONValue = [:], key: String, quiet: Bool = false) async -> T? {
        guard let result = await call(method, params, quiet: quiet) else { return nil }
        return try? result[key]?.decode(T.self)
    }

    /// Start an engine task and return its id.
    @discardableResult
    func startTask(_ method: String, _ params: JSONValue, jobID: String? = nil) async -> String? {
        guard let id = await call(method, params)?["task"]?.string else { return nil }
        if activities[id] == nil { activities[id] = ActivityTask(id: id, kind: method, title: Self.taskTitle(method)) }
        activities[id]?.jobID = jobID
        return id
    }

    /// Wait for a task to finish; returns its status and its result event data.
    func waitForTask(_ id: String) async -> (status: String, result: JSONValue?) {
        let status: String
        if let finished = finishedTasks.removeValue(forKey: id) {
            status = finished
        } else {
            status = await withCheckedContinuation { taskWaiters[id] = $0 }
        }
        return (status, taskResults.removeValue(forKey: id))
    }

    public func cancelTask(_ id: String) async {
        await call("task.cancel", ["task": .string(id)], quiet: true)
    }

    public func stopAll() async {
        for id in activities.keys { await cancelTask(id) }
    }

    // MARK: Discover

    public func inspect() async {
        let urls = urlsInField
        guard !urls.isEmpty else {
            post(.info, "Paste one or more web addresses first.", "Put each address on its own line, or drop links onto the window.")
            return
        }
        candidates = []
        checkedCandidates = []
        discoveryErrors = []
        lastInspectedURLs = urls
        var params: JSONValue = ["urls": JSONValue(urls), "options": (try? JSONValue.from(options)) ?? [:]]
        if !auth.isEmpty, case .object(var dict) = params { dict["auth"] = auth.json; params = .object(dict) }
        inspectTask = await startTask("inspect", params)
        if let inspectTask {
            let (status, _) = await waitForTask(inspectTask)
            if status == "completed" || status == "partial", candidates.isEmpty, discoveryErrors.isEmpty {
                post(.info, "No downloadable media was found.", "Check the address, or try the page that plays the video.")
            }
        }
    }

    public func reviewFailed() async {
        urlText = discoveryErrors.map(\.url).joined(separator: "\n")
        await inspect()
    }

    public func quickDownload() async {
        let urls = urlsInField
        guard !urls.isEmpty else { return post(.info, "Paste one or more web addresses first.") }
        var params: JSONValue = ["urls": JSONValue(urls), "options": (try? JSONValue.from(options)) ?? [:]]
        if !auth.isEmpty, case .object(var dict) = params { dict["auth"] = auth.json; params = .object(dict) }
        if let id = await startTask("queue.quick", params) {
            queueTask = id
            urlText = ""
            selection = .queue
        }
    }

    /// Add checked candidates to the queue; optionally start downloading right away.
    public func addChecked(start: Bool) async {
        let refs = candidates.map(\.ref).filter(checkedCandidates.contains)
        guard !refs.isEmpty else { return post(.info, "Select at least one item to download.") }
        guard let result = await call("jobs.add", ["refs": JSONValue(refs), "options": (try? JSONValue.from(options)) ?? [:]]) else { return }
        let added = result["added"]?.int ?? 0, existing = result["existing"]?.int ?? 0
        candidates.removeAll { refs.contains($0.ref) }
        checkedCandidates.subtract(refs)
        await refreshJobs()
        if existing > 0 { post(.info, "\(existing) item\(existing == 1 ? " was" : "s were") already in your queue or library.") }
        if start, added + existing > 0 { await runQueue(ids: result["ids"]?.array?.compactMap(\.string)) }
    }

    public func addURLs(from text: String) {
        let limited = String(text.prefix(1_048_576))
        let urls = limited.split(whereSeparator: \.isNewline).map { $0.trimmingCharacters(in: .whitespaces) }
            .filter { $0.hasPrefix("http://") || $0.hasPrefix("https://") }
        guard !urls.isEmpty else { return post(.info, "No web addresses found.", "Each address should start with https://.") }
        var seen = Set(urlsInField)
        let fresh = urls.filter { seen.insert($0).inserted }
        urlText = (urlsInField + fresh).joined(separator: "\n")
        selection = .discover
    }

    public func pasteURLs() {
        if let text = NSPasteboard.general.string(forType: .string) { addURLs(from: text) }
    }

    public func importURLs(from file: URL) {
        guard let size = try? file.resourceValues(forKeys: [.fileSizeKey]).fileSize, size <= 1_048_576,
              let text = try? String(contentsOf: file, encoding: .utf8) else {
            return post(.error, "That file can’t be imported.", "Choose a plain-text file under 1 MB with one address per line.")
        }
        addURLs(from: text)
    }

    public func thumbnail(for ref: String) async -> NSImage? {
        if let image = thumbnails[ref] { return image }
        guard let result = await call("thumbnail", ["ref": .string(ref)], quiet: true), let encoded = result["data"]?.string,
              !encoded.isEmpty, let data = Data(base64Encoded: encoded), let image = NSImage(data: data) else { return nil }
        thumbnails[ref] = image
        thumbnailOrder.append(ref)
        if thumbnailOrder.count > 200 { thumbnails[thumbnailOrder.removeFirst()] = nil }
        return image
    }

    // MARK: Queue

    public func runQueue(ids: [String]? = nil) async {
        guard queueTask == nil else { return }
        var params: JSONValue = ["auth": auth.json]
        if let ids, case .object(var dict) = params { dict["ids"] = JSONValue(ids); params = .object(dict) }
        queueTask = await startTask("queue.run", params)
    }

    public func toggleQueue() async {
        if let queueTask { await cancelTask(queueTask) } else { await runQueue() }
    }

    func schedulerTick() async {
        guard autoRun, engineState.isRunning, queueTask == nil, !dueJobs.isEmpty else { return }
        await runQueue()
    }

    public func retry(_ ids: [String]) async {
        guard !ids.isEmpty else { return }
        await call("jobs.retry", ["ids": JSONValue(ids)])
        await refreshJobs()
    }

    public func remove(_ ids: [String], undoManager: UndoManager?) async {
        guard !ids.isEmpty else { return }
        await call("jobs.remove", ["ids": JSONValue(ids)])
        await refreshJobs()
        undoManager?.registerUndo(withTarget: self) { model in
            Task { @MainActor in await model.restore(ids, undoManager: undoManager) }
        }
        undoManager?.setActionName(ids.count == 1 ? "Remove Item" : "Remove \(ids.count) Items")
        post(.info, ids.count == 1 ? "Removed 1 item." : "Removed \(ids.count) items.", "Downloaded files were not deleted. Choose Edit › Undo to bring them back.")
    }

    public func restore(_ ids: [String], undoManager: UndoManager?) async {
        await call("jobs.restore", ["ids": JSONValue(ids)])
        await refreshJobs()
        undoManager?.registerUndo(withTarget: self) { model in
            Task { @MainActor in await model.remove(ids, undoManager: undoManager) }
        }
    }

    public func organize(_ ids: [String], priority: Int?, notBefore: Date?) async {
        var params: [String: JSONValue] = ["ids": JSONValue(ids)]
        if let priority { params["priority"] = .number(Double(priority)) }
        params["not_before"] = .number(notBefore?.timeIntervalSince1970 ?? 0)
        await call("jobs.organize", .object(params))
        await refreshJobs()
    }

    public func reprioritize(_ ids: [String], by delta: Int) async {
        for id in ids {
            guard let job = job(id) else { continue }
            await call("jobs.organize", ["ids": JSONValue([id]), "priority": .number(Double(max(-100, min(100, job.priority + delta))))])
        }
        await refreshJobs()
    }

    public func edit(_ id: String, options: OutputOptions) async -> Bool {
        guard await call("jobs.edit", ["id": .string(id), "options": (try? JSONValue.from(options)) ?? [:]]) != nil else { return false }
        await refreshJobs()
        post(.success, "Download settings updated.")
        return true
    }

    public func findPartials(_ ids: [String]) async {
        let list: [PartialDownload] = await call("jobs.partials", ["ids": JSONValue(ids)], key: "partials") ?? []
        if list.isEmpty { post(.info, "No partial downloads to clean up.") } else { confirmCleanPartials = list }
    }

    public func deletePartials(_ partials: [PartialDownload]) async {
        let list: [PartialDownload] = await call("jobs.partials", ["ids": JSONValue(partials.map(\.id)), "delete": true], key: "partials") ?? []
        post(.success, "Cleaned up \(list.count) partial download\(list.count == 1 ? "" : "s").")
    }

    private func queueFinished(status: String) {
        let failed = jobs.filter { $0.status == .failed }.count
        appendLog("info", "Queue \(status).")
        guard notifications, status != "cancelled", Bundle.main.bundleIdentifier != nil else { return }
        let content = UNMutableNotificationContent()
        content.title = status == "completed" ? "Downloads finished" : "Downloads finished with problems"
        content.body = failed > 0 ? "\(failed) item\(failed == 1 ? "" : "s") failed. Open VideoShadows to retry." : "Your library is up to date."
        UNUserNotificationCenter.current().add(UNNotificationRequest(identifier: UUID().uuidString, content: content, trigger: nil))
    }

    // MARK: Library

    public func verify(_ ids: [String]) async {
        let completed = ids.filter { job($0)?.status == .completed }
        guard !completed.isEmpty else { return post(.info, "Select downloaded items to verify.") }
        for id in completed { verification[id] = nil }
        guard let task = await startTask("library.verify", ["ids": JSONValue(completed)]) else { return }
        let (status, _) = await waitForTask(task)
        let failed = completed.filter { verification[$0] == false }.count
        if status == "completed", failed == 0 { post(.success, "All \(completed.count) item\(completed.count == 1 ? "" : "s") verified — checksums match.") }
    }

    public func exportLibrary(to url: URL) async {
        if let result = await call("library.export", ["path": .string(url.path)]) {
            post(.success, "Exported \(result["count"]?.int ?? 0) items.", url.lastPathComponent)
        }
    }

    public func exportCollection(_ ids: [String], to folder: URL) async {
        await startTask("library.export_collection", ["ids": JSONValue(ids), "destination": .string(folder.path)])
    }

    public func relink(_ ids: [String], root: URL) async {
        await startTask("library.relink", ["ids": JSONValue(ids), "root": .string(root.path)])
    }

    public func importBundles(from root: URL) async {
        await startTask("library.import", ["root": .string(root.path)])
    }

    public func searchTranscripts() async {
        let query = transcriptQuery.trimmingCharacters(in: .whitespaces)
        guard !query.isEmpty else { transcriptHits = []; return }
        transcriptHits = await call("transcripts.search", ["query": .string(query), "words": .bool(transcriptWords)], key: "results") ?? []
    }

    public func revealInFinder(_ path: String) {
        guard !path.isEmpty else { return }
        let url = URL(fileURLWithPath: path)
        if FileManager.default.fileExists(atPath: path) {
            NSWorkspace.shared.activateFileViewerSelecting([url])
        } else {
            post(.warning, "That folder has moved or been deleted.", "Use Library › Relink Moved Items to find it again.")
        }
    }

    public func copyToPasteboard(_ text: String) {
        NSPasteboard.general.clearContents()
        NSPasteboard.general.setString(text, forType: .string)
    }

    public func jobJSON(_ job: Job) -> String {
        guard let json = try? JSONValue.from(job), let data = try? JSONSerialization.data(withJSONObject: JSONSerialization.jsonObject(with: JSONEncoder.bridge.encode(json)), options: [.prettyPrinted, .sortedKeys]) else { return "{}" }
        return String(decoding: data, as: UTF8.self)
    }

    // MARK: Settings

    public func saveOptions() async {
        await call("settings.set", ["key": "options", "value": (try? JSONValue.from(options)) ?? [:]])
    }

    public func setSetting(_ key: String, _ value: JSONValue) async {
        await call("settings.set", ["key": .string(key), "value": value])
        if key == "tool_path" { await refreshTools() }
        if key == "theme" { applyTheme() }
    }

    public func applyTheme() {
        guard NSApp != nil else { return }
        NSApp.appearance = switch theme {
        case "dark": NSAppearance(named: .darkAqua)
        case "light": NSAppearance(named: .aqua)
        default: nil
        }
    }

    public func setNotifications(_ enabled: Bool) async {
        if enabled, Bundle.main.bundleIdentifier != nil {
            let granted = (try? await UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound])) ?? false
            if !granted {
                notifications = false
                post(.warning, "Notifications are turned off for VideoShadows.", "Allow them in System Settings › Notifications › VideoShadows.")
                return
            }
        }
        notifications = enabled
        await setSetting("notifications", .bool(enabled))
    }

    public func applyProfile(_ name: String) {
        if let profile = profiles[name] { options = profile }
        Task { await saveOptions() }
    }

    public func saveProfile(_ name: String) async {
        let trimmed = name.trimmingCharacters(in: .whitespaces)
        guard !trimmed.isEmpty else { return }
        await call("profiles.save", ["name": .string(trimmed), "options": (try? JSONValue.from(options)) ?? [:]])
        await loadProfiles()
        post(.success, "Saved preset “\(trimmed)”.")
    }

    public func deleteProfile(_ name: String) async {
        await call("profiles.delete", ["name": .string(name)])
        await loadProfiles()
    }

    public func addWatch(url: String, minutes: Int) async -> Bool {
        guard let result = await call("watches.add", ["url": .string(url), "minutes": .number(Double(minutes)), "options": (try? JSONValue.from(options)) ?? [:]]) else { return false }
        watches = (try? result["watches"]?.decode([WatchedSource].self)) ?? watches
        return true
    }

    public func removeWatch(_ url: String) async {
        if let result = await call("watches.remove", ["url": .string(url)]) {
            watches = (try? result["watches"]?.decode([WatchedSource].self)) ?? []
        }
    }

    public func setBackground(_ enabled: Bool) async {
        if let result = await call("background.set", ["enabled": .bool(enabled)]) { background = try? result.decode() }
    }

    public func disableLegacyBackground() async {
        if let result = await call("background.disable_legacy") {
            background = try? result.decode()
            post(.success, "VideoBot’s background queue is turned off.", "Its files were left in place.")
        }
    }

    public func runDiagnostics() async {
        diagnosticsReport = nil
        if let id = await startTask("diagnostics.run", [:]) { _ = await waitForTask(id) }
        await refreshTools()
    }

    public func backup(to url: URL) async {
        if await call("backup.create", ["path": .string(url.path)]) != nil { post(.success, "Backup saved.", url.lastPathComponent) }
    }

    public func restoreBackup(_ source: URL, to target: URL) async {
        if await call("backup.restore", ["source": .string(source.path), "target": .string(target.path)]) != nil {
            post(.success, "Backup restored to a new database.", "Your current library was not changed. The restored copy is at \(target.path).")
        }
    }

    public func exportSupport(to url: URL) async {
        let activity = log.suffix(500).map { "\($0.date.ISO8601Format()) [\($0.level)] \($0.message)" }.joined(separator: "\n")
        if await call("support.export", ["path": .string(url.path), "diagnostics": diagnosticsReport ?? [:], "activity": .string(activity)]) != nil {
            post(.success, "Support report saved.", "Addresses and sign-in details are removed from it.")
        }
    }

    public func completeOnboarding() async {
        onboarded = true
        await setSetting("onboarded", true)
    }

    // MARK: Messages

    public func post(_ kind: Notice.Kind, _ title: String, _ detail: String = "") {
        let notice = Notice(kind: kind, title: title, detail: detail)
        notices.append(notice)
        if notices.count > 3 { notices.removeFirst(notices.count - 3) }
        appendLog(kind == .error ? "error" : kind == .warning ? "warning" : "info", detail.isEmpty ? title : "\(title) \(detail)")
        if kind != .error {
            Task {
                try? await Task.sleep(for: .seconds(6))
                self.notices.removeAll { $0.id == notice.id }
            }
        }
    }

    public func dismiss(_ notice: Notice) { notices.removeAll { $0.id == notice.id } }

    public func appendLog(_ level: String, _ message: String) {
        guard !message.isEmpty else { return }
        log.append(LogLine(level: level, message: message))
        if log.count > 2000 { log.removeFirst(log.count - 2000) }
    }

    public var statusText: String {
        if let first = activities.values.sorted(by: { $0.id < $1.id }).first {
            return first.phase.isEmpty ? first.title + "…" : first.phase.prefix(1).uppercased() + first.phase.dropFirst()
        }
        switch engineState {
        case .starting: return "Starting engine…"
        case .restarting: return "Restarting engine…"
        case .failed: return "Engine unavailable"
        case .stopped: return engine == nil ? "Preview" : "Engine stopped"
        case .running: break
        }
        if activeCount > 0 { return "\(activeCount) waiting in queue" }
        return "Ready"
    }

    // MARK: Fixtures (previews, screenshots, tests)

    public func loadFixture(jobs: [Job], candidates: [Candidate] = [], progress: [String: VideoShadowsCore.Progress] = [:], tools: ToolsStatus? = nil) {
        self.jobs = jobs.filter { !$0.removed }
        self.removedJobs = jobs.filter(\.removed)
        self.candidates = candidates
        self.checkedCandidates = Set(candidates.prefix(2).map(\.ref))
        self.progress = progress
        self.tools = tools
        self.profiles = ["Archive Best": OutputOptions(), "Editing H.264": { var o = OutputOptions(); o.editingCompatible = true; return o }()]
        self.engineState = .running(HelloInfo(protocolVersion: 1, engineVersion: "3.0.0", dataDir: "", database: "", ready: true))
        if progress.isEmpty == false { queueTask = "fixture" }
    }
}

/// Request to open a media item in the player window.
public struct PlayerRequest: Hashable, Codable, Sendable {
    public var jobID: String
    public var seek: Double?
    public init(jobID: String, seek: Double? = nil) { self.jobID = jobID; self.seek = seek }
}
