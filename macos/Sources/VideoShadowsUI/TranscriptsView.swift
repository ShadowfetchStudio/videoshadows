import SwiftUI
import VideoShadowsCore

/// Search every transcript in the library; choosing a line opens the player at that moment.
struct TranscriptsView: View {
    @Bindable var model: AppModel

    var body: some View {
        VStack(spacing: 0) {
            HStack(spacing: 8) {
                Picker("Match", selection: $model.transcriptWords) {
                    Text("Any text").tag(false)
                    Text("Whole words").tag(true)
                }
                .pickerStyle(.segmented)
                .fixedSize()
                .help("Whole words uses the word index and is faster on large libraries")
                Spacer()
                Text(model.transcriptHits.isEmpty ? "" : "\(model.transcriptHits.count) matches")
                    .foregroundStyle(.secondary).monospacedDigit()
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 8)
            Divider()
            List(model.transcriptHits) { hit in
                Button {
                    model.playerRequest = PlayerRequest(jobID: hit.jobId, seek: hit.start)
                } label: {
                    VStack(alignment: .leading, spacing: 4) {
                        HStack {
                            Text(hit.title).font(.headline).lineLimit(1)
                            Spacer()
                            Text(Format.clock(hit.start)).monospacedDigit().foregroundStyle(.secondary)
                        }
                        Text(hit.text).lineLimit(3)
                    }
                    .contentShape(Rectangle())
                    .padding(.vertical, 4)
                }
                .buttonStyle(.plain)
                .accessibilityLabel("\(hit.title), at \(Format.clock(hit.start)): \(hit.text)")
                .accessibilityHint("Opens the video at this line")
            }
            .overlay {
                if model.transcriptHits.isEmpty {
                    if model.searchText.isEmpty {
                        ContentUnavailableView("Search Your Transcripts", systemImage: "text.quote",
                                               description: Text("Type in the search field to find words spoken in any transcribed video. Transcribe a video from its player window."))
                    } else {
                        ContentUnavailableView.search(text: model.searchText)
                    }
                }
            }
        }
        .task(id: "\(model.searchText)|\(model.transcriptWords)") {
            try? await Task.sleep(for: .milliseconds(250))
            guard !Task.isCancelled else { return }
            model.transcriptQuery = model.searchText
            await model.searchTranscripts()
        }
    }
}
