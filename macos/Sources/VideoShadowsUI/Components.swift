import SwiftUI
import UniformTypeIdentifiers
import VideoShadowsCore

/// Status shown as symbol + text (never colour alone).
struct StatusLabel: View {
    var job: Job
    var progress: VideoShadowsCore.Progress?

    var body: some View {
        let status = job.status
        Label {
            Text(text)
        } icon: {
            Image(systemName: job.isScheduled && status == .queued ? "calendar.badge.clock" : status.symbol)
                .foregroundStyle(tint)
        }
        .accessibilityElement(children: .combine)
        .accessibilityLabel("Status: \(text)")
    }

    private var text: String {
        if job.status == .running, let phase = progress?.phase, !phase.isEmpty, phase.lowercased() != "downloading" { return phase }
        if job.status == .queued, job.isScheduled { return "Scheduled" }
        return job.status.label
    }

    private var tint: Color {
        switch job.status {
        case .completed: .green
        case .failed: .orange
        case .running: .accentColor
        case .queued, .cancelled: .secondary
        }
    }
}

/// Determinate progress with speed and time remaining, or an indeterminate bar while the size is unknown.
struct JobProgressView: View {
    var progress: VideoShadowsCore.Progress

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            if let fraction = progress.fraction {
                ProgressView(value: fraction)
                    .accessibilityValue("\(Int(fraction * 100)) percent")
            } else {
                ProgressView().progressViewStyle(.linear)
            }
            Text(detail)
                .font(.caption)
                .monospacedDigit()
                .foregroundStyle(.secondary)
                .lineLimit(1)
        }
        .accessibilityElement(children: .combine)
        .accessibilityLabel("Progress")
    }

    private var detail: String {
        var parts: [String] = []
        if let fraction = progress.fraction { parts.append("\(Int(fraction * 100))%") }
        if let speed = Format.speed(progress.bytesPerSecond) { parts.append(speed) }
        if let eta = Format.eta(progress.eta) { parts.append(eta) }
        return parts.isEmpty ? (progress.phase.isEmpty ? "Starting…" : progress.phase) : parts.joined(separator: " · ")
    }
}

/// In-window messages: quiet success, plain errors with a next step.
struct NoticeStack: View {
    @Bindable var model: AppModel
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        VStack(spacing: 8) {
            ForEach(model.notices) { notice in
                HStack(alignment: .firstTextBaseline, spacing: 8) {
                    Image(systemName: symbol(notice.kind))
                        .foregroundStyle(tint(notice.kind))
                        .accessibilityHidden(true)
                    VStack(alignment: .leading, spacing: 2) {
                        Text(notice.title).font(.callout).bold()
                        if !notice.detail.isEmpty {
                            Text(notice.detail).font(.callout).foregroundStyle(.secondary).textSelection(.enabled)
                        }
                    }
                    Spacer(minLength: 8)
                    Button {
                        model.dismiss(notice)
                    } label: {
                        Image(systemName: "xmark")
                            .frame(width: 24, height: 24)
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.borderless)
                    .help("Dismiss")
                    .accessibilityLabel("Dismiss message")
                }
                .padding(.horizontal, 16)
                .padding(.vertical, 12)
                .frame(maxWidth: 560, alignment: .leading)
                .modifier(GlassBackground())
                .transition(reduceMotion ? .opacity : .move(edge: .bottom).combined(with: .opacity))
                .accessibilityElement(children: .contain)
                .accessibilityAddTraits(.isStaticText)
            }
        }
        .padding(16)
        .animation(reduceMotion ? nil : .snappy, value: model.notices)
    }

    private func symbol(_ kind: Notice.Kind) -> String {
        switch kind {
        case .info: "info.circle.fill"
        case .success: "checkmark.circle.fill"
        case .warning: "exclamationmark.triangle.fill"
        case .error: "xmark.octagon.fill"
        }
    }

    private func tint(_ kind: Notice.Kind) -> Color {
        switch kind {
        case .info: .accentColor
        case .success: .green
        case .warning: .orange
        case .error: .red
        }
    }
}

/// Liquid Glass on macOS 26+, a standard material before that.
struct GlassBackground: ViewModifier {
    func body(content: Content) -> some View {
        if #available(macOS 26, *) {
            content.glassEffect(.regular, in: .rect(cornerRadius: 12))
        } else {
            content.background(.regularMaterial, in: .rect(cornerRadius: 12))
        }
    }
}

/// Bottom bar: what the engine is doing, overall progress, Stop and the activity log toggle.
struct ActivityBar: View {
    @Bindable var model: AppModel

