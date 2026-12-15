import AVFoundation
import AVKit
import SwiftUI
import UniformTypeIdentifiers
import VideoShadowsCore

/// State for one player window: AVFoundation playback, In/Out marks, clip export, transcript and excerpts.
@MainActor
@Observable
public final class PlayerModel {
    public let jobID: String
    let app: AppModel
    public private(set) var info: MediaInfo?
    public private(set) var player: AVPlayer?
    public private(set) var currentTime: Double = 0
    public private(set) var duration: Double = 0
    public private(set) var isPlaying = false
    public var markIn: Double = 0
    public var markOut: Double = 0
    public var transcript: Transcript?
    public var transcriptFilter = ""
    public private(set) var excerpts: [Excerpt] = []
    public private(set) var clipTask: String?
    public private(set) var transcribeTask: String?
    public var whisperModel = "base"
    public var allowModelDownload = false
    public var useMetal = false
    public var message = ""
    public var loadError: String?
    public var showTranscript = true
    public var editingTranscript = false
    public var namingExcerpt = false
    private var timeObserver: Any?
    private var rateObservation: NSKeyValueObservation?

    public init(jobID: String, app: AppModel) {
        self.jobID = jobID
        self.app = app
        self.useMetal = !app.metalModel.isEmpty
    }

    var job: Job? { info?.job ?? app.job(jobID) }
    var hasRange: Bool { markOut > markIn }
    var clipFraction: Double? { clipTask.flatMap { app.activities[$0]?.fraction } }
    var transcribeFraction: Double? { transcribeTask.flatMap { app.activities[$0]?.fraction } }
    var isAudio: Bool { job?.options.audioOnly ?? false }

    var filteredSegments: [TranscriptSegment] {
        let segments = transcript?.segments ?? []
        let query = transcriptFilter.trimmingCharacters(in: .whitespaces)
        return query.isEmpty ? segments : segments.filter { $0.text.localizedCaseInsensitiveContains(query) }
    }

    var currentSegment: TranscriptSegment? {
        transcript?.segments.last { $0.start <= currentTime + 0.05 }
    }

    func load(seek: Double?) async {
        guard let engine = app.engine else { return }
        do {
            let info = try await engine.request("media.info", ["id": .string(jobID)], as: MediaInfo.self)
            self.info = info
            excerpts = info.excerpts
            if info.markers.count == 2 { markIn = info.markers[0]; markOut = info.markers[1] }
            guard !info.media.isEmpty, FileManager.default.fileExists(atPath: info.media) else {
                loadError = info.error.isEmpty ? "The media file is missing. Use Library › Relink Moved Items if you moved it." : info.error
                return
            }
            let item = AVPlayerItem(url: URL(fileURLWithPath: info.media))
            let player = AVPlayer(playerItem: item)
            player.actionAtItemEnd = .pause
            self.player = player
            if let seconds = try? await item.asset.load(.duration).seconds, seconds.isFinite { duration = seconds }
            if duration == 0 { duration = info.job.duration ?? 0 }
            timeObserver = player.addPeriodicTimeObserver(forInterval: CMTime(seconds: 0.1, preferredTimescale: 600), queue: .main) { [weak self] time in
                MainActor.assumeIsolated { self?.currentTime = time.seconds.isFinite ? time.seconds : 0 }
            }
            rateObservation = player.observe(\.rate, options: [.new]) { [weak self] player, _ in
                let playing = player.rate != 0
                Task { @MainActor in self?.isPlaying = playing }
            }
            if let seek { self.seek(to: seek) }
            await loadTranscript()
        } catch {
            loadError = error.localizedDescription
        }
    }

    func loadTranscript() async {
        transcript = try? await app.engine?.request("media.transcript", ["id": .string(jobID)])["transcript"]?.decode(Transcript.self)
    }

    func close() {
        player?.pause()
        if let timeObserver { player?.removeTimeObserver(timeObserver) }
        timeObserver = nil
        rateObservation = nil
        player = nil
    }

    // MARK: Transport

    func togglePlay() {
        guard let player else { return }
        if player.rate == 0 { player.play() } else { player.pause() }
    }

    /// J/K/L shuttle: L plays forward (faster on repeat), J plays backward (faster on repeat), K pauses.
    func shuttle(_ key: Character) {
        guard let player else { return }
        switch key {
        case "k": player.pause()
        case "l": player.rate = player.rate <= 0 ? 1 : min(player.rate * 2, 8)
        case "j":
            if player.currentItem?.canPlayReverse == true {
                player.rate = player.rate >= 0 ? -1 : max(player.rate * 2, -8)
            } else {
                seek(by: -5)
            }
        default: break
        }
    }

