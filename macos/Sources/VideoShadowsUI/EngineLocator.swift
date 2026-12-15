import Foundation
import VideoShadowsCore

/// Finds the engine: the copy embedded in the app bundle, or a development override.
///
/// - `VIDEOSHADOWS_ENGINE`: path to an engine executable (`videoshadows-engine`), started with `--bridge`.
/// - `VIDEOSHADOWS_ENGINE_PYTHON`: path to a Python with the `videoshadows` package; runs `-m videoshadows.bridge`.
public enum EngineLocator {
    public static var bundledEngine: URL? {
        guard let resources = Bundle.main.resourceURL else { return nil }
        let url = resources.appendingPathComponent("engine/videoshadows-engine")
        return FileManager.default.isExecutableFile(atPath: url.path) ? url : nil
    }

    public static func configuration(environment: [String: String] = ProcessInfo.processInfo.environment) -> EngineConfiguration? {
        var env = environment
        // Finder-launched apps get a minimal PATH; the engine adds Homebrew and ~/.local/bin itself.
        env["VIDEOSHADOWS_APP"] = "native"
        if let path = environment["VIDEOSHADOWS_ENGINE"], !path.isEmpty {
            return EngineConfiguration(executable: URL(fileURLWithPath: path), arguments: ["--bridge"], environment: env)
        }
        if let python = environment["VIDEOSHADOWS_ENGINE_PYTHON"], !python.isEmpty {
            return EngineConfiguration(executable: URL(fileURLWithPath: python), arguments: ["-m", "videoshadows.bridge"], environment: env)
        }
        guard let engine = bundledEngine else { return nil }
        return EngineConfiguration(executable: engine, arguments: ["--bridge"], environment: env)
    }
}
