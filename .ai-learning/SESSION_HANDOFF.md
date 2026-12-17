# Session handoff

**[Round 13 · 3.0.0 build 56](CRUCIBLE_2026-12-17_R13.md)** · Relinking a moved download now skips unrelated manifests with malformed job IDs. Valid downloads can still be matched and verified. Move a collection containing both valid and damaged records, reopen Library and time the Finder and keyboard recovery paths on external storage.

**[Round 13 opening pass](CRUCIBLE_2026-12-17_R13.md)** · The full Python suite passed 131 tests with one skip. Ruff lint and formatting passed. This covers the backend and library recovery. No Finder interaction or external download was timed.

**Round 12 · 3.0.0 build 54** · [Review](CRUCIBLE_2026-12-17_R12.md). The queue now appears before the app checks a large interrupted download. That download stays Downloading until its files verify, then turns Completed. An interrupted job reads Downloading while its bundle is checked. A queue started during that check hashes the bundle again. Claims still scan every damaged row ahead of a healthy one. A damaged row needs removal or restoration.

**Round 11 · 3.0.0 build 53** · [Review](CRUCIBLE_2026-12-17_R11.md). A damaged queue record appears as an unreadable job. Other downloads remain visible and can start. A damaged row needs removal or restoration. Many unreadable entries can slow assignment. Crash recovery hashing still runs during startup.

**Round 10 · 3.0.0 build 52** · [Review](CRUCIBLE_2026-12-17_R10.md). A queue process killed after publishing its verified download now reopens as completed, without a second download or leftover partial files. One stored job with malformed JSON still stops the whole queue from loading. Recovery hashes a large interrupted bundle during engine start, which delays the first queue page. A kill before publication still needs a test.

**Round 9 · 3.0.0 build 51** · [Review](CRUCIBLE_2026-12-17_R9.md). A malformed setting or an unknown duration in one stored job no longer prevents the queue from loading. The queue projection does not repair stored settings. Editing and saving a damaged job may replace invalid values with defaults. Malformed JSON and a process failure during output publication still need tests.

**Round 8 · 3.0.0 build 50** · [Review](CRUCIBLE_2026-12-17_R8.md). Queue refresh now sends only recognized download settings. A large obsolete option can no longer hide all jobs. Oversized supported fields can still exceed a page. File rename interruption, memory under mutation and spoken Retry feedback remain open.

**Round 7 · 3.0.0 build 49** · [Review](CRUCIBLE_2026-12-17_R7.md). Build 49 keeps the last complete queue visible after a failed refresh and offers an accessible Retry action. Very large individual records still need a bounded preview. Crash recovery at the file rename boundary and spoken feedback on Retry are pending.

**Round 6 · 3.0.0 build 48** · [Review](CRUCIBLE_2026-12-17_R6.md). The native app now refreshes large queues in bounded pages and applies the result only after all jobs arrive. The bridge still retains one snapshot proportional to the queue size. A single job above the page limit fails the refresh. Retry after a crash between file publication and library commit still needs a separate test.

**Round 5 · 3.0.0 build 47** · [Review](CRUCIBLE_2026-12-16_R5.md). Eleven bridge trials covered local queue operations, cancellation, clipping, transcripts and worker cleanup.

[Continuous review](LEARNING_LOOP.md) · Run `python3 -B .ai-learning/loop.py` for the current priorities, evidence and next experiments.

Native packaging now checks the main executable before replacing a working copy. See [round 4](CRUCIBLE_2026-12-16_R4.md) for the staging checks and open risks.

**VideoShadows 3.0.0 build 45 · source candidate · December 16, 2026.** [Round 4 evidence](CRUCIBLE_2026-12-16_R4.md). Public distribution remains blocked. No change to existing release downloads. Keep SQLite reader locks intact when the queue watcher or another store opens the same database. The two-process reader lock regression failed first and passed after the fix.

Build scripts now stage the complete Mac app before replacing the previous output in one filesystem operation. A mismatched bundle identifier stops replacement. Use a full Git clone for commit-count builds. Shallow checkouts now fail early. The launch probe now averages the middle pair for even samples and rejects invalid measurements.

## 2026-12-15 — Stage B: native SwiftUI flagship (3.0.0)

Done (local commits only; nothing pushed, tagged, released, installed in /Applications or added to the Dock):
- JSON-lines engine bridge (`videoshadows/bridge.py`, `enginehost.py`, `docs/BRIDGE.md`) with pytest coverage; parent-PID watchdog for engine and workers.
- SwiftUI app in `macos/` (Core client + UI + exe), 23 Swift tests, zero warnings with warnings-as-errors.
- `scripts/build_native.sh` (engine without Qt + Swift release + inside-out hardened signing), `scripts/install.sh` now installs the native app (`--qt` for the old one).
- README, CHANGELOG 3.0.0, ARCHITECTURE/DEVELOPMENT, `docs/PARITY.md`, new README screenshot.