    func seek(to seconds: Double) {
        let target = max(0, min(duration > 0 ? duration : seconds, seconds))
        player?.seek(to: CMTime(seconds: target, preferredTimescale: 600), toleranceBefore: .zero, toleranceAfter: .zero)
        currentTime = target
    }

    func seek(by delta: Double) { seek(to: currentTime + delta) }

    func setIn() {
        markIn = currentTime
        if markOut <= markIn { markOut = min(duration, markIn + 10) }
        saveMarkers()
    }

    func setOut() {
        markOut = currentTime
        if markIn >= markOut { markIn = max(0, markOut - 10) }
        saveMarkers()
    }

    func saveMarkers() {
        let (a, b) = (markIn, markOut)
        Task { await app.call("media.markers", ["id": .string(jobID), "in": .number(a), "out": .number(b)], quiet: true) }
    }

    // MARK: Clip and excerpts

    func exportClip() {
        guard hasRange, clipTask == nil else {
            message = "Mark In (I) and Mark Out (O) first."
            return
        }
        Panels.chooseFolder(prompt: "Export Clip", message: "Choose where to save the clip. It becomes a new library item with its own checksum.",
                            directory: job.map { URL(fileURLWithPath: $0.options.destination) }) { url in
            Task { await self.runClip(to: url) }
        }
    }

    private func runClip(to folder: URL) async {
        message = ""
        clipTask = await app.startTask("media.clip", ["id": .string(jobID), "start": .number(markIn), "end": .number(markOut), "destination": .string(folder.path)], jobID: jobID)
        guard let clipTask else { return }
        let (status, result) = await app.waitForTask(clipTask)
        self.clipTask = nil
        switch status {
        case "completed":
            message = "Clip saved."
            app.post(.success, "Clip saved to your library.", result?["output"]?.string ?? "")
        case "cancelled": message = "Clip export stopped."
        default: message = result?["message"]?.string ?? "The clip could not be exported."
        }
    }

    func cancelClip() { if let clipTask { Task { await app.cancelTask(clipTask) } } }

    func saveExcerpt(named name: String) async {
        guard hasRange else { message = "Mark In and Out first."; return }
        guard let result = await app.call("media.excerpt_save", ["id": .string(jobID), "name": .string(name), "start": .number(markIn), "end": .number(markOut)]) else { return }
        excerpts = (try? result["excerpts"]?.decode([Excerpt].self)) ?? excerpts
        message = "Saved excerpt “\(name)”."
    }

    func exportExcerpts() {
        Panels.chooseFolder(prompt: "Export", message: "Choose where to save all named excerpts.",
                            directory: job.map { URL(fileURLWithPath: $0.options.destination) }) { url in
            Task {
                if let id = await self.app.startTask("media.excerpts_export", ["id": .string(self.jobID), "destination": .string(url.path)], jobID: self.jobID) {
                    let (status, _) = await self.app.waitForTask(id)
                    self.message = status == "completed" ? "Excerpts exported." : "Excerpt export \(status)."
                }
            }
        }
    }

    func play(_ excerpt: Excerpt) {
        markIn = excerpt.start
        markOut = excerpt.end
        seek(to: excerpt.start)
        player?.play()
    }

    // MARK: Transcription

    func transcribe() {
        guard transcribeTask == nil else { return }
        var params: [String: JSONValue] = ["id": .string(jobID), "model": .string(whisperModel), "allow_download": .bool(allowModelDownload)]
        if useMetal {
            guard !app.metalModel.isEmpty else { message = "Choose a whisper.cpp model file first."; return }
            params["backend"] = "metal"
            params["model_path"] = .string(app.metalModel)
        }
        Task {
            transcribeTask = await app.startTask("media.transcribe", .object(params), jobID: jobID)
            guard let id = transcribeTask else { return }
            let (status, result) = await app.waitForTask(id)
            transcribeTask = nil
            if status == "completed" {
                await loadTranscript()
                message = "Transcript ready. Machine transcripts can contain mistakes — review before you rely on them."
            } else {
                message = result?["message"]?.string ?? "Transcription \(status)."
            }
        }
    }

    func cancelTranscription() { if let transcribeTask { Task { await app.cancelTask(transcribeTask) } } }

    func chooseMetalModel() {
        Panels.chooseFile(types: [UTType(filenameExtension: "bin") ?? .data], message: "Choose a whisper.cpp GGML model (.bin).") { url in
            self.app.metalModel = url.path
            self.useMetal = true
            Task { await self.app.setSetting("metal_model", .string(url.path)) }
        }
    }

