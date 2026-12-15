import SwiftUI
import UniformTypeIdentifiers
import VideoShadowsCore

/// Menu bar. Every command is also reachable from the toolbar or a context menu.
public struct VideoShadowsCommands: Commands {
    var model: AppModel
    @FocusedValue(\.playerModel) private var player
    @Environment(\.openWindow) private var openWindow

    public init(model: AppModel) { self.model = model }

    public var body: some Commands {
        CommandGroup(replacing: .newItem) {
            Button("New Download") {
                model.selection = .discover
                model.focusURLField = true
            }
            .keyboardShortcut("n")
            Button("Open Address…") {
                model.selection = .discover
                model.focusURLField = true
            }
            .keyboardShortcut("l")
            Button("Import Addresses from File…") {
                Panels.chooseFile(types: [.plainText, .text], message: "Choose a text file with one address per line.") { model.importURLs(from: $0) }
            }
            .keyboardShortcut("o")
            Divider()
            Button("Inspect Addresses") { Task { await model.inspect() } }
                .keyboardShortcut(.return, modifiers: .command)
                .disabled(model.urlsInField.isEmpty)
            Button("Quick Download") { Task { await model.quickDownload() } }
                .keyboardShortcut(.return, modifiers: [.command, .shift])
                .disabled(model.urlsInField.isEmpty)
        }
        CommandGroup(replacing: .saveItem) {
            Button("Save Marked Range as Excerpt…") { player?.namingExcerpt = true }
                .keyboardShortcut("s")
                .disabled(player?.hasRange != true)
            Button("Export Clip…") { player?.exportClip() }
                .keyboardShortcut("e")
                .disabled(player?.hasRange != true)
            Divider()
            Button("Export Library List…") {
                Panels.save(name: "VideoShadows Library.csv", types: [.commaSeparatedText, .json]) { url in Task { await model.exportLibrary(to: url) } }
            }
            .keyboardShortcut("e", modifiers: [.command, .shift])
            Button("Back Up Library…") {
                Panels.save(name: "VideoShadows Backup.sqlite3", types: [.data]) { url in Task { await model.backup(to: url) } }
            }
        }
        CommandGroup(after: .pasteboard) {
            Button("Paste Addresses") { model.pasteURLs() }
                .keyboardShortcut("v", modifiers: [.command, .shift])
            Divider()
            Button("Remove…") {
                let jobs = model.selectedJobList.filter { $0.status != .running && !$0.removed }
                if !jobs.isEmpty { model.confirmRemove = jobs }
            }
            .keyboardShortcut(.delete, modifiers: .command)
            .disabled(model.selectedJobs.isEmpty)
            Button("Find") { model.focusSearch = true }
                .keyboardShortcut("f")
        }
        CommandGroup(before: .sidebar) {
            ForEach(Array(SidebarItem.fixed.enumerated()), id: \.offset) { index, item in
                Button(item.title) { model.selection = item }
                    .keyboardShortcut(KeyEquivalent(Character("\(index + 1)")))
            }
            Divider()
            Button(model.showInspector ? "Hide Inspector" : "Show Inspector") { model.showInspector.toggle() }
                .keyboardShortcut("i", modifiers: [.command, .option])
            Button(model.showLog ? "Hide Activity" : "Show Activity") { model.showLog.toggle() }
                .keyboardShortcut("y", modifiers: [.command, .shift])
            Divider()
        }
        CommandMenu("Queue") {
            Button(model.isQueueRunning ? "Pause Queue" : "Start Queue") { Task { await model.toggleQueue() } }
                .keyboardShortcut("r")
            Button("Stop Everything") { Task { await model.stopAll() } }
                .keyboardShortcut(".")
                .disabled(model.activities.isEmpty)
            Divider()
            Button("Download Selected Now") { Task { await model.runQueue(ids: Array(model.selectedJobs)) } }
                .disabled(model.selectedJobs.isEmpty || model.isQueueRunning)
            Button("Retry") { Task { await model.retry(model.selectedJobList.filter { $0.status == .failed || $0.status == .cancelled }.map(\.id)) } }
                .keyboardShortcut("r", modifiers: [.command, .shift])
                .disabled(!model.selectedJobList.contains { $0.status == .failed || $0.status == .cancelled })
            Button("Move Up") { Task { await model.reprioritize(Array(model.selectedJobs), by: 10) } }
                .keyboardShortcut(.upArrow, modifiers: [.command, .option])
                .disabled(model.selectedJobs.isEmpty)
            Button("Move Down") { Task { await model.reprioritize(Array(model.selectedJobs), by: -10) } }
                .keyboardShortcut(.downArrow, modifiers: [.command, .option])
                .disabled(model.selectedJobs.isEmpty)
            Button("Schedule…") { model.schedulingJobs = model.selectedJobList }
                .keyboardShortcut("t", modifiers: [.command, .option])
                .disabled(model.selectedJobs.isEmpty)
            Button("Edit Download Settings…") { model.editingJob = model.selectedJobList.first }
                .disabled(model.selectedJobs.count != 1 || model.selectedJobList.first?.status == .completed)
            Divider()
            Button("Clean Up Partial Downloads…") { Task { await model.findPartials(model.selectedJobs.isEmpty ? model.jobs.filter { $0.status != .completed }.map(\.id) : Array(model.selectedJobs)) } }
            Button("Show Removed Items") {
                model.selection = .queue
                model.queueFilter = .removed
            }
        }
        CommandMenu("Library") {
            Button("Open") { if let id = model.selectedJobs.first { model.playerRequest = PlayerRequest(jobID: id) } }
                .keyboardShortcut(.downArrow, modifiers: .command)
                .disabled(model.selectedJobList.first?.status != .completed)
            Button("Show in Finder") { if let job = model.selectedJobList.first { model.revealInFinder(job.output) } }
                .keyboardShortcut("r", modifiers: [.command, .option])
                .disabled(model.selectedJobList.first?.output.isEmpty != false)
            Button("Verify Checksums") { Task { await model.verify(Array(model.selectedJobs)) } }
                .disabled(model.selectedJobs.isEmpty)
            Divider()
            Button("Export Collection…") {
                let ids = Array(model.selectedJobs)
                Panels.chooseFolder(prompt: "Export") { url in Task { await model.exportCollection(ids, to: url) } }
            }
            .disabled(model.selectedJobs.isEmpty)
            Button("Relink Moved Items…") {
                let ids = Array(model.selectedJobs)
                Panels.chooseFolder(prompt: "Relink") { url in Task { await model.relink(ids, root: url) } }
            }
            .disabled(model.selectedJobs.isEmpty)
            Button("Import Bundles…") {
                Panels.chooseFolder(prompt: "Import") { url in Task { await model.importBundles(from: url) } }
            }
            Divider()
            Button("Search Transcripts") { model.selection = .transcripts; model.focusSearch = true }
                .keyboardShortcut("f", modifiers: [.command, .shift])
        }
        CommandMenu("Playback") {
            // Bare-key shortcuts (Space, J/K/L, I/O, ←/→) are handled by the player window itself so they never
            // steal typing from text fields; the menu lists them for discoverability.
            Button(player?.isPlaying == true ? "Pause  (Space)" : "Play  (Space)") { player?.togglePlay() }
                .disabled(player == nil)
            Button("Play Backward  (J)") { player?.shuttle("j") }.disabled(player == nil)
            Button("Stop  (K)") { player?.shuttle("k") }.disabled(player == nil)
            Button("Play Forward  (L)") { player?.shuttle("l") }.disabled(player == nil)
            Divider()
            Button("Mark In  (I)") { player?.setIn() }.disabled(player == nil)
            Button("Mark Out  (O)") { player?.setOut() }.disabled(player == nil)
            Divider()
            Button("Back 5 Seconds  (←)") { player?.seek(by: -5) }.disabled(player == nil)
            Button("Forward 5 Seconds  (→)") { player?.seek(by: 5) }.disabled(player == nil)
            Divider()
            Button("Transcribe") { player?.transcribe() }.disabled(player == nil || player?.transcript != nil)
            Button(player?.showTranscript == true ? "Hide Transcript" : "Show Transcript") { player?.showTranscript.toggle() }
                .keyboardShortcut("t", modifiers: [.command, .shift])
                .disabled(player == nil)
        }
        CommandGroup(replacing: .help) {
            Link("VideoShadows Help", destination: URL(string: "https://github.com/ShadowfetchStudio/videoshadows#readme")!)
            Link("Keyboard Shortcuts", destination: URL(string: "https://github.com/ShadowfetchStudio/videoshadows#keyboard-shortcuts")!)
            Divider()
            Button("Show Activity Log") { model.showLog = true }
            Link("Report a Problem", destination: URL(string: "https://github.com/ShadowfetchStudio/videoshadows/issues")!)
        }
    }
}
