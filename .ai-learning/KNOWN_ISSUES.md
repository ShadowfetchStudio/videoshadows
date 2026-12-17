# Known issues

**[Round 13 · 3.0.0 build 56](CRUCIBLE_2026-12-17_R13.md)** · A damaged manifest cannot identify its own missing download. Keep the original media and metadata together.

**Round 12 · 3.0.0 build 54** · [Review](CRUCIBLE_2026-12-17_R12.md). An interrupted job reads Downloading while its bundle is checked. A queue started during that check hashes the bundle again. Claims still scan every damaged row ahead of a healthy one. A damaged row needs removal or restoration.

**Round 11 · 3.0.0 build 53** · [Review](CRUCIBLE_2026-12-17_R11.md). A damaged row needs removal or restoration. Many unreadable entries can slow assignment. Crash recovery hashing still runs during startup.

**Round 10 · 3.0.0 build 52** · [Review](CRUCIBLE_2026-12-17_R10.md). One stored job with malformed JSON still stops the whole queue from loading. Recovery hashes a large interrupted bundle during engine start, which delays the first queue page. A kill before publication still needs a test.

**Round 9 · 3.0.0 build 51** · [Review](CRUCIBLE_2026-12-17_R9.md). The queue projection does not repair stored settings. Editing and saving a damaged job may replace invalid values with defaults. Malformed JSON and a process failure during output publication still need tests.

**Round 8 · 3.0.0 build 50** · [Review](CRUCIBLE_2026-12-17_R8.md). Oversized supported fields can still exceed a page. File rename interruption, memory under mutation and spoken Retry feedback remain open.

**Round 7 · 3.0.0 build 49** · [Review](CRUCIBLE_2026-12-17_R7.md). Very large individual records still need a bounded preview. Crash recovery at the file rename boundary and spoken feedback on Retry are pending.

**Round 6 · 3.0.0 build 48** · [Review](CRUCIBLE_2026-12-17_R6.md). The bridge still retains one snapshot proportional to the queue size. A single job above the page limit fails the refresh. Retry after a crash between file publication and library commit still needs a separate test.

**Round 5 · 3.0.0 build 47** · [Review](CRUCIBLE_2026-12-16_R5.md). Close and reopen during library recovery and real provider behavior need separate checks.

- Historical docs (`CHANGELOG` entries ≤ 2.7.0, `docs/RELEASE-AUDIT*`, `docs/AUDIT-RESOLUTION-2.3.md`, `docs/releases/`, `docs/EVERYDAY-UPGRADE-PLAN.md`, `docs/IMPLEMENTATION-PLAN.md`, `docs/CAPABILITIES-AND-WORKFLOWS.md`) intentionally keep the VideoBot name and old GitHub links.
- Release builds from CI are ad-hoc signed and not notarized. Local builds can be signed with an Apple Development certificate, which Gatekeeper on other Macs does not trust either.
- `package_smoke.py` needs network access (tiny Whisper model download) and the `say` command.
- Migration is blocked while any VideoBot process runs (detected by process name/command line via psutil). A VideoBot launched from an unusual path with a renamed executable would not be detected; the before/after inventory comparison is the second line of defence.
- The legacy LaunchAgent prompt only appears when the plist exists AND launchd has it loaded; a plist that exists but is unloaded is ignored (it would not run anyway until next login, when it would load again unless disabled). Settings → Background Queue… offers the disable action whenever it is loaded.
- `packaging/windows.iss` is unmaintained and untested (renamed only).

## Native app (3.0)

- Parity with the Qt UI is not fully verified: rows marked Code/Owner in `docs/PARITY.md` (real keyboard shortcuts in the player and ⌘L/⌘F focus, drag-and-drop, notification permission, background queue from /Applications, transcription with a model download, correct transcript, excerpts, edit/schedule sheets, relink, export collection, import bundles) were implemented but not exercised end to end.
- Key events posted with CGEvent to an app that is not frontmost do not reach SwiftUI key handlers, so the automated checks pressed buttons through the accessibility API instead.
- One unexplained exit of the test app (no crash report, engine gone too) during a screenshot run on 2026-12-15 while a slow download ran; two longer reruns of the same sequence did not reproduce it. Exit status is now recorded by the scratch run script; watch for it.
- Failed downloads with tries left are started again by "Start due items automatically" (engine retry policy, same as Qt). Users may read it as a surprise retry.
- `ImageRenderer`/`cacheDisplay` offscreen renders leave the sidebar blank and some text colours wrong; use real-window `screencapture -l` for screenshots.
- The engine is ~460 MB of the 582 MB bundle (Chromium headless shell, CTranslate2, PyAV). Trimming is in the backlog.
- Not notarized; Gatekeeper on other Macs will warn.