    func openTranscriptFolder() {
        if let folder = transcript?.folder { app.revealInFinder(folder) }
    }

    func saveCorrections(_ segments: [TranscriptSegment]) async {
        guard let revision = transcript?.folder else { return }
        let payload = JSONValue.array(segments.map { ["start": .number($0.start), "end": .number($0.end), "text": .string($0.text)] })
        guard let id = await app.startTask("media.correct_transcript", ["id": .string(jobID), "revision": .string(revision), "segments": payload], jobID: jobID) else { return }
        let (status, result) = await app.waitForTask(id)
        if status == "completed" {
            await loadTranscript()
            message = "Corrected transcript saved. The original is kept."
        } else {
            message = result?["message"]?.string ?? "Corrections were not saved."
        }
    }
}

public struct PlayerWindow: View {
    var app: AppModel
    var request: PlayerRequest
    @State private var model: PlayerModel?

    public init(app: AppModel, request: PlayerRequest) {
        self.app = app
        self.request = request
    }

    public var body: some View {
        Group {
            if let model {
                PlayerView(model: model)
            } else {
                ProgressView("Opening…").frame(minWidth: 640, minHeight: 400)
            }
        }
        .task(id: request) {
            let player = PlayerModel(jobID: request.jobID, app: app)
            model = player
            await player.load(seek: request.seek)
        }
        .onDisappear { model?.close() }
    }
}

struct PlayerView: View {
    @Bindable var model: PlayerModel
    @FocusState private var focused: Bool
    @State private var excerptName = ""

    var body: some View {
        HStack(spacing: 0) {
            VStack(spacing: 0) {
                video
                Divider()
                controls
            }
            .frame(minWidth: 480)
            if model.showTranscript {
                Divider()
                TranscriptPanel(model: model)
                    .frame(minWidth: 260, idealWidth: 320, maxWidth: 420)
            }
        }
        .frame(minWidth: 720, minHeight: 460)
        .navigationTitle(model.job?.displayTitle ?? "Player")
        .navigationSubtitle(model.isAudio ? "Audio" : Format.duration(model.duration))
        .toolbar {
            ToolbarItemGroup(placement: .primaryAction) {
                Menu {
                    ForEach(model.excerpts) { excerpt in
                        Button("\(excerpt.name)  \(Format.timecode(excerpt.start))–\(Format.timecode(excerpt.end))") { model.play(excerpt) }
                    }
                    if !model.excerpts.isEmpty { Divider() }
                    Button("Save Marked Range as Excerpt…") { model.namingExcerpt = true }
                        .keyboardShortcut("s", modifiers: .command)
                        .disabled(!model.hasRange)
                    Button("Export All Excerpts…") { model.exportExcerpts() }
                        .disabled(model.excerpts.isEmpty)
                } label: {
                    Label("Excerpts", systemImage: "bookmark")
                }
                .help("Named ranges you can export together")
                Button {
                    model.exportClip()
                } label: {
                    Label("Export Clip", systemImage: "scissors")
                }
                .keyboardShortcut("e", modifiers: .command)
                .disabled(!model.hasRange || model.clipTask != nil)
                .help("Export the marked range as a new clip (⌘E)")
                Toggle(isOn: $model.showTranscript) {
                    Label("Transcript", systemImage: "text.quote")
                }
                .help("Show or hide the transcript")
            }
        }
        .focusable()
        .focused($focused)
        .focusEffectDisabled()
        .defaultFocus($focused, true)
        .onKeyPress(keys: [.space, "i", "o", "j", "k", "l", .leftArrow, .rightArrow]) { press in
            switch press.key {
            case .space: model.togglePlay()
            case "i": model.setIn()
            case "o": model.setOut()
            case "j", "k", "l": model.shuttle(press.key.character)
            case .leftArrow: model.seek(by: press.modifiers.contains(.shift) ? -1 / 30 : -5)
            case .rightArrow: model.seek(by: press.modifiers.contains(.shift) ? 1 / 30 : 5)
            default: return .ignored
            }
            return .handled
        }
        .focusedSceneValue(\.playerModel, model)
        .alert("Name This Excerpt", isPresented: $model.namingExcerpt) {
            TextField("Name", text: $excerptName)
            Button("Save") {
                let name = excerptName.trimmingCharacters(in: .whitespaces)
                excerptName = ""
                if !name.isEmpty { Task { await model.saveExcerpt(named: name) } }
            }
            Button("Cancel", role: .cancel) { excerptName = "" }
        } message: {
            Text("\(Format.timecode(model.markIn)) – \(Format.timecode(model.markOut))")
        }
        .sheet(isPresented: $model.editingTranscript) {
            TranscriptEditor(model: model)
        }
    }

