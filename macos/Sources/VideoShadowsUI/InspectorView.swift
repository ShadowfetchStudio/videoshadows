import SwiftUI
import VideoShadowsCore

/// Details for the current selection: source, formats, provenance, checksums, rights notes and output path.
struct InspectorView: View {
    @Bindable var model: AppModel

    var body: some View {
        Group {
            if model.selection == .discover {
                if let ref = model.focusedCandidate, let candidate = model.candidates.first(where: { $0.ref == ref }) {
                    CandidateInspector(model: model, candidate: candidate)
                } else {
                    ContentUnavailableView("No Selection", systemImage: "sidebar.trailing", description: Text("Select a result to see its details."))
                }
            } else if model.selectedJobs.count == 1, let id = model.selectedJobs.first, let job = model.job(id) {
                JobInspector(model: model, job: job).id(job.id)
            } else if model.selectedJobs.count > 1 {
                ContentUnavailableView("\(model.selectedJobs.count) Items Selected", systemImage: "square.stack", description: Text("Use the context menu or the menu bar to act on all of them."))
            } else {
                ContentUnavailableView("No Selection", systemImage: "sidebar.trailing", description: Text("Select an item to see its source, files and checksums."))
            }
        }
        .frame(maxHeight: .infinity)
        .toolbar {
            ToolbarItem(placement: .primaryAction) {
                Button {
                    model.showInspector.toggle()
                } label: {
                    Label("Inspector", systemImage: "sidebar.trailing")
                }
                .help("Hide details (⌥⌘I)")
            }
        }
    }
}

struct CandidateInspector: View {
    var model: AppModel
    var candidate: Candidate
    @State private var image: NSImage?

    var body: some View {
        Form {
            Section {
                ZStack {
                    Rectangle().fill(.quaternary)
                    if let image {
                        Image(nsImage: image).resizable().scaledToFit()
                    } else {
                        Image(systemName: "photo").font(.largeTitle).foregroundStyle(.tertiary)
                    }
                }
                .aspectRatio(16 / 9, contentMode: .fit)
                .clipShape(.rect(cornerRadius: 8))
                .accessibilityLabel(image == nil ? "No thumbnail" : "Thumbnail")
                Text(candidate.displayTitle).font(.headline).textSelection(.enabled)
            }
            Section("Source") {
                LabeledContent("Address") { Text(candidate.url).textSelection(.enabled).lineLimit(3) }
                LabeledContent("Site", value: candidate.extractor.isEmpty ? "Direct file" : candidate.extractor)
                LabeledContent("Creator", value: candidate.creator.isEmpty ? "Unknown" : candidate.creator)
                LabeledContent("Duration", value: Format.duration(candidate.duration))
            }
            Section("Formats") {
                if candidate.formats.isEmpty {
                    Text("Chosen when the download starts.").foregroundStyle(.secondary)
                } else {
                    ForEach(candidate.formats, id: \.self) { Text($0).monospacedDigit() }
                }
            }
        }
        .formStyle(.grouped)
        .task(id: candidate.ref) {
            image = nil
            if candidate.hasThumbnail { image = await model.thumbnail(for: candidate.ref) }
        }
    }
}