    var body: some View {
        HStack(spacing: 8) {
            engineIndicator
            Text(model.statusText)
                .font(.callout)
                .foregroundStyle(.secondary)
                .lineLimit(1)
                .accessibilityLabel("Status: \(model.statusText)")
            if let task = model.activities.values.sorted(by: { $0.id < $1.id }).first {
                if let fraction = task.fraction {
                    ProgressView(value: fraction).frame(width: 120)
                        .accessibilityLabel("\(task.title) progress")
                } else {
                    ProgressView().controlSize(.small)
                        .accessibilityLabel("\(task.title) in progress")
                }
            }
            Spacer()
            if let tools = model.tools, !tools.missing.isEmpty {
                SettingsLink {
                    Label("Missing: \(tools.missing.joined(separator: ", "))", systemImage: "wrench.and.screwdriver")
                }
                .buttonStyle(.borderless)
                .help("FFmpeg is needed to download and clip. Open Settings › Tools to fix this.")
            }
            if !model.activities.isEmpty {
                Button("Stop", systemImage: "stop.fill") { Task { await model.stopAll() } }
                    .help("Stop all running work (⌘.)")
            }
            Toggle(isOn: $model.showLog) {
                Label("Activity", systemImage: "list.bullet.rectangle")
            }
            .toggleStyle(.button)
            .help("Show the activity log")
        }
        .labelStyle(.titleAndIcon)
        .controlSize(.small)
        .padding(.horizontal, 16)
        .padding(.vertical, 8)
        .background(.bar)
    }

    @ViewBuilder private var engineIndicator: some View {
        switch model.engineState {
        case .running:
            Image(systemName: "circle.fill").font(.system(size: 7)).foregroundStyle(.green)
                .accessibilityLabel("Engine running")
        case .failed:
            Image(systemName: "exclamationmark.triangle.fill").foregroundStyle(.orange)
                .accessibilityLabel("Engine unavailable")
        default:
            ProgressView().controlSize(.mini).accessibilityLabel("Engine starting")
        }
    }
}

struct ActivityLogView: View {
    var model: AppModel

    var body: some View {
        ScrollViewReader { proxy in
            List(model.log) { line in
                HStack(alignment: .firstTextBaseline, spacing: 8) {
                    Text(line.date, format: .dateTime.hour().minute().second())
                        .monospacedDigit()
                        .foregroundStyle(.secondary)
                    Image(systemName: line.level == "error" ? "xmark.octagon" : line.level == "warning" ? "exclamationmark.triangle" : "info.circle")
                        .foregroundStyle(line.level == "error" ? .red : line.level == "warning" ? .orange : .secondary)
                        .accessibilityLabel(line.level)
                    Text(line.message).textSelection(.enabled)
                }
                .font(.callout)
                .id(line.id)
            }
            .overlay {
                if model.log.isEmpty {
                    ContentUnavailableView("No Activity Yet", systemImage: "list.bullet.rectangle", description: Text("Downloads, checks and errors appear here."))
                }
            }
            .onChange(of: model.log.count) { if let last = model.log.last { proxy.scrollTo(last.id, anchor: .bottom) } }
        }
        .frame(minHeight: 120, idealHeight: 180)
    }
}

/// The shared output-options form used by Settings › Downloads, the Edit Download sheet and presets.
struct OutputOptionsForm: View {
    @Binding var options: OutputOptions
    var chooseFolder: () -> Void

    var body: some View {
        Section("Output") {
            LabeledContent("Save to") {
                HStack {
                    Text(options.destination).lineLimit(1).truncationMode(.middle).foregroundStyle(.secondary)
                    Button("Choose…", action: chooseFolder)
                }
            }
            Picker("Quality", selection: $options.quality) {
                ForEach(OutputOptions.qualities, id: \.self) { q in
                    Text(q == "best" ? "Best available" : q == "worst" ? "Smallest" : "Up to \(q)p").tag(q)
                }
            }
            .disabled(options.audioOnly)
            Picker("Format", selection: $options.container) {
                Text("Original").tag("native")
                Text("MP4").tag("mp4")
                Text("WebM").tag("webm")
            }
            .disabled(options.audioOnly || options.editingCompatible)
            Toggle("Make H.264/AAC copies for editing apps", isOn: $options.editingCompatible)
            Toggle("Audio only", isOn: $options.audioOnly)
            if options.audioOnly {
                Picker("Audio format", selection: $options.audioFormat) {
                    ForEach(OutputOptions.audioFormats, id: \.self) { Text($0.uppercased()).tag($0) }
                }
                Picker("Bitrate", selection: $options.audioBitrate) {
                    ForEach(OutputOptions.bitrates, id: \.self) { Text("\($0) kbps").tag($0) }
                }
                .disabled(["wav", "flac"].contains(options.audioFormat))
            }
        }
        Section("Organize") {
            TextField("Project", text: $options.project, prompt: Text("None"))
            TextField("Tags", text: $options.tags, prompt: Text("Comma-separated"))
            TextField("Rights notes", text: $options.rightsNotes, axis: .vertical)
                .lineLimit(1...3)
        }
        Section("Extras") {
            TextField("Subtitle languages", text: $options.subtitles, prompt: Text("e.g. en, de"))
            Toggle("Include automatic captions", isOn: $options.automaticSubtitles)
            Toggle("Save thumbnail", isOn: $options.thumbnail)
            Toggle("Embed metadata", isOn: $options.embedMetadata)
        }
        Section {
            Toggle("Download only part of each video", isOn: Binding(
                get: { options.segmentStart != nil || options.segmentEnd != nil },
                set: { on in
                    options.segmentStart = on ? 0 : nil
                    options.segmentEnd = on ? 60 : nil
                }))
            if options.segmentStart != nil || options.segmentEnd != nil {
                TextField("Start (seconds)", value: $options.segmentStart, format: .number)
                TextField("End (seconds)", value: $options.segmentEnd, format: .number)
                Toggle("Frame-accurate cut (slower)", isOn: $options.accurateRange)
            }
        } header: {
            Text("Time range")
        }
    }
}

