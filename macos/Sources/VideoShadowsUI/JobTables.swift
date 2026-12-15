import SwiftUI
import UniformTypeIdentifiers
import VideoShadowsCore

extension Job {
    var statusSort: Int { status.sortOrder }
    var durationSort: Double { duration ?? 0 }
    var folderName: String { output.isEmpty ? "" : URL(fileURLWithPath: output).lastPathComponent }
}

struct QueueView: View {
    @Bindable var model: AppModel
    @Environment(\.undoManager) private var undoManager
    @State private var sortOrder: [KeyPathComparator<Job>] = [KeyPathComparator(\Job.statusSort), KeyPathComparator(\Job.priority, order: .reverse)]

    var body: some View {
        let jobs = model.queueJobs.sorted(using: sortOrder)
        Table(jobs, selection: $model.selectedJobs, sortOrder: $sortOrder) {
            TableColumn("Title", value: \.title) { job in
                VStack(alignment: .leading, spacing: 2) {
                    Text(job.displayTitle).lineLimit(1)
                    if job.status == .failed, !job.error.isEmpty {
                        Text(job.error).font(.caption).foregroundStyle(.secondary).lineLimit(1)
                    } else if !job.project.isEmpty {
                        Text(job.project).font(.caption).foregroundStyle(.secondary).lineLimit(1)
                    }
                }
            }
            .width(min: 180, ideal: 260)
            TableColumn("Status", value: \.statusSort) { job in
                StatusLabel(job: job, progress: model.progress[job.id])
            }
            .width(min: 100, ideal: 120)
            TableColumn("Progress") { job in
                if job.status == .running, let progress = model.progress[job.id] {
                    JobProgressView(progress: progress)
                } else if job.isScheduled {
                    Text(Date(timeIntervalSince1970: job.notBefore), format: .dateTime.month().day().hour().minute())
                        .monospacedDigit().foregroundStyle(.secondary)
                } else {
                    Text(job.options.summary).foregroundStyle(.secondary).lineLimit(1)
                }
            }
            .width(min: 120, ideal: 170)
            TableColumn("Tries", value: \.attempts) { Text("\($0.attempts)").monospacedDigit() }
                .width(min: 36, ideal: 44, max: 60)
            TableColumn("Priority", value: \.priority) { Text("\($0.priority)").monospacedDigit() }
                .width(min: 44, ideal: 56, max: 70)
            TableColumn("Added", value: \.created) { Text($0.createdDate, format: .dateTime.month(.abbreviated).day()).monospacedDigit() }
                .width(min: 60, ideal: 70)
        }
        .contextMenu(forSelectionType: Job.ID.self) { ids in
            JobActions(model: model, ids: ids, context: .queue)
        } primaryAction: { ids in
            if let id = ids.first, model.job(id)?.status == .completed { model.playerRequest = PlayerRequest(jobID: id) }
        }
        .onDeleteCommand { requestRemove() }
        .overlay {
            if jobs.isEmpty { emptyState }
        }
        .safeAreaInset(edge: .top, spacing: 0) {
            HStack(spacing: 8) {
                Picker("Show", selection: $model.queueFilter) {
                    ForEach(QueueFilter.allCases) { Text($0.rawValue).tag($0) }
                }
                .pickerStyle(.menu)
                .fixedSize()
                Spacer()
                Toggle("Start due items automatically", isOn: Binding(get: { model.autoRun }, set: { value in
                    model.autoRun = value
                    Task { await model.setSetting("auto_run", .bool(value)) }
                }))
                .toggleStyle(.checkbox)
                .help("While VideoShadows is open, start queued items as soon as they are due")
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 8)
            .background(.bar)
        }
    }

    private func requestRemove() {
        let jobs = model.selectedJobList.filter { $0.status != .running && !$0.removed }
        if !jobs.isEmpty { model.confirmRemove = jobs }
    }

    @ViewBuilder private var emptyState: some View {
        if !model.searchText.isEmpty {
            ContentUnavailableView.search(text: model.searchText)
        } else if model.queueFilter == .removed {
            ContentUnavailableView("Nothing Removed", systemImage: "trash", description: Text("Items you remove from the queue or library appear here so you can restore them."))
        } else {
            ContentUnavailableView {
                Label("The Queue Is Empty", systemImage: "arrow.down.circle")
            } description: {
                Text("Inspect a link in Discover and choose Download or Queue for Later.")
            } actions: {
                Button("Go to Discover") { model.selection = .discover }
            }
        }
    }
}

