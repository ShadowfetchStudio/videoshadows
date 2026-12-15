import SwiftUI
import UniformTypeIdentifiers
import VideoShadowsCore

struct DiscoverView: View {
    @Bindable var model: AppModel
    var urlFieldFocused: FocusState<Bool>.Binding
    @State private var sortOrder = [KeyPathComparator(\Candidate.title)]
    @State private var focused: Candidate.ID?

    var body: some View {
        VStack(spacing: 0) {
            entry
            Divider()
            results
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
        .onChange(of: focused) { _, ref in model.focusedCandidate = ref }
    }

    private var entry: some View {
        VStack(alignment: .leading, spacing: 8) {
            ZStack(alignment: .topLeading) {
                TextEditor(text: $model.urlText)
                    .font(.body.monospaced())
                    .scrollContentBackground(.hidden)
                    .padding(4)
                    .frame(minHeight: 56, maxHeight: 120)
                    .background(.background, in: .rect(cornerRadius: 6))
                    .overlay(RoundedRectangle(cornerRadius: 6).strokeBorder(.separator))
                    .accessibilityLabel("Web addresses, one per line")
                if model.urlText.isEmpty {
                    Text("Paste video, playlist or channel addresses — one per line — or drop links here.")
                        .foregroundStyle(.tertiary)
                        .padding(.horizontal, 9)
                        .padding(.vertical, 4)
                        .allowsHitTesting(false)
                        .accessibilityHidden(true)
                }
            }
            HStack(spacing: 8) {
                Button("Inspect", systemImage: "magnifyingglass") { Task { await model.inspect() } }
                    .keyboardShortcut(.return, modifiers: .command)
                    .disabled(model.urlsInField.isEmpty || model.isInspecting)
                    .help("Find downloadable media at these addresses (⌘↩)")
                Button("Quick Download", systemImage: "bolt") { Task { await model.quickDownload() } }
                    .disabled(model.urlsInField.isEmpty || model.isQueueRunning)
                    .help("Inspect, queue and download everything with the current settings")
                Menu {
                    Button("Paste Addresses", systemImage: "doc.on.clipboard") { model.pasteURLs() }
                    Button("Import from Text File…", systemImage: "doc.text") {
                        Panels.chooseFile(types: [.plainText, .text], message: "Choose a text file with one address per line.") { model.importURLs(from: $0) }
                    }
                    if !model.discoveryErrors.isEmpty {
                        Button("Try Failed Addresses Again", systemImage: "arrow.clockwise") { Task { await model.reviewFailed() } }
                    }
                    Divider()
                    Button("Clear", systemImage: "xmark.circle", role: .destructive) { model.urlText = "" }
                } label: {
                    Label("More", systemImage: "ellipsis.circle")
                }
                .menuIndicator(.hidden)
                .fixedSize()
                .help("Paste, import or clear addresses")
                if model.isInspecting {
                    ProgressView().controlSize(.small)
                    Text("Inspecting…").foregroundStyle(.secondary)
                    Button("Stop") { if let id = model.inspectTask { Task { await model.cancelTask(id) } } }
                }
                Spacer()
                presetMenu
            }
            .labelStyle(.titleAndIcon)
            Text("Saving to \(model.options.destination) · \(model.options.summary)")
                .font(.caption)
                .foregroundStyle(.secondary)
                .lineLimit(1)
                .truncationMode(.middle)
        }
        .padding(16)
    }

    private var presetMenu: some View {
        Menu {
            ForEach(model.profiles.keys.sorted(), id: \.self) { name in
                Button(name) { model.applyProfile(name) }
            }
            Divider()
            Button("Change Save Folder…") {
                Panels.chooseFolder(message: "Choose where downloads are saved.") { url in
                    model.options.destination = url.path
                    Task { await model.saveOptions() }
                }
            }
            SettingsLink { Text("Download Settings…") }
        } label: {
            Label(model.options.audioOnly ? "Audio" : "Video", systemImage: "slider.horizontal.3")
        }
        .fixedSize()
        .help("Choose a download preset")
    }

    @ViewBuilder private var results: some View {
        let shown = filtered
        if model.candidates.isEmpty && model.discoveryErrors.isEmpty {
            ContentUnavailableView {
                Label(model.isInspecting ? "Inspecting…" : "Find Something to Download", systemImage: "magnifyingglass")
            } description: {
                Text(model.isInspecting ? "Reading the pages you pasted." : "Paste a link above and choose Inspect. VideoShadows lists what it finds so you can pick what to keep.")
            } actions: {
                if !model.isInspecting {
                    Button("Paste from Clipboard") { model.pasteURLs() }
                }
            }
        } else {
            VStack(spacing: 0) {
                if !model.discoveryErrors.isEmpty {
                    DisclosureGroup {
                        ForEach(model.discoveryErrors) { error in
                            LabeledContent(error.url, value: error.message).font(.callout)
                        }
                    } label: {
                        Label("\(model.discoveryErrors.count) address\(model.discoveryErrors.count == 1 ? "" : "es") couldn’t be read", systemImage: "exclamationmark.triangle")
                            .foregroundStyle(.orange)
                    }
                    .padding(.horizontal, 16)
                    .padding(.vertical, 8)
                }
                Table(shown, selection: $focused, sortOrder: $sortOrder) {
                    TableColumn("Save") { (candidate: Candidate) in
                        Toggle("Save", isOn: Binding(
                            get: { model.checkedCandidates.contains(candidate.ref) },
                            set: { if $0 { model.checkedCandidates.insert(candidate.ref) } else { model.checkedCandidates.remove(candidate.ref) } }))
                            .labelsHidden()
                            .accessibilityLabel("Save \(candidate.displayTitle)")
                    }
                    .width(40)
                    TableColumn("Title", value: \.title) { (candidate: Candidate) in
                        VStack(alignment: .leading) {
                            Text(candidate.displayTitle).lineLimit(1)
                            Text(candidate.url).font(.caption).foregroundStyle(.secondary).lineLimit(1).truncationMode(.middle)
                        }
                    }
                    .width(min: 180, ideal: 300)
                    TableColumn("Duration", value: \.durationSort) { Text(Format.duration($0.duration)).monospacedDigit() }
                        .width(min: 56, ideal: 64, max: 90)
                    TableColumn("Formats") { Text($0.formatSummary).lineLimit(1) }
                        .width(min: 90, ideal: 130)
                    TableColumn("Creator", value: \.creator) { Text($0.creator.isEmpty ? "—" : $0.creator).lineLimit(1) }
                        .width(min: 70, ideal: 100)
                }
                .contextMenu(forSelectionType: Candidate.ID.self) { refs in
                    Button("Select for Download") { model.checkedCandidates.formUnion(refs) }
                    Button("Deselect") { model.checkedCandidates.subtract(refs) }
                    Divider()
                    Button("Copy Address") { model.copyToPasteboard(model.candidates.filter { refs.contains($0.ref) }.map(\.url).joined(separator: "\n")) }
                }
                Divider()
                HStack(spacing: 8) {
                    Text("\(model.checkedCandidates.count) of \(model.candidates.count) selected").foregroundStyle(.secondary).monospacedDigit()
                    Button("Select All") { model.checkedCandidates = Set(model.candidates.map(\.ref)) }
                    Button("Select None") { model.checkedCandidates = [] }
                    Spacer()
                    Button("Queue for Later") { Task { await model.addChecked(start: false) } }
                        .disabled(model.checkedCandidates.isEmpty)
                    Button("Download Selected") { Task { await model.addChecked(start: true) } }
                        .buttonStyle(.borderedProminent)
                        .keyboardShortcut("d", modifiers: [.command, .shift])
                        .disabled(model.checkedCandidates.isEmpty)
                }
                .padding(.horizontal, 16)
                .padding(.vertical, 8)
            }
        }
    }

    private var filtered: [Candidate] {
        let query = model.searchText.trimmingCharacters(in: .whitespaces)
        let list = query.isEmpty ? model.candidates : model.candidates.filter {
            $0.title.localizedCaseInsensitiveContains(query) || $0.url.localizedCaseInsensitiveContains(query) || $0.creator.localizedCaseInsensitiveContains(query)
        }
        return list.sorted(using: sortOrder)
    }
}

extension Candidate {
    var durationSort: Double { duration ?? 0 }
}
