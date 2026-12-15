import Foundation

/// Queue/library state of a job, as stored by the engine.
public enum JobStatus: String, Codable, Sendable, CaseIterable {
    case queued, running, completed, failed, cancelled

    public var label: String {
        switch self {
        case .queued: "Queued"
        case .running: "Downloading"
        case .completed: "Done"
        case .failed: "Failed"
        case .cancelled: "Cancelled"
        }
    }

    /// SF Symbol shown next to the label (status is never conveyed by colour alone).
    public var symbol: String {
        switch self {
        case .queued: "clock"
        case .running: "arrow.down.circle"
        case .completed: "checkmark.circle.fill"
        case .failed: "exclamationmark.triangle.fill"
        case .cancelled: "xmark.circle"
        }
    }

    public var isIdle: Bool { self != .running }
    public var sortOrder: Int { [.running: 0, .queued: 1, .failed: 2, .cancelled: 3, .completed: 4][self] ?? 9 }
}

/// Output, limit and safety options (mirrors `videoshadows.models.Options`; cookies are never part of it).
public struct OutputOptions: Codable, Sendable, Equatable, Hashable {
    public var destination: String
    public var quality: String = "best"
    public var container: String = "native"
    public var audioOnly: Bool = false
    public var audioFormat: String = "mp3"
    public var audioBitrate: Int = 192
    public var accurateRange: Bool = false
    public var rateLimit: Int = 0
    public var project: String = ""
    public var tags: String = ""
    public var subtitles: String = ""
    public var automaticSubtitles: Bool = false
    public var thumbnail: Bool = false
    public var embedMetadata: Bool = true
    public var editingCompatible: Bool = false
    public var segmentStart: Double?
    public var segmentEnd: Double?
    public var maxPages: Int = 50
    public var maxItems: Int = 2000
    public var maxBytes: Int64 = 10 * 1024 * 1024 * 1024
    public var minFreeBytes: Int64 = 512 * 1024 * 1024
    public var retries: Int = 3
    public var cooldown: Double = 5
    public var rightsNotes: String = "Unknown — verify rights before reuse."

    public init(destination: String = NSHomeDirectory() + "/Downloads/VideoShadows") {
        self.destination = destination
    }

