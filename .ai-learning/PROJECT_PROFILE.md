# Project profile — VideoShadows

**[Round 13 · 3.0.0 build 56](CRUCIBLE_2026-12-17_R13.md)** · Relinking a moved download now skips unrelated manifests with malformed job IDs. Valid downloads can still be matched and verified.

**Round 12 · 3.0.0 build 54** · [Review](CRUCIBLE_2026-12-17_R12.md). The queue now appears before the app checks a large interrupted download. That download stays Downloading until its files verify, then turns Completed.

**Round 11 · 3.0.0 build 53** · [Review](CRUCIBLE_2026-12-17_R11.md). A damaged queue record appears as an unreadable job. Other downloads remain visible and can start.

**Round 10 · 3.0.0 build 52** · [Review](CRUCIBLE_2026-12-17_R10.md). A queue process killed after publishing its verified download now reopens as completed, without a second download or leftover partial files.

**Round 9 · 3.0.0 build 51** · [Review](CRUCIBLE_2026-12-17_R9.md). A malformed setting or an unknown duration in one stored job no longer prevents the queue from loading.

**Round 8 · 3.0.0 build 50** · [Review](CRUCIBLE_2026-12-17_R8.md). Queue refresh now sends only recognized download settings. A large obsolete option can no longer hide all jobs.

**Round 7 · 3.0.0 build 49** · [Review](CRUCIBLE_2026-12-17_R7.md). Build 49 keeps the last complete queue visible after a failed refresh and offers an accessible Retry action.

**Round 6 · 3.0.0 build 48** · [Review](CRUCIBLE_2026-12-17_R6.md). The native app now refreshes large queues in bounded pages and applies the result only after all jobs arrive.

**Round 5 · 3.0.0 build 47** · [Review](CRUCIBLE_2026-12-16_R5.md). Eleven bridge trials covered local queue operations, cancellation, clipping, transcripts and worker cleanup.

Native packaging now checks the main executable before replacing a working copy. See [round 4](CRUCIBLE_2026-12-16_R4.md) for the staging checks and open risks.

**VideoShadows 3.0.0 build 45 · source candidate · December 16, 2026.** [Round 4 evidence](CRUCIBLE_2026-12-16_R4.md). Public distribution remains blocked. No change to existing release downloads.

- **What:** native macOS media-download queue and local library (discover → select → queue → download → verify → clip/transcribe), plus a headless CLI on the same engine.
- **Name history:** VideoShadows was previously called VideoBot (renamed in 2.8.0, 2026-12-15). Sixth app of the ShadowfetchStudio "Shadow" family (StreamShadows, ClipShadows, VoiceShadows, SnapShadows, WireShadows).
- **Version:** 3.0.0 (`videoshadows/__init__.py`, `pyproject.toml`). Native bundle: CFBundleShortVersionString from `pyproject.toml`, CFBundleVersion = `git rev-list --count HEAD` (written by `scripts/build_native.sh`).
- **Stack (3.0):** SwiftUI app in `macos/` (Swift 6 language mode, macOS 15+, Xcode 27.1 / Swift 6.4 on the owner's Mac, warnings are errors) + Python engine frozen with PyInstaller (no Qt) in `Contents/Resources/engine`, talking JSON lines (`docs/BRIDGE.md`).
- **Engine stack:** Python 3.12 (venv at `.venv`, 3.12.15), PySide6 6.10.2 (Essentials + Addons), yt-dlp 2026.11.23, Playwright (headless Chromium), faster-whisper (CPU int8) / optional whisper.cpp Metal, FFmpeg/ffprobe (external), SQLite (WAL), PyInstaller.
- **Platform:** macOS on Apple silicon only. Linux/Windows are no longer maintained (`packaging/windows.iss` is historical).
- **Identifiers:** Python package `videoshadows`; distribution `videoshadows`; entry points `videoshadows` (CLI), `videoshadows-engine` (bridge/worker host) and `videoshadows-desktop` (deprecated Qt UI); bundle id `com.shadowfetchstudio.videoshadows`; launch-agent label `com.shadowfetchstudio.videoshadows.queue`; artifacts `VideoShadows-<version>-macOS-arm64.*`.
- **Data:** `~/Library/Application Support/VideoShadows/queue.sqlite3` (+ `speech-models/`, background logs). Override with `VIDEOSHADOWS_HOME` (legacy `VIDEOBOT_HOME` honoured).
- **Legacy data (owner has a real one, do not touch):** `~/Library/Application Support/VideoBot/queue.sqlite3`, prefs domain `com.shadowfetchstudio.videobot` (only Cocoa open-panel keys as of 2026-12-15), caches in `~/Library/Caches/com.shadowfetchstudio.videobot` and `~/Library/HTTPStorages/...` (regenerable, not migrated). No VideoBot LaunchAgent installed on the owner's Mac as of 2026-12-15. No Keychain items.
- **Repo:** local `projects/videoshadows`; `origin` = `ShadowfetchStudio/videoshadows`, `videobot-old` = the old repo (the lead manages remotes; leave them alone). The lead installed 2.8.0 in /Applications and the Dock; agents must not touch either.
- **License:** MIT (dependencies keep their own licenses; bundle carries THIRD-PARTY-NOTICES).
- **UI status:** the native app is what `scripts/install.sh` builds. The Qt UI is deprecated but kept until every row of `docs/PARITY.md` is verified.
