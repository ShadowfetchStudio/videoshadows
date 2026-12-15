import Darwin
import Foundation
import SwiftUI
import VideoShadowsCore
import VideoShadowsUI

/// The 2.8 background queue LaunchAgent and worker processes call `VideoShadows.app/Contents/MacOS/VideoShadows`
/// with engine arguments. Hand those straight to the embedded engine before any UI starts.
private func forwardEngineArgumentsIfNeeded() {
    let arguments = CommandLine.arguments
    guard arguments.count >= 2, ["--background-queue", "--worker-task", "--engine"].contains(arguments[1]) else { return }
    guard let engine = EngineLocator.bundledEngine else {
        FileHandle.standardError.write(Data("VideoShadows: the embedded engine is missing.\n".utf8))
        exit(70)
    }
    let forwarded = arguments[1] == "--engine" ? Array(arguments.dropFirst(2)) : Array(arguments.dropFirst())
    let argv = ([engine.path] + forwarded).map { strdup($0) } + [nil]
    execv(engine.path, argv)
    FileHandle.standardError.write(Data("VideoShadows: could not start the engine (\(errno)).\n".utf8))
    exit(71)
}

@main
struct VideoShadowsApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) private var delegate
    @State private var model: AppModel

    init() {
        forwardEngineArgumentsIfNeeded()
        let model = AppModel(engine: EngineLocator.configuration().map(EngineClient.init(configuration:)))
        _model = State(initialValue: model)
        AppDelegate.model = model
    }

    var body: some Scene {
        Window("VideoShadows", id: "main") {
            ContentView(model: model)
        }
        .defaultSize(width: 1180, height: 720)
        .windowToolbarStyle(.unified)
        .commands { VideoShadowsCommands(model: model) }

        WindowGroup("Player", for: PlayerRequest.self) { $request in
            if let request {
                PlayerWindow(app: model, request: request)
            }
        }
        .defaultSize(width: 1040, height: 640)
        .windowToolbarStyle(.unified(showsTitle: true))

        Settings {
            SettingsView(model: model)
        }
    }
}

@MainActor
final class AppDelegate: NSObject, NSApplicationDelegate {
    static var model: AppModel?

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        guard let model = Self.model else { return .terminateNow }
        // Stop the engine (and every download it runs) before quitting, so nothing is left behind.
        Task {
            await model.shutdown()
            sender.reply(toApplicationShouldTerminate: true)
        }
        return .terminateLater
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { false }
}
