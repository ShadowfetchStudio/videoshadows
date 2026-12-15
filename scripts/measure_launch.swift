// Measure launch time to first on-screen window, idle CPU and resident memory of an app executable.
//
//   swift scripts/measure_launch.swift <executable> [runs=3] [settle-seconds=5]
//
// The child inherits this process's environment, so point HOME / VIDEOSHADOWS_HOME at a temporary
// folder and set VIDEOSHADOWS_SKIP_PREFERENCES_MIGRATION=1 before running it against VideoShadows.
// Prints one JSON line per run and a median summary. Window detection uses CGWindowListCopyWindowInfo
// (owner PID only; no screen-recording permission needed).
import CoreGraphics
import Foundation

func windowCount(pid: pid_t) -> Int {
    guard let list = CGWindowListCopyWindowInfo([.optionOnScreenOnly], kCGNullWindowID) as? [[String: Any]] else { return 0 }
    return list.filter { ($0[kCGWindowOwnerPID as String] as? pid_t) == pid && (($0[kCGWindowLayer as String] as? Int) ?? 1) == 0 }.count
}

func sample(pid: pid_t) -> (cpu: Double, rssMB: Double) {
    let ps = Process()
    ps.executableURL = URL(fileURLWithPath: "/bin/ps")
    // Sum the app and its direct children (the VideoShadows 3 engine runs as a child process).
    ps.arguments = ["-A", "-o", "pid=,ppid=,%cpu=,rss="]
    let pipe = Pipe()
    ps.standardOutput = pipe
    try? ps.run()
    ps.waitUntilExit()
    let text = String(decoding: pipe.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self)
    var cpu = 0.0, rss = 0.0
    for line in text.split(separator: "\n") {
        let f = line.split(separator: " ", omittingEmptySubsequences: true)
        guard f.count == 4, let p = Int32(f[0]), let pp = Int32(f[1]) else { continue }
        if p == pid || pp == pid { cpu += Double(f[2]) ?? 0; rss += (Double(f[3]) ?? 0) / 1024 }
    }
    return (cpu, rss)
}

let args = CommandLine.arguments
guard args.count >= 2 else { print("usage: measure_launch.swift <executable> [runs] [settle]"); exit(2) }
let runs = args.count > 2 ? Int(args[2]) ?? 3 : 3
let settle = args.count > 3 ? Double(args[3]) ?? 5 : 5
var launches: [Double] = [], cpus: [Double] = [], rsses: [Double] = []
for run in 1...runs {
    let proc = Process()
    proc.executableURL = URL(fileURLWithPath: args[1])
    proc.standardOutput = FileHandle.nullDevice
    proc.standardError = FileHandle.nullDevice
    let start = Date()
    try proc.run()
    var launch = -1.0
    while Date().timeIntervalSince(start) < 30 {
        if windowCount(pid: proc.processIdentifier) > 0 { launch = Date().timeIntervalSince(start); break }
        usleep(5_000)
    }
    Thread.sleep(forTimeInterval: settle)
    // Average CPU over a further 3 s window: ps %cpu is a decaying average, so take three samples.
    var c = 0.0, r = 0.0
    for _ in 0..<3 { let s = sample(pid: proc.processIdentifier); c += s.cpu / 3; r = s.rssMB; Thread.sleep(forTimeInterval: 1) }
    proc.terminate()
    proc.waitUntilExit()
    launches.append(launch); cpus.append(c); rsses.append(r)
    print(String(format: "{\"run\":%d,\"first_window_s\":%.3f,\"idle_cpu_percent\":%.1f,\"rss_mb\":%.0f}", run, launch, c, r))
    Thread.sleep(forTimeInterval: 1)
}
func median(_ v: [Double]) -> Double { let s = v.sorted(); return s[s.count / 2] }
print(String(format: "{\"median_first_window_s\":%.3f,\"median_idle_cpu_percent\":%.1f,\"median_rss_mb\":%.0f}", median(launches), median(cpus), median(rsses)))
