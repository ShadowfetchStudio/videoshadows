# Project profile — VideoShadows

- **What:** desktop media-download queue and local library (discover → select → queue → download → verify → clip/transcribe), plus a headless CLI on the same engine.
- **Name history:** VideoShadows was previously called VideoBot (renamed in 2.8.0, 2026-12-15). Sixth app of the ShadowfetchStudio "Shadow" family (StreamShadows, ClipShadows, VoiceShadows, SnapShadows, WireShadows).
- **Version:** 2.8.0 (`videoshadows/__init__.py`, `pyproject.toml`; bundle versions come from `build-info.json`).
- **Stack:** Python 3.12 (venv at `.venv`, 3.12.15), PySide6 6.10.2 (Essentials + Addons), yt-dlp 2026.11.23, Playwright (headless Chromium), faster-whisper (CPU int8) / optional whisper.cpp Metal, FFmpeg/ffprobe (external), SQLite (WAL), PyInstaller.
- **Platform:** macOS on Apple silicon only. Linux/Windows are no longer maintained (`packaging/windows.iss` is historical).
- **Identifiers:** Python package `videoshadows`; distribution `videoshadows`; entry points `videoshadows` (CLI) and `videoshadows-desktop`; bundle id `com.shadowfetchstudio.videoshadows`; launch-agent label `com.shadowfetchstudio.videoshadows.queue`; artifacts `VideoShadows-<version>-macOS-arm64.*`.
- **Data:** `~/Library/Application Support/VideoShadows/queue.sqlite3` (+ `speech-models/`, background logs). Override with `VIDEOSHADOWS_HOME` (legacy `VIDEOBOT_HOME` honoured).
- **Legacy data (owner has a real one, do not touch):** `~/Library/Application Support/VideoBot/queue.sqlite3`, prefs domain `com.shadowfetchstudio.videobot` (only Cocoa open-panel keys as of 2026-12-15), caches in `~/Library/Caches/com.shadowfetchstudio.videobot` and `~/Library/HTTPStorages/...` (regenerable, not migrated). No VideoBot LaunchAgent installed on the owner's Mac as of 2026-12-15. No Keychain items.
- **Repo:** local `projects/videoshadows`; remote still `ShadowfetchStudio/videobot` (the lead handles the GitHub rename). Docs and URLs already point at `ShadowfetchStudio/videoshadows`.
- **License:** MIT (dependencies keep their own licenses; bundle carries THIRD-PARTY-NOTICES).
- **Next stage:** native SwiftUI rebuild of the UI, must reach parity with the Qt UI (see IMPROVEMENT_BACKLOG.md).