struct LibraryView: View {
    @Bindable var model: AppModel
    var item: SidebarItem
    @State private var sortOrder: [KeyPathComparator<Job>] = [KeyPathComparator(\Job.updated, order: .reverse)]

    var body: some View {
        let jobs = model.jobs(for: item).sorted(using: sortOrder)
        Table(jobs, selection: $model.selectedJobs, sortOrder: $sortOrder) {
            TableColumn("Title", value: \.title) { job in
                HStack(spacing: 8) {
                    Image(systemName: job.options.audioOnly ? "waveform" : job.isClip ? "scissors" : "film")
                        .foregroundStyle(.secondary)
                        .accessibilityHidden(true)
                    Text(job.displayTitle).lineLimit(1)
                    if let ok = model.verification[job.id] {
                        Image(systemName: ok ? "checkmark.seal.fill" : "xmark.seal.fill")
                            .foregroundStyle(ok ? .green : .red)
                            .help(ok ? "Checksums match" : "Verification failed")
                            .accessibilityLabel(ok ? "Verified" : "Verification failed")
                    }
                }
            }
            .width(min: 180, ideal: 260)
            TableColumn("Duration", value: \.durationSort) { Text(Format.duration($0.duration)).monospacedDigit() }
                .width(min: 60, ideal: 70, max: 90)
            TableColumn("Project", value: \.project) { Text($0.project.isEmpty ? "—" : $0.project).lineLimit(1) }
                .width(min: 70, ideal: 100)
            TableColumn("Tags", value: \.tags) { Text($0.tags.isEmpty ? "—" : $0.tags).lineLimit(1) }
                .width(min: 70, ideal: 100)
            TableColumn("Creator", value: \.creator) { Text($0.creator.isEmpty ? "—" : $0.creator).lineLimit(1) }
                .width(min: 70, ideal: 100)
            TableColumn("Saved", value: \.updated) { Text($0.updatedDate, format: .dateTime.month(.abbreviated).day()).monospacedDigit() }
                .width(min: 56, ideal: 64)
        }
        .contextMenu(forSelectionType: Job.ID.self) { ids in
            JobActions(model: model, ids: ids, context: .library)
        } primaryAction: { ids in
            if let id = ids.first { model.playerRequest = PlayerRequest(jobID: id) }
        }
        .onDeleteCommand {
            let jobs = model.selectedJobList
            if !jobs.isEmpty { model.confirmRemove = jobs }
        }
        .overlay {
            if jobs.isEmpty {
                if !model.searchText.isEmpty {
                    ContentUnavailableView.search(text: model.searchText)
                } else if item == .clips {
                    ContentUnavailableView("No Clips Yet", systemImage: "scissors", description: Text("Open a video, mark In (I) and Out (O), then choose Export Clip (⌘E)."))
                } else {
                    ContentUnavailableView("Your Library Is Empty", systemImage: "film.stack", description: Text("Finished downloads appear here with their checksums and source details."))
                }
            }
        }
    }
}

/// Context-menu and menu-bar actions for selected jobs. Context menus mirror the menu bar.
struct JobActions: View {
    enum Context { case queue, library }
    var model: AppModel
    var ids: Set<String>
    var context: Context
    @Environment(\.undoManager) private var undoManager