    @ViewBuilder private var video: some View {
        if let error = model.loadError {
            ContentUnavailableView("Can’t Play This Item", systemImage: "exclamationmark.triangle", description: Text(error))
        } else if let player = model.player {
            ZStack {
                PlayerLayerView(player: player)
                if model.isAudio {
                    Image(systemName: "waveform").font(.system(size: 64)).foregroundStyle(.secondary).accessibilityHidden(true)
                }
            }
            .accessibilityElement()
            .accessibilityLabel(model.isAudio ? "Audio player" : "Video player")
            .accessibilityHint("Space plays or pauses. I and O mark the clip range.")
        } else {
            ProgressView().frame(maxWidth: .infinity, maxHeight: .infinity)
        }
    }

    private var controls: some View {
        VStack(spacing: 8) {
            HStack(spacing: 8) {
                Timeline(model: model)
                Text("\(Format.timecode(model.currentTime)) / \(Format.timecode(model.duration))")
                    .font(.callout.monospaced())
                    .lineLimit(1)
                    .fixedSize()
                    .accessibilityLabel("Time \(Format.clock(model.currentTime)) of \(Format.clock(model.duration))")
            }
            HStack(spacing: 8) {
                Button {
                    model.togglePlay()
                } label: {
                    Image(systemName: model.isPlaying ? "pause.fill" : "play.fill").frame(width: 24, height: 24)
                }
                .help("Play or pause (Space)")
                .accessibilityLabel(model.isPlaying ? "Pause" : "Play")
                Spacer()
                Button("Mark In", systemImage: "chevron.left.to.line") { model.setIn() }
                    .fixedSize()
                    .help("Set the clip start to the playhead (I)")
                TextField("In", value: $model.markIn, format: .number.precision(.fractionLength(0...3)))
                    .frame(width: 72).monospacedDigit()
                    .onSubmit { model.saveMarkers() }
                    .accessibilityLabel("In point, seconds")
                TextField("Out", value: $model.markOut, format: .number.precision(.fractionLength(0...3)))
                    .frame(width: 72).monospacedDigit()
                    .onSubmit { model.saveMarkers() }
                    .accessibilityLabel("Out point, seconds")
                Button("Mark Out", systemImage: "chevron.right.to.line") { model.setOut() }
                    .fixedSize()
                    .help("Set the clip end to the playhead (O)")
            }
            .labelStyle(.titleAndIcon)
            if model.clipTask != nil || !model.message.isEmpty {
                HStack(spacing: 8) {
                    if model.clipTask != nil {
                        if let fraction = model.clipFraction {
                            ProgressView(value: fraction) { Text("Exporting clip…") }
                        } else {
                            ProgressView { Text("Preparing clip…") }.progressViewStyle(.linear)
                        }
                        Button("Stop") { model.cancelClip() }
                    } else {
                        Text(model.message).font(.callout).foregroundStyle(.secondary).textSelection(.enabled)
                        Spacer()
                    }
                }
            }
        }
        .padding(16)
    }
}

/// Playback surface without AVKit's own key handling, so Space/J/K/L/I/O stay with the window.
struct PlayerLayerView: NSViewRepresentable {
    var player: AVPlayer

    final class View: AVPlayerView {
        override var acceptsFirstResponder: Bool { false }
    }

    func makeNSView(context: Context) -> AVPlayerView {
        let view = View()
        view.controlsStyle = .none
        view.videoGravity = .resizeAspect
        view.player = player
        return view
    }

    func updateNSView(_ view: AVPlayerView, context: Context) {
        if view.player !== player { view.player = player }
    }
}

/// Scrubber with the marked In/Out range highlighted.
struct Timeline: View {
    @Bindable var model: PlayerModel

    var body: some View {
        let total = max(model.duration, 0.001)
        ZStack(alignment: .leading) {
            GeometryReader { geo in
                if model.hasRange {
                    Rectangle()
                        .fill(Color.accentColor.opacity(0.25))
                        .frame(width: max(2, geo.size.width * (model.markOut - model.markIn) / total))
                        .offset(x: geo.size.width * model.markIn / total)
                        .accessibilityHidden(true)
                }
            }
            .frame(height: 6)
            Slider(value: Binding(get: { model.currentTime }, set: { model.seek(to: $0) }), in: 0...total)
                .accessibilityLabel("Playhead")
                .accessibilityValue(Format.duration(model.currentTime))
        }
    }
}