    enum CodingKeys: String, CodingKey {
        case destination, quality, container, project, tags, subtitles, thumbnail, retries, cooldown
        case audioOnly = "audio_only", audioFormat = "audio_format", audioBitrate = "audio_bitrate"
        case accurateRange = "accurate_range", rateLimit = "rate_limit"
        case automaticSubtitles = "automatic_subtitles", embedMetadata = "embed_metadata"
        case editingCompatible = "editing_compatible", segmentStart = "segment_start", segmentEnd = "segment_end"
        case maxPages = "max_pages", maxItems = "max_items", maxBytes = "max_bytes", minFreeBytes = "min_free_bytes"
        case rightsNotes = "rights_notes"
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        let d = OutputOptions()
        destination = try c.decodeIfPresent(String.self, forKey: .destination) ?? d.destination
        quality = try c.decodeIfPresent(String.self, forKey: .quality) ?? d.quality
        container = try c.decodeIfPresent(String.self, forKey: .container) ?? d.container
        audioOnly = try c.decodeIfPresent(Bool.self, forKey: .audioOnly) ?? d.audioOnly
        audioFormat = try c.decodeIfPresent(String.self, forKey: .audioFormat) ?? d.audioFormat
        audioBitrate = try c.decodeIfPresent(Int.self, forKey: .audioBitrate) ?? d.audioBitrate
        accurateRange = try c.decodeIfPresent(Bool.self, forKey: .accurateRange) ?? d.accurateRange
        rateLimit = try c.decodeIfPresent(Int.self, forKey: .rateLimit) ?? d.rateLimit
        project = try c.decodeIfPresent(String.self, forKey: .project) ?? d.project
        tags = try c.decodeIfPresent(String.self, forKey: .tags) ?? d.tags
        subtitles = try c.decodeIfPresent(String.self, forKey: .subtitles) ?? d.subtitles
        automaticSubtitles = try c.decodeIfPresent(Bool.self, forKey: .automaticSubtitles) ?? d.automaticSubtitles
        thumbnail = try c.decodeIfPresent(Bool.self, forKey: .thumbnail) ?? d.thumbnail
        embedMetadata = try c.decodeIfPresent(Bool.self, forKey: .embedMetadata) ?? d.embedMetadata
        editingCompatible = try c.decodeIfPresent(Bool.self, forKey: .editingCompatible) ?? d.editingCompatible
        segmentStart = try c.decodeIfPresent(Double.self, forKey: .segmentStart)
        segmentEnd = try c.decodeIfPresent(Double.self, forKey: .segmentEnd)
        maxPages = try c.decodeIfPresent(Int.self, forKey: .maxPages) ?? d.maxPages
        maxItems = try c.decodeIfPresent(Int.self, forKey: .maxItems) ?? d.maxItems
        maxBytes = try c.decodeIfPresent(Int64.self, forKey: .maxBytes) ?? d.maxBytes
        minFreeBytes = try c.decodeIfPresent(Int64.self, forKey: .minFreeBytes) ?? d.minFreeBytes
        retries = try c.decodeIfPresent(Int.self, forKey: .retries) ?? d.retries
        cooldown = try c.decodeIfPresent(Double.self, forKey: .cooldown) ?? d.cooldown
        rightsNotes = try c.decodeIfPresent(String.self, forKey: .rightsNotes) ?? d.rightsNotes
    }

    /// One-line summary such as "1080p · MP4" or "Audio · MP3 192 kbps".
    public var summary: String {
        if audioOnly { return "Audio · \(audioFormat.uppercased())" + (["wav", "flac"].contains(audioFormat) ? "" : " \(audioBitrate) kbps") }
        let height = quality == "best" ? "Best quality" : quality == "worst" ? "Smallest" : "Up to \(quality)p"
        let format = editingCompatible ? "H.264 for editing" : container == "native" ? "Original format" : container.uppercased()
        return "\(height) · \(format)"
    }

    public static let qualities = ["best", "2160", "1440", "1080", "720", "480", "360", "worst"]
    public static let containers = ["native", "mp4", "webm"]
    public static let audioFormats = ["mp3", "m4a", "flac", "wav", "opus"]
    public static let bitrates = [64, 96, 128, 192, 256, 320]
}

/// Session-only authentication. Held in memory by the app; never written to settings or profiles.
public struct SessionAuth: Sendable, Equatable {
    public var cookieBrowser: String = ""
    public var cookieFile: String = ""
    public init(cookieBrowser: String = "", cookieFile: String = "") {
        self.cookieBrowser = cookieBrowser
        self.cookieFile = cookieFile
    }
    public var json: JSONValue { ["cookie_browser": .string(cookieBrowser), "cookie_file": .string(cookieFile)] }
    public var isEmpty: Bool { cookieBrowser.isEmpty && cookieFile.isEmpty }
    public static let browsers = ["", "chrome", "chromium", "firefox", "edge", "brave", "safari"]
}

public struct Job: Codable, Sendable, Identifiable, Equatable, Hashable {
    public var id: String
    public var status: JobStatus
    public var title: String
    public var url: String
    public var extractor: String
    public var creator: String
    public var duration: Double?
    public var hasThumbnail: Bool
    public var options: OutputOptions
    public var project: String
    public var tags: String
    public var attempts: Int
    public var error: String
    public var output: String
    public var priority: Int
    public var notBefore: Double
    public var created: Double
    public var updated: Double
    public var removed: Bool
    public var revision: Int
    public var isClip: Bool