struct LimitsForm: View {
    @Binding var options: OutputOptions

    private var gib: Double { 1024 * 1024 * 1024 }

    var body: some View {
        Section {
            Stepper("Pages to scan per source: \(options.maxPages)", value: $options.maxPages, in: 1...10000, step: 10)
            Stepper("Items per source: \(options.maxItems)", value: $options.maxItems, in: 1...100_000, step: 100)
            LabeledContent("Largest download") {
                TextField("GB", value: Binding(get: { Double(options.maxBytes) / gib }, set: { options.maxBytes = Int64(max(0.1, $0) * gib) }), format: .number.precision(.fractionLength(0...1)))
                    .frame(width: 80)
                    .multilineTextAlignment(.trailing)
                Text("GB").foregroundStyle(.secondary)
            }
            LabeledContent("Keep free on disk") {
                TextField("GB", value: Binding(get: { Double(options.minFreeBytes) / gib }, set: { options.minFreeBytes = Int64(max(0, $0) * gib) }), format: .number.precision(.fractionLength(0...1)))
                    .frame(width: 80)
                    .multilineTextAlignment(.trailing)
                Text("GB").foregroundStyle(.secondary)
            }
            Stepper("Retries: \(options.retries)", value: $options.retries, in: 0...10)
            Stepper("Pause between downloads: \(Int(options.cooldown)) s", value: $options.cooldown, in: 5...600, step: 5)
            LabeledContent("Bandwidth limit") {
                TextField("KB/s", value: Binding(get: { options.rateLimit / 1024 }, set: { options.rateLimit = max(0, $0) * 1024 }), format: .number)
                    .frame(width: 80)
                    .multilineTextAlignment(.trailing)
                Text(options.rateLimit == 0 ? "KB/s (unlimited)" : "KB/s").foregroundStyle(.secondary)
            }
        } header: {
            Text("Limits and safety")
        } footer: {
            Text("Downloads stop before they break these limits, so a large playlist can’t fill your disk.").formFooter()
        }
    }
}

@MainActor
enum Panels {
    static func chooseFolder(prompt: String = "Choose", message: String = "", directory: URL? = nil, completion: @escaping @MainActor (URL) -> Void) {
        let panel = NSOpenPanel()
        if let directory { panel.directoryURL = directory }
        panel.canChooseDirectories = true
        panel.canChooseFiles = false
        panel.canCreateDirectories = true
        panel.prompt = prompt
        panel.message = message
        panel.begin { response in
            if response == .OK, let url = panel.url { MainActor.assumeIsolated { completion(url) } }
        }
    }

    static func chooseFile(types: [UTType], prompt: String = "Open", message: String = "", completion: @escaping @MainActor (URL) -> Void) {
        let panel = NSOpenPanel()
        panel.canChooseFiles = true
        panel.canChooseDirectories = false
        panel.allowedContentTypes = types
        panel.prompt = prompt
        panel.message = message
        panel.begin { response in
            if response == .OK, let url = panel.url { MainActor.assumeIsolated { completion(url) } }
        }
    }

    static func save(name: String, types: [UTType], message: String = "", completion: @escaping @MainActor (URL) -> Void) {
        let panel = NSSavePanel()
        panel.nameFieldStringValue = name
        panel.allowedContentTypes = types
        panel.message = message
        panel.canCreateDirectories = true
        panel.begin { response in
            if response == .OK, let url = panel.url { MainActor.assumeIsolated { completion(url) } }
        }
    }
}


extension View {
    /// Section footers in grouped forms read as leading-aligned notes, like System Settings.
    func formFooter() -> some View {
        font(.footnote).foregroundStyle(.secondary).frame(maxWidth: .infinity, alignment: .leading)
    }
}