struct JobInspector: View {
    static func parseDate(_ text: String) -> Date? {
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        if let date = formatter.date(from: text) { return date }
        formatter.formatOptions = [.withInternetDateTime]
        if let date = formatter.date(from: text) { return date }
        // Python's isoformat() uses microseconds, which ISO8601DateFormatter rejects; trim to milliseconds.
        let trimmed = text.replacingOccurrences(of: #"(\.\d{3})\d+"#, with: "$1", options: .regularExpression)
        formatter.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        return formatter.date(from: trimmed)
    }

    var model: AppModel
    var job: Job
    @State private var info: MediaInfo?

    var body: some View {
        Form {
            Section {
                Text(job.displayTitle).font(.headline).textSelection(.enabled)
                StatusLabel(job: job, progress: model.progress[job.id])
                if job.status == .running, let progress = model.progress[job.id] {
                    JobProgressView(progress: progress)
                }
                if !job.error.isEmpty {
                    Text(job.error).foregroundStyle(.secondary).textSelection(.enabled)
                }
                if job.status == .completed {
                    HStack {
                        Button("Open", systemImage: "play.rectangle") { model.playerRequest = PlayerRequest(jobID: job.id) }
                        Button("Show in Finder", systemImage: "folder") { model.revealInFinder(job.output) }
                    }
                }
            }
            Section("Source") {
                LabeledContent("Address") { Text(job.url.isEmpty ? "—" : job.url).textSelection(.enabled).lineLimit(3) }
                LabeledContent("Site", value: job.extractor.isEmpty ? "—" : job.extractor)
                LabeledContent("Creator", value: job.creator.isEmpty ? "Unknown" : job.creator)
                LabeledContent("Duration", value: Format.duration(job.duration))
                LabeledContent("Settings", value: job.options.summary)
                LabeledContent("Added") { Text(job.createdDate, format: .dateTime) }
            }
            if let manifest = info?.manifest {
                Section("Provenance") {
                    if let retrieved = manifest["retrieved_at"]?.string {
                        LabeledContent("Retrieved") {
                            if let date = Self.parseDate(retrieved) { Text(date, format: .dateTime) } else { Text(retrieved) }
                        }
                    }
                    if let media = manifest["media_id"]?.string, !media.isEmpty { LabeledContent("Media ID", value: media) }
                    if let derived = manifest["derived_from"], let parent = derived["job_id"]?.string {
                        LabeledContent("Clipped from") {
                            Text("\(model.job(parent)?.displayTitle ?? parent) · \(Format.timecode(derived["start"]?.double ?? 0))–\(Format.timecode(derived["end"]?.double ?? 0))")
                                .monospacedDigit()
                        }
                    }
                }
            }
            Section("Rights notes") {
                Text((info?.manifest?["rights_notes"]?.string) ?? job.options.rightsNotes).textSelection(.enabled)
            }
            if let files = info?.files, !files.isEmpty {
                Section("Files and checksums") {
                    ForEach(files) { file in
                        VStack(alignment: .leading, spacing: 2) {
                            HStack {
                                Text(file.name).lineLimit(1).truncationMode(.middle)
                                Spacer()
                                Text(Format.bytes(file.bytes)).monospacedDigit().foregroundStyle(.secondary)
                            }
                            if let sha = file.sha256 {
                                Text("SHA-256 \(sha)").font(.caption.monospaced()).foregroundStyle(.secondary).textSelection(.enabled).lineLimit(2)
                            }
                        }
                        .accessibilityElement(children: .combine)
                    }
                    if let ok = model.verification[job.id] {
                        Label(ok ? "Checksums match" : "Checksums don’t match", systemImage: ok ? "checkmark.seal.fill" : "xmark.seal.fill")
                            .foregroundStyle(ok ? .green : .red)
                    }
                    Button("Verify Checksums") { Task { await model.verify([job.id]) } }
                }
            }
            if !job.output.isEmpty {
                Section("Saved to") {
                    Text(job.output).textSelection(.enabled).lineLimit(4).truncationMode(.middle)
                    HStack {
                        Button("Show in Finder") { model.revealInFinder(job.output) }
                        Button("Copy Path") { model.copyToPasteboard(job.output) }
                    }
                }
            }
            if let error = info?.error, !error.isEmpty {
                Section { Label(error, systemImage: "exclamationmark.triangle").foregroundStyle(.orange) }
            }
        }
        .formStyle(.grouped)
        .task(id: "\(job.id)-\(job.status)-\(job.updated)") {
            guard job.status == .completed, model.engine != nil else { return }
            info = try? await model.engine?.request("media.info", ["id": .string(job.id)], as: MediaInfo.self)
        }
    }
}
