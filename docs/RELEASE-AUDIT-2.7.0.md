# VideoBot 2.7.0 — Audit, Coverage Matrix & Release Record

- **Target platform:** macOS Apple silicon (`arm64`)
- **Hardware verified:** Apple Silicon Mac, macOS 27.2.1 (`arm64`), Python 3.12.15, PySide6 6.10.2
- **Release focus:** Speed, workflow clarity, Apple-native macOS UI, and security hardening

## Component & Workflow Coverage Matrix

| Component / Workflow | Review | Fixes / Improvements | Verification Evidence | Status |
|---|---|---|---|---|
| `videobot/app.py` (MainWindow, sidebar, themes, shortcuts, status strip) | Reviewed | Native macOS sidebar (`_NavStack`), SF Pro font, Apple Light/Dark/System themes, transparent labels/checkboxes, in-memory row cache, 1 MiB clipboard cap, `&` mnemonic escaping | `tests/test_desktop.py`, `tests/test_workflow_250.py`, `tests/test_v270.py`, before/after screenshots (Dark + Light) | Verified |
| `videobot/table.py` (Queue & Library lists) | Reviewed | Apple-style rounded row cards, color-coded status & project badges, shortened `~` paths, empty states, auto-hidden pager ≤ 100 rows; preserved 100-slot AX-safe architecture | `tests/test_mac_hardening.py`, `tests/test_v270.py` (1,000-row stress + paging) | Verified |
| `videobot/player.py` (Preview, clip markers, transcript search) | Reviewed | System Blue `#0A84FF` In/Out range fill and markers, Apple typography & primary actions | `tests/test_media_tools.py`, packaged `--smoke-ui` playback check | Verified |
| `videobot/storage.py` (SQLite queue, FTS5, migrations) | Reviewed | Additive `user_version=27` composite indexes (`idx_jobs_active_order`, `idx_jobs_claim`) | `tests/test_core.py`, `tests/test_everyday.py`, `tests/test_mac_hardening.py` | Verified |
| `videobot/discovery.py` (yt-dlp + Playwright discovery) | Reviewed | Early scroll-loop exit on non-scrollable pages; eliminated duplicate `SCAN` evaluation | `tests/test_discovery.py`, `tests/test_release.py`, `scripts/package_smoke.py` | Verified |
| `videobot/runtime.py` (Subprocess IPC, redaction, safe JSON) | Reviewed | Adaptive 10–50 ms JSONL event polling; unified `read_safe_json()` symlink + size guard | `tests/test_core.py`, `tests/test_v270.py` | Verified |
| `videobot/library.py`, `downloader.py`, `media_tools.py`, `recovery.py` | Reviewed | Enforced `read_safe_json()` across manifest & transcript reads; preserved strict FFmpeg protocol whitelists | `tests/test_core.py`, `tests/test_media_tools.py`, `tests/test_release.py`, `tests/test_v270.py` | Verified |
| `videobot/cli.py`, `engine.py`, `worker.py`, `background.py`, `maintenance.py` | Reviewed | Verified compatibility with `2.7.0`, pipeline CLI, process-tree cancellation, and launchd config | `tests/test_core.py`, `tests/test_workflow_250.py`, `tests/test_release.py` | Verified |
| Packaging & Local Install (`scripts/build.py`, `packaging/videobot.spec`, `/Applications/VideoBot.app`) | Reviewed | PyInstaller Apple silicon `.app` + `.dmg`, `package_smoke.py`, backup + safe replacement of `/Applications/VideoBot.app` | `scripts/package_smoke.py`, `codesign -dvv`, live launch & Info.plist verification | Verified |

## Performance Measurements (Before vs. After)

| Metric | VideoBot 2.6.0 (Baseline) | VideoBot 2.7.0 (After) | Change |
|---|---|---|---|
| Qt startup missing-font alias scan (`"Sans Serif"`) | 34.0 ms warning | 0 ms (eliminated via `.AppleSystemUIFont`) | **-34 ms** |
| Live search/filter on 1,000-job queue (keystroke) | 42.6 ms (full SQLite + JSON reload) | **1.5 ms** (in-memory fingerprint cache) | **28× faster** |
| Cached no-op `refresh_jobs()` | 0.3 ms | **0.1 ms** | **3× faster** |
| Static non-scrollable browser discovery wait | ≥ 1.2 s (3 × 0.4 s scroll polls) | **0 s** (1-pass exit when `scrollable=false`) | **-1.2 s / page** |

## Security Review Summary

- **Symlink & oversized JSON hardening:** Consolidated `read_safe_json()` in `runtime.py` and applied it to `library.bundle_files()`, `downloader.py` recovery, `media_tools.relink()`, and `recovery.import_bundles()`.
- **Clipboard input bound:** Capped `paste_urls()` at 1 MiB to match file import and drag-and-drop bounds.
- **Dependency audit (`pip-audit`):** 0 known vulnerabilities across all locked dependencies.
- **Credential isolation:** Session-only cookie handling preserved; no cookies persisted in profiles, settings, launchd agents, or exports.
