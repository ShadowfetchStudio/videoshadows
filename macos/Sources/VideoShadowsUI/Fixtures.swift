import Foundation
import VideoShadowsCore

/// Sample data for SwiftUI previews, snapshot tests and screenshots. Never written anywhere.
public enum Fixtures {
    public static let now = Date(timeIntervalSince1970: 1_797_000_000).timeIntervalSince1970

    public static var jobs: [Job] {
        var interview = OutputOptions(destination: "/Users/Shared/Media")
        interview.project = "Civic Archive"
        interview.tags = "interview, council"
        var harbor = OutputOptions(destination: "/Users/Shared/Media")
        harbor.project = "Coastal Survey"
        harbor.tags = "harbor, timelapse"
        var audio = OutputOptions(destination: "/Users/Shared/Media")
        audio.audioOnly = true
        audio.project = "Coastal Survey"
        audio.tags = "nature"
        return [
            Job(id: "a1", status: .running, title: "Harbor Renewal Public Meeting", url: "https://example.org/watch/harbor-meeting",
                creator: "City of Example", duration: 5420, options: interview, attempts: 1, priority: 10, created: now - 600),
            Job(id: "a2", status: .queued, title: "Ferry Schedule Briefing", url: "https://example.org/watch/ferry", creator: "Port Authority",
                duration: 312, options: interview, created: now - 500),
            Job(id: "a3", status: .queued, title: "Waterfront Walkthrough", url: "https://example.org/watch/walk", creator: "Port Authority",
                duration: 905, options: harbor, priority: 5, notBefore: now + 86400 * 400, created: now - 400),
            Job(id: "a4", status: .failed, title: "Old Press Conference", url: "https://example.org/watch/press", duration: 1800,
                options: interview, attempts: 3, error: "The server returned 404 Not Found. The video may have been removed.", created: now - 300),
            Job(id: "b1", status: .completed, title: "City Council Interview", url: "https://example.org/watch/council", creator: "Civic Archive",
                duration: 1260, options: interview, output: "/Users/Shared/Media/VideoShadows-b1", created: now - 86400 * 3),
            Job(id: "b2", status: .completed, title: "Harbor Timelapse at Dusk", url: "https://example.org/watch/dusk", creator: "Coastal Survey",
                duration: 184, options: harbor, output: "/Users/Shared/Media/VideoShadows-b2", created: now - 86400 * 2),
            Job(id: "b3", status: .completed, title: "Forest Ambience Field Recording", url: "https://example.org/listen/forest",
                creator: "Coastal Survey", duration: 2710, options: audio, output: "/Users/Shared/Media/VideoShadows-b3", created: now - 86400),
            Job(id: "c1", status: .completed, title: "City Council Interview — harbor budget", url: "https://example.org/watch/council",
                creator: "Civic Archive", duration: 42, options: interview, output: "/Users/Shared/Media/VideoShadows-c1", created: now - 3600, isClip: true),
        ]
    }

    public static var candidates: [Candidate] {
        [
            Candidate(ref: "c1", title: "Harbor Renewal Public Meeting", url: "https://example.org/watch/harbor-meeting", creator: "City of Example",
                      duration: 5420, formats: ["1080p mp4", "720p mp4", "480p webm", "audio m4a"]),
            Candidate(ref: "c2", title: "Ferry Schedule Briefing", url: "https://example.org/watch/ferry", creator: "Port Authority",
                      duration: 312, formats: ["720p mp4", "360p mp4"]),
            Candidate(ref: "c3", title: "Waterfront Walkthrough", url: "https://example.org/watch/walk", creator: "Port Authority",
                      duration: 905, formats: ["2160p webm", "1080p mp4"]),
        ]
    }

    public static var tools: ToolsStatus {
        ToolsStatus(tools: ["ffmpeg": "/opt/homebrew/bin/ffmpeg", "ffprobe": "/opt/homebrew/bin/ffprobe", "deno": nil, "node": "/opt/homebrew/bin/node"],
                    ready: true, jsRuntime: "/opt/homebrew/bin/node", toolPath: "")
    }

    @MainActor
    public static func model(selection: SidebarItem = .queue) -> AppModel {
        let model = AppModel(engine: nil)
        model.loadFixture(jobs: jobs, candidates: candidates,
                          progress: ["a1": VideoShadowsCore.Progress(fraction: 0.62, bytesPerSecond: 4_200_000, eta: 95, phase: "Downloading")],
                          tools: tools)
        model.selection = selection
        model.urlText = "https://example.org/playlist/harbor"
        return model
    }
}
