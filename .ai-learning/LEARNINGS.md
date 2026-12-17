# Learnings

**Round 12 · 3.0.0 build 54** · [Review](CRUCIBLE_2026-12-17_R12.md). The queue now appears before the app checks a large interrupted download. That download stays Downloading until its files verify, then turns Completed. A background check can finish before a polling watcher takes its first sample, so it must announce its own change.

**Round 11 · 3.0.0 build 53** · [Review](CRUCIBLE_2026-12-17_R11.md). A damaged queue record appears as an unreadable job. Other downloads remain visible and can start.

**Round 10 · 3.0.0 build 52** · [Review](CRUCIBLE_2026-12-17_R10.md). A queue process killed after publishing its verified download now reopens as completed, without a second download or leftover partial files.

**Round 9 · 3.0.0 build 51** · [Review](CRUCIBLE_2026-12-17_R9.md). A malformed setting or an unknown duration in one stored job no longer prevents the queue from loading.

**Round 8 · 3.0.0 build 50** · [Review](CRUCIBLE_2026-12-17_R8.md). Queue refresh now sends only recognized download settings. A large obsolete option can no longer hide all jobs.

**Round 7 · 3.0.0 build 49** · [Review](CRUCIBLE_2026-12-17_R7.md). Build 49 keeps the last complete queue visible after a failed refresh and offers an accessible Retry action.

**Round 6 · 3.0.0 build 48** · [Review](CRUCIBLE_2026-12-17_R6.md). The native app now refreshes large queues in bounded pages and applies the result only after all jobs arrive.

**Round 5 · 3.0.0 build 47** · [Review](CRUCIBLE_2026-12-16_R5.md). Eleven bridge trials covered local queue operations, cancellation, clipping, transcripts and worker cleanup.

[Continuous review](LEARNING_LOOP.md) · Run `python3 -B .ai-learning/loop.py` for the current priorities, evidence and next experiments.

- Tests must run with a throwaway HOME: `tests/conftest.py` now sets `HOME` to a temp dir at import, so first-launch migration and `Store()` defaults never see the owner's real library. Keep that block first in conftest.
- Playwright browsers live inside the venv package (`.venv/.../playwright/driver/package/.local-browsers`); run tests and builds with `PLAYWRIGHT_BROWSERS_PATH=0`. There is no `~/Library/Caches/ms-playwright` on the owner's Mac.
- FFmpeg/ffprobe are in `~/.local/bin` (not Homebrew). `runtime.configure_tool_path()` adds `~/.local/bin` based on `HOME`, so when smoke-testing a bundle under a temp HOME, symlink `<tempHOME>/.local/bin` to the real one.
- Settings, profiles, theme and the last options live in the SQLite `settings` table, not QSettings. The only macOS preference keys VideoBot ever wrote were Cocoa open-panel state.
- `defaults export <missing-domain> -` exits 0 with an empty dict; treat "empty" as "absent".
- `shutil.copytree` recurses through the module-level name `copytree`; a monkeypatched wrapper must accept `*args` and only act on the top-level call.
- Copying an SQLite WAL database: copy `.sqlite3`, `-wal`, `-shm` byte-for-byte first, compare hashes, and only then open the COPY (opening it checkpoints the WAL into the copy). Never open the source.
- PyInstaller output is already ad-hoc signed; `codesign --force --deep --sign <id>` re-signs it with the Apple Development identity and passes `--verify --deep --strict` (see TEST_HISTORY for the 2.8.0 result).
- `git mv` stages the rename; a later `git rm` of a renamed file needs `-f`.
- `osacompile` produces an applet with `Assets.car` + `CFBundleIconName`; to use a custom `.icns`, replace `applet.icns`, delete `Assets.car` and the `CFBundleIconName` key, then re-sign ad hoc.

## 3.0.0 (native app)

- `NSWindow` created in a unit test must set `isReleasedWhenClosed = false`, or closing it crashes the test runner (signal 11) under ARC.
- An offscreen SwiftUI hierarchy exposes an almost empty accessibility tree and `cacheDisplay` misses the sidebar and vibrancy; test accessibility and take screenshots against the real running app.
- CGEvent `postToPid` reaches menu key equivalents of a background app but not SwiftUI `onKeyPress`/first-responder handlers; drive buttons with `AXPress` instead.
- An AXTable lookup that picks "the last table" falls back to the sidebar outline when the content table does not exist yet; wait for the content (e.g. count result checkboxes) before selecting rows.
- In a grouped `Form`, a `TextField` inside an `HStack` gets its title put in the label column and the field collapses; hide the label and give a prompt.
- Python engine as a child: dup stdout for the protocol and point fd 1 at stderr, so stray prints from libraries can never corrupt the JSON stream.
- BSD `sort`/`cut` have no `-z`; sort paths deepest-first with awk on newline-separated input (paths in bundles contain no newlines).
- `pyproject` version → Info.plist at build time; build number from `git rev-list --count HEAD`, so rebuild after the last commit for a final artifact.

### Reusable across ShadowCode apps

- **Engine bridge pattern:** keep an existing Python/CLI engine, add a `--bridge` JSON-lines mode (`{"v":1,"id","method","params"}` → `{"v":1,"id","ok",result|error}` + `{"v":1,"event",...}`), and a Swift actor client with ordered line reading, per-request timeouts, restart backoff and graceful stop. Files to copy: `videoshadows/bridge.py` (server skeleton), `macos/Sources/VideoShadowsCore/EngineClient.swift`, `Tests/VideoShadowsCoreTests/Fixtures/fake_engine.py` (crash/hang/ignore-SIGTERM modes for tests).
- **Parent-PID watchdog** in every child process (`VIDEOSHADOWS_PARENT_PID`), so a force-quit app leaves no orphans.
- **Inside-out signing** of a PyInstaller onedir inside an .app with hardened runtime: `scripts/sign_macos.sh` (native branch).
- **Accessibility audit + automation without XCUITest:** `scripts/ax_audit.swift` (tree, audit for unnamed controls, press, set-text, select-row) compiled once with `swiftc`.
- **Launch metrics:** `scripts/measure_launch.swift` (first window via CGWindowList, idle CPU and RSS summed over the app and its children).
- **Never launch the real bundle ID in tests:** `cfprefsd` ignores HOME; build launched copies with a `.test` bundle ID.