    enum CodingKeys: String, CodingKey {
        case id, status, title, url, extractor, creator, duration, options, project, tags, attempts, error, output
        case priority, created, updated, removed, revision
        case hasThumbnail = "has_thumbnail", notBefore = "not_before", isClip = "is_clip"
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = try c.decode(String.self, forKey: .id)
        status = (try? c.decode(JobStatus.self, forKey: .status)) ?? .failed
        title = try c.decodeIfPresent(String.self, forKey: .title) ?? ""
        url = try c.decodeIfPresent(String.self, forKey: .url) ?? ""
        extractor = try c.decodeIfPresent(String.self, forKey: .extractor) ?? ""
        creator = try c.decodeIfPresent(String.self, forKey: .creator) ?? ""
        duration = try c.decodeIfPresent(Double.self, forKey: .duration)
        hasThumbnail = try c.decodeIfPresent(Bool.self, forKey: .hasThumbnail) ?? false
        options = try c.decodeIfPresent(OutputOptions.self, forKey: .options) ?? OutputOptions()
        project = try c.decodeIfPresent(String.self, forKey: .project) ?? ""
        tags = try c.decodeIfPresent(String.self, forKey: .tags) ?? ""
        attempts = try c.decodeIfPresent(Int.self, forKey: .attempts) ?? 0
        error = try c.decodeIfPresent(String.self, forKey: .error) ?? ""
        output = try c.decodeIfPresent(String.self, forKey: .output) ?? ""
        priority = try c.decodeIfPresent(Int.self, forKey: .priority) ?? 0
        notBefore = try c.decodeIfPresent(Double.self, forKey: .notBefore) ?? 0
        created = try c.decodeIfPresent(Double.self, forKey: .created) ?? 0
        updated = try c.decodeIfPresent(Double.self, forKey: .updated) ?? 0
        removed = try c.decodeIfPresent(Bool.self, forKey: .removed) ?? false
        revision = try c.decodeIfPresent(Int.self, forKey: .revision) ?? 0
        isClip = try c.decodeIfPresent(Bool.self, forKey: .isClip) ?? false
    }

    public init(id: String, status: JobStatus, title: String, url: String = "", creator: String = "",
                duration: Double? = nil, options: OutputOptions = OutputOptions(), attempts: Int = 0,
                error: String = "", output: String = "", priority: Int = 0, notBefore: Double = 0,
                created: Double = 0, isClip: Bool = false) {
        self.id = id; self.status = status; self.title = title; self.url = url; self.extractor = ""
        self.creator = creator; self.duration = duration; self.hasThumbnail = false; self.options = options
        self.project = options.project; self.tags = options.tags; self.attempts = attempts; self.error = error
        self.output = output; self.priority = priority; self.notBefore = notBefore; self.created = created
        self.updated = created; self.removed = false; self.revision = 0; self.isClip = isClip
    }

    public var displayTitle: String { title.isEmpty ? (url.isEmpty ? "Untitled" : url) : title }
    public var tagList: [String] { tags.split(separator: ",").map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty } }
    public var isScheduled: Bool { notBefore > Date().timeIntervalSince1970 }
    public var createdDate: Date { Date(timeIntervalSince1970: created) }
    public var updatedDate: Date { Date(timeIntervalSince1970: updated) }
}

public struct Candidate: Codable, Sendable, Identifiable, Equatable, Hashable {
    public var ref: String
    public var title: String
    public var url: String
    public var extractor: String
    public var creator: String
    public var duration: Double?
    public var hasThumbnail: Bool
    public var formats: [String]
    public var direct: Bool
    public var id: String { ref }

    enum CodingKeys: String, CodingKey {
        case ref, title, url, extractor, creator, duration, formats, direct
        case hasThumbnail = "has_thumbnail"
    }