Parity: every Qt feature has a native location; rows marked Code/Owner in `docs/PARITY.md` are not verified end to end, so the Qt UI is deprecated but NOT removed.

Next session should start with:
1. A person at the Mac checks the Owner rows in `docs/PARITY.md` (real keyboard, drag and drop, notifications, background queue from /Applications, transcription with a model download).
2. If all pass: remove the Qt UI and PySide6 (see IMPROVEMENT_BACKLOG "Next cycle").
3. Investigate the single unexplained test-app exit (KNOWN_ISSUES) if it recurs.

Scratch (may be deleted any time): `/private/tmp/claude-501/s/051361725017/scratchpad/videoshadows3/` → `release/VideoShadows.app`, the zip, `SHA256SUMS.txt`, `screenshots/{light,dark}/`, `logs/`, fixture library generator `fixture/make_fixture.py`, helper scripts `run.sh`/`quit.sh`/`shots-all.sh`.

Commands that worked:
```sh
PLAYWRIGHT_BROWSERS_PATH=0 QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q
swift test --package-path macos --scratch-path "$S/swiftbuild"
scripts/build_native.sh --out "$S/test-app" --build-dir "$S/build" --bundle-id com.shadowfetchstudio.videoshadows.test [--reuse-engine]
scripts/build_native.sh --out "$S/release" --build-dir "$S/build"        # real bundle ID: never launch it
INSTALL_DIR="$S/apps" scripts/install.sh --app "$S/release/VideoShadows.app"
swiftc -O -o "$S/ax" scripts/ax_audit.swift && "$S/ax" <pid> audit
HOME=$T VIDEOSHADOWS_HOME=$T/data VIDEOSHADOWS_SKIP_PREFERENCES_MIGRATION=1 "$S/measure_launch" <app>/Contents/MacOS/VideoShadows 3 5
```

## 2026-12-15 — Stage A: VideoBot → VideoShadows rebrand (2.8.0)

Done (local commits only; nothing pushed, tagged, released or installed):
- Full rename (package, CLI, bundle id, icon, docs, launcher), version 2.8.0, CHANGELOG entry.
- First-launch copy of the VideoBot library + preferences (`videoshadows/migration.py`), legacy agent handling (`background.py`), legacy bundle/staging compatibility (`runtime.py`, `downloader.py`, `maintenance.py`).
- Out-of-tree build (`scripts/build.py --build-dir/--dist-dir`), signing (`scripts/sign_macos.sh`), installer (`scripts/install.sh`).
- Tests: 17 new migration tests; whole suite isolated under a temp HOME; preference writes guarded.

Verified artifacts (scratch, may be deleted any time): `/private/tmp/claude-501/s/051361725017/scratchpad/videoshadows/` → `dist/VideoShadows.app`, `VideoShadows-2.8.0-macOS-arm64.zip`, `SHA256SUMS.txt`, `logs/`.

Not done / for the lead or next stage:
- GitHub: rename the repo to `ShadowfetchStudio/videoshadows` and update the remote (README/CI links already assume it).
- Nobody has launched VideoShadows against the owner's real VideoBot library. The first real launch will copy `~/Library/Application Support/VideoBot` (one 69,632-byte `queue.sqlite3` as of today) and the two Cocoa panel keys in `com.shadowfetchstudio.videobot`. Quit VideoBot first.
- Installing into /Applications was not done (install.sh tested only with INSTALL_DIR in scratch).
- `docs/images/desktop.png` still shows the VideoBot UI.
- Stage B: SwiftUI flagship. Start from the parity inventory in IMPROVEMENT_BACKLOG.md.

Commands that worked:
```sh
PLAYWRIGHT_BROWSERS_PATH=0 QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q
.venv/bin/ruff check videoshadows tests && .venv/bin/ruff format --check videoshadows tests run.py
PLAYWRIGHT_BROWSERS_PATH=0 .venv/bin/python scripts/build.py --build-dir "$S/build" --dist-dir "$S/dist"
scripts/sign_macos.sh "$S/dist/VideoShadows.app"
HOME="$TMPHOME" PLAYWRIGHT_BROWSERS_PATH=0 .venv/bin/python scripts/package_smoke.py "$S/dist/VideoShadows.app"   # TMPHOME/.local/bin -> ~/.local/bin for ffmpeg
INSTALL_DIR="$S/install-test" scripts/install.sh --app "$S/dist/VideoShadows.app"
```