    var body: some View {
        let jobs = ids.compactMap(model.job)
        let completed = jobs.filter { $0.status == .completed }
        if let first = completed.first {
            Button("Open", systemImage: "play.rectangle") { model.playerRequest = PlayerRequest(jobID: first.id) }
            Button("Show in Finder", systemImage: "folder") { model.revealInFinder(first.output) }
            Divider()
        }
        if context == .queue {
            Button("Download Now", systemImage: "arrow.down.circle") { Task { await model.runQueue(ids: Array(ids)) } }
                .disabled(model.isQueueRunning || jobs.allSatisfy { $0.status == .completed })
            Button("Retry", systemImage: "arrow.clockwise") { Task { await model.retry(jobs.filter { $0.status == .failed || $0.status == .cancelled }.map(\.id)) } }
                .disabled(!jobs.contains { $0.status == .failed || $0.status == .cancelled })
            Button("Move Up", systemImage: "arrow.up") { Task { await model.reprioritize(Array(ids), by: 10) } }
            Button("Move Down", systemImage: "arrow.down") { Task { await model.reprioritize(Array(ids), by: -10) } }
            Button("Schedule…", systemImage: "calendar.badge.clock") { model.schedulingJobs = jobs }
            Button("Edit Download Settings…", systemImage: "slider.horizontal.3") { model.editingJob = jobs.first }
                .disabled(jobs.count != 1 || jobs.first?.status == .running || jobs.first?.status == .completed)
            Button("Clean Up Partial Downloads…", systemImage: "trash.slash") { Task { await model.findPartials(Array(ids)) } }
        } else {
            Button("Verify Checksums", systemImage: "checkmark.seal") { Task { await model.verify(Array(ids)) } }
            Button("Copy Path", systemImage: "doc.on.doc") { model.copyToPasteboard(completed.map(\.output).joined(separator: "\n")) }
            Button("Copy Details as JSON", systemImage: "curlybraces") { model.copyToPasteboard(jobs.map(model.jobJSON).joined(separator: "\n")) }
            Button("Export Collection…", systemImage: "square.and.arrow.up.on.square") {
                Panels.chooseFolder(prompt: "Export", message: "Choose a folder for a portable copy of the selected items.") { url in
                    Task { await model.exportCollection(Array(ids), to: url) }
                }
            }
            Button("Relink Moved Items…", systemImage: "link") {
                Panels.chooseFolder(prompt: "Relink", message: "Choose the folder that now contains the moved items.") { url in
                    Task { await model.relink(Array(ids), root: url) }
                }
            }
        }
        Divider()
        if jobs.contains(where: \.removed) {
            Button("Restore", systemImage: "arrow.uturn.backward") { Task { await model.restore(jobs.filter(\.removed).map(\.id), undoManager: undoManager) } }
        } else {
            Button("Remove…", systemImage: "trash", role: .destructive) { model.confirmRemove = jobs.filter { $0.status != .running } }
                .disabled(jobs.allSatisfy { $0.status == .running })
        }
    }
}

struct ScheduleSheet: View {
    var model: AppModel
    var jobs: [Job]
    @Environment(\.dismiss) private var dismiss
    @State private var priority = 0
    @State private var later = false
    @State private var start = Date().addingTimeInterval(3600)

    var body: some View {
        Form {
            Section {
                Stepper("Priority: \(priority)", value: $priority, in: -100...100)
                    .monospacedDigit()
            } footer: {
                Text("Higher numbers download first.").formFooter()
            }
            Section {
                Toggle("Start later", isOn: $later)
                if later {
                    DatePicker("Earliest start", selection: $start, in: Date()..., displayedComponents: [.date, .hourAndMinute])
                }
            } footer: {
                Text(later ? "VideoShadows starts these items at this time if it is open, or if the background queue is on." : "Items start as soon as the queue runs.").formFooter()
            }
        }
        .formStyle(.grouped)
        .navigationTitle(jobs.count == 1 ? "Schedule “\(jobs[0].displayTitle)”" : "Schedule \(jobs.count) Items")
        .toolbar {
            ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
            ToolbarItem(placement: .confirmationAction) {
                Button("Schedule") {
                    let ids = jobs.map(\.id)
                    Task { await model.organize(ids, priority: priority, notBefore: later ? start : nil) }
                    dismiss()
                }
            }
        }
        .frame(minWidth: 380, minHeight: 260)
        .onAppear {
            priority = jobs.first?.priority ?? 0
            if let first = jobs.first, first.isScheduled {
                later = true
                start = Date(timeIntervalSince1970: first.notBefore)
            }
        }
    }
}

struct EditJobSheet: View {
    var model: AppModel
    var job: Job
    @Environment(\.dismiss) private var dismiss
    @State private var options = OutputOptions()

    var body: some View {
        Form {
            Section {
                Text(job.displayTitle).font(.headline)
                Text("Changes that affect the file (quality, format, range) download a new version next to the old one.")
                    .font(.callout).foregroundStyle(.secondary)
            }
            OutputOptionsForm(options: $options) {
                Panels.chooseFolder { options.destination = $0.path }
            }
            LimitsForm(options: $options)
        }
        .formStyle(.grouped)
        .navigationTitle("Edit Download Settings")
        .toolbar {
            ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
            ToolbarItem(placement: .confirmationAction) {
                Button("Apply") {
                    Task {
                        if await model.edit(job.id, options: options) { dismiss() }
                    }
                }
            }
        }
        .frame(minWidth: 480, minHeight: 520)
        .onAppear { options = job.options }
    }
}