    public init(ref: String, title: String, url: String, creator: String = "", duration: Double? = nil, formats: [String] = []) {
        self.ref = ref; self.title = title; self.url = url; self.extractor = ""; self.creator = creator
        self.duration = duration; self.hasThumbnail = false; self.formats = formats; self.direct = false
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        ref = try c.decode(String.self, forKey: .ref)
        title = try c.decodeIfPresent(String.self, forKey: .title) ?? ""
        url = try c.decodeIfPresent(String.self, forKey: .url) ?? ""
        extractor = try c.decodeIfPresent(String.self, forKey: .extractor) ?? ""
        creator = try c.decodeIfPresent(String.self, forKey: .creator) ?? ""
        duration = try c.decodeIfPresent(Double.self, forKey: .duration)
        hasThumbnail = try c.decodeIfPresent(Bool.self, forKey: .hasThumbnail) ?? false
        formats = try c.decodeIfPresent([String].self, forKey: .formats) ?? []
        direct = try c.decodeIfPresent(Bool.self, forKey: .direct) ?? false
    }

    public var displayTitle: String { title.isEmpty ? url : title }
    public var formatSummary: String { formats.isEmpty ? "Chosen at download" : formats.prefix(4).joined(separator: ", ") }
}

public struct MigrationInfo: Codable, Sendable, Equatable {
    public var status: String
    public var ok: Bool
    public var message: String
    public var files: Int?
    public init(status: String, ok: Bool, message: String) { self.status = status; self.ok = ok; self.message = message }
}

public struct HelloInfo: Codable, Sendable, Equatable {
    public var protocolVersion: Int
    public var engineVersion: String
    public var dataDir: String
    public var database: String
    public var ready: Bool
    public var migration: MigrationInfo?
    public var pid: Int?

    enum CodingKeys: String, CodingKey {
        case ready, migration, pid, database
        case protocolVersion = "protocol", engineVersion = "engine_version", dataDir = "data_dir"
    }

    public init(protocolVersion: Int, engineVersion: String, dataDir: String, database: String, ready: Bool,
                migration: MigrationInfo? = nil, pid: Int? = nil) {
        self.protocolVersion = protocolVersion; self.engineVersion = engineVersion; self.dataDir = dataDir
        self.database = database; self.ready = ready; self.migration = migration; self.pid = pid
    }
}

public struct ToolsStatus: Codable, Sendable, Equatable {
    public var tools: [String: String?]
    public var ready: Bool
    public var jsRuntime: String
    public var toolPath: String

    enum CodingKeys: String, CodingKey { case tools, ready, jsRuntime = "js_runtime", toolPath = "tool_path" }

    public init(tools: [String: String?], ready: Bool, jsRuntime: String, toolPath: String) {
        self.tools = tools; self.ready = ready; self.jsRuntime = jsRuntime; self.toolPath = toolPath
    }

    public func path(_ name: String) -> String? { tools[name] ?? nil }
    public var missing: [String] { ["ffmpeg", "ffprobe"].filter { path($0) == nil } }
}

public struct BundleFile: Codable, Sendable, Equatable, Hashable, Identifiable {
    public var name: String
    public var bytes: Int64?
    public var sha256: String?
    public var path: String
    public var id: String { path }
}

public struct MediaInfo: Codable, Sendable, Equatable {
    public var job: Job
    public var media: String
    public var files: [BundleFile]
    public var manifest: JSONValue?
    public var markers: [Double]
    public var excerpts: [Excerpt]
    public var error: String
}

public struct Excerpt: Codable, Sendable, Equatable, Hashable, Identifiable {
    public var name: String
    public var start: Double
    public var end: Double
    public var id: String { "\(name)-\(start)-\(end)" }
    public init(name: String, start: Double, end: Double) { self.name = name; self.start = start; self.end = end }
}

public struct TranscriptSegment: Codable, Sendable, Equatable, Hashable, Identifiable {
    public var start: Double
    public var end: Double
    public var text: String
    public var id: String { "\(start)-\(end)" }
    public init(start: Double, end: Double, text: String) { self.start = start; self.end = end; self.text = text }
}