struct TranscriptPanel: View {
    @Bindable var model: PlayerModel

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            if model.transcript == nil {
                transcribeForm
            } else {
                HStack {
                    TextField("Find in transcript", text: $model.transcriptFilter)
                        .textFieldStyle(.roundedBorder)
                    Menu {
                        Button("Correct Transcript…") { model.editingTranscript = true }
                        Button("Show Transcript Files in Finder") { model.openTranscriptFolder() }
                        Divider()
                        Button("Transcribe Again…") { model.transcript = nil }
                    } label: {
                        Image(systemName: "ellipsis.circle")
                    }
                    .menuIndicator(.hidden)
                    .fixedSize()
                    .accessibilityLabel("Transcript actions")
                }
                .padding(8)
                Divider()
                ScrollViewReader { proxy in
                    List(model.filteredSegments) { segment in
                        Button {
                            model.seek(to: segment.start)
                        } label: {
                            HStack(alignment: .firstTextBaseline, spacing: 8) {
                                Text(Format.clock(segment.start)).font(.caption.monospaced()).foregroundStyle(.secondary)
                                Text(segment.text).frame(maxWidth: .infinity, alignment: .leading)
                            }
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .listRowBackground(segment == model.currentSegment ? Color.accentColor.opacity(0.15) : Color.clear)
                        .id(segment.id)
                        .accessibilityHint("Plays from this line")
                    }
                    .onChange(of: model.currentSegment) { _, segment in
                        if let segment, model.transcriptFilter.isEmpty, model.isPlaying { proxy.scrollTo(segment.id, anchor: .center) }
                    }
                }
                if model.transcript?.machineGenerated != false {
                    Text("Machine transcript — may contain mistakes.")
                        .font(.caption).foregroundStyle(.secondary).padding(8)
                }
            }
        }
    }

    private var transcribeForm: some View {
        Form {
            Section {
                Picker("Model", selection: $model.whisperModel) {
                    Text("Tiny (fastest)").tag("tiny")
                    Text("Base").tag("base")
                    Text("Small (most accurate)").tag("small")
                }
                .disabled(model.useMetal)
                Toggle("Download the model if needed", isOn: $model.allowModelDownload)
                Toggle("Use Apple Metal (whisper.cpp)", isOn: $model.useMetal)
                if model.useMetal {
                    LabeledContent("Model file") {
                        Button(model.app.metalModel.isEmpty ? "Choose…" : URL(fileURLWithPath: model.app.metalModel).lastPathComponent) { model.chooseMetalModel() }
                    }
                }
            } header: {
                Text("Transcribe")
            } footer: {
                Text("Speech is turned into text on this Mac. Nothing is uploaded.").formFooter()
            }
            Section {
                if model.transcribeTask != nil {
                    if let fraction = model.transcribeFraction {
                        ProgressView(value: fraction) { Text("Transcribing…") }
                    } else {
                        ProgressView { Text("Loading speech model…") }.progressViewStyle(.linear)
                    }
                    Button("Stop") { model.cancelTranscription() }
                } else {
                    Button("Transcribe") { model.transcribe() }
                        .buttonStyle(.borderedProminent)
                        .disabled(model.player == nil)
                }
            }
        }
        .formStyle(.grouped)
    }
}

struct TranscriptEditor: View {
    var model: PlayerModel
    @Environment(\.dismiss) private var dismiss
    @State private var segments: [TranscriptSegment] = []

    var body: some View {
        VStack(spacing: 0) {
            List($segments) { $segment in
                HStack(alignment: .firstTextBaseline) {
                    Text(Format.timecode(segment.start)).font(.caption.monospaced()).foregroundStyle(.secondary)
                    TextField("Text", text: $segment.text, axis: .vertical)
                        .accessibilityLabel("Line at \(Format.duration(segment.start))")
                }
            }
            Divider()
            Text("Saving keeps the original transcript and adds your corrected version.")
                .font(.callout).foregroundStyle(.secondary).padding(8)
        }
        .navigationTitle("Correct Transcript")
        .toolbar {
            ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
            ToolbarItem(placement: .confirmationAction) {
                Button("Save") {
                    let edited = segments
                    Task { await model.saveCorrections(edited) }
                    dismiss()
                }
            }
        }
        .frame(minWidth: 560, minHeight: 480)
        .onAppear { segments = model.transcript?.segments ?? [] }
    }
}

public struct PlayerModelKey: FocusedValueKey {
    public typealias Value = PlayerModel
}

extension FocusedValues {
    public var playerModel: PlayerModel? {
        get { self[PlayerModelKey.self] }
        set { self[PlayerModelKey.self] = newValue }
    }
}