public struct Transcript: Codable, Sendable, Equatable {
    public var segments: [TranscriptSegment]
    public var model: String?
    public var language: String?
    public var folder: String?
    public var machineGenerated: Bool?

    enum CodingKeys: String, CodingKey { case segments, model, language, folder, machineGenerated = "machine_generated" }
}

public struct TranscriptHit: Codable, Sendable, Equatable, Hashable, Identifiable {
    public var jobId: String
    public var ordinal: Int
    public var start: Double
    public var end: Double
    public var text: String
    public var title: String
    public var id: String { "\(jobId)#\(ordinal)" }

    enum CodingKeys: String, CodingKey { case ordinal, start, end, text, title, jobId = "job_id" }
}

public struct WatchedSource: Codable, Sendable, Equatable, Hashable, Identifiable {
    public var url: String
    public var minutes: Int
    public var last: Double?
    public var id: String { url }
}

public struct PartialDownload: Codable, Sendable, Equatable, Hashable, Identifiable {
    public var id: String
    public var path: String
    public var bytes: Int64
}

public struct BackgroundStatus: Codable, Sendable, Equatable {
    public var enabled: Bool
    public var legacyActive: Bool
    enum CodingKeys: String, CodingKey { case enabled, legacyActive = "legacy_active" }
}

/// A transfer's live progress, from `progress` events.
public struct Progress: Sendable, Equatable {
    public var fraction: Double?
    public var bytesPerSecond: Double?
    public var eta: Double?
    public var phase: String
    public init(fraction: Double? = nil, bytesPerSecond: Double? = nil, eta: Double? = nil, phase: String = "Downloading") {
        self.fraction = fraction; self.bytesPerSecond = bytesPerSecond; self.eta = eta; self.phase = phase
    }
}

public enum Format {
    public static func duration(_ seconds: Double?) -> String {
        guard let seconds, seconds.isFinite, seconds > 0 else { return "—" }
        let s = Int(seconds.rounded())
        return s >= 3600 ? String(format: "%d:%02d:%02d", s / 3600, s / 60 % 60, s % 60) : String(format: "%d:%02d", s / 60, s % 60)
    }

    /// A playhead position such as "0:04" or "1:02:05" (zero is a valid position, unlike a duration).
    public static func clock(_ seconds: Double) -> String {
        guard seconds.isFinite, seconds >= 0 else { return "0:00" }
        let s = Int(seconds)
        return s >= 3600 ? String(format: "%d:%02d:%02d", s / 3600, s / 60 % 60, s % 60) : String(format: "%d:%02d", s / 60, s % 60)
    }

    public static func timecode(_ seconds: Double) -> String {
        guard seconds.isFinite, seconds >= 0 else { return "00:00:00.000" }
        let ms = Int((seconds * 1000).rounded())
        return String(format: "%02d:%02d:%02d.%03d", ms / 3_600_000, ms / 60000 % 60, ms / 1000 % 60, ms % 1000)
    }

    public static func bytes(_ value: Int64?) -> String {
        guard let value else { return "—" }
        return ByteCountFormatter.string(fromByteCount: value, countStyle: .file)
    }

    public static func speed(_ bps: Double?) -> String? {
        guard let bps, bps > 0 else { return nil }
        return ByteCountFormatter.string(fromByteCount: Int64(bps), countStyle: .file) + "/s"
    }

    public static func eta(_ seconds: Double?) -> String? {
        guard let seconds, seconds.isFinite, seconds >= 0 else { return nil }
        let formatter = DateComponentsFormatter()
        formatter.unitsStyle = .abbreviated
        formatter.allowedUnits = seconds >= 3600 ? [.hour, .minute] : [.minute, .second]
        return (formatter.string(from: seconds) ?? "") + " left"
    }
}
