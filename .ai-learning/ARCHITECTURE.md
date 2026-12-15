# Architecture (verified 2026-12-15, v3.0.0)

## Native app (3.0)

| Piece | Role |
|---|---|
| `macos/Package.swift` | SwiftPM: `VideoShadowsCore` (lib), `VideoShadowsUI` (lib), `VideoShadows` (exe), two test targets. `-warnings-as-errors`, Swift 6 mode. |
| `Core/EngineClient.swift` | actor; spawns the engine, ordered line reader → `AsyncStream<EngineEvent>`, request/response by id with timeouts and cancellation, restart backoff 0.5/1/2/4/8 s (reset after 60 s stable), `stop()` = close stdin → 8 s → SIGTERM → SIGKILL. |
| `Core/Models.swift`, `JSONValue.swift` | Decoded jobs/candidates/progress etc. with explicit snake_case CodingKeys. |
| `UI/AppModel.swift` | `@MainActor @Observable`; all UI state, engine event handling, 5 s due-item scheduler, wake refresh, undo for remove/restore, notices, notifications (opt-in). |
| `UI/*View.swift`, `Commands.swift` | NavigationSplitView + Table + inspector, player window (AVPlayerView), Settings scene (7 panes), menus. |
| `UI/EngineLocator.swift` | `VIDEOSHADOWS_ENGINE` → `VIDEOSHADOWS_ENGINE_PYTHON` (`-m videoshadows.bridge`) → bundled `engine/videoshadows-engine --bridge`. |
| `videoshadows/bridge.py` | protocol v1 server: 47 methods, tasks run as the same worker subprocesses the Qt UI used; candidates kept engine-side behind `ref`s; `jobs.changed` from a 0.5 s fingerprint watcher. |
| `videoshadows/enginehost.py` | frozen entry: `--bridge`, `--worker-task`, `--background-queue`, else CLI. |
| `packaging/engine.spec`, `packaging/native/*` | PyInstaller onedir without Qt; Info.plist template; entitlements (app: none; engine: JIT, unsigned exec memory, no library validation). |
| `scripts/build_native.sh` → `sign_macos.sh` | build engine + Swift release, assemble, sign inside-out with hardened runtime, verify. |

## Engine (unchanged from 2.8 except bridge/enginehost/watchdog)


Authoritative long-form doc: `docs/ARCHITECTURE.md`. Summary of what an agent needs:

| Module | Role |
|---|---|
| `models.py` | `Options` (output/limits/auth fields, `public_dict()` strips cookies) and `Candidate`. |
| `discovery.py` | yt-dlp native enumeration first, else bounded same-origin Playwright crawl. |
| `storage.py` | `Store` (SQLite WAL, `user_version` 27, jobs/settings/transcripts/FTS). `data_dir()`, `explicit_home()`, `platform_data_dir()`. Settings table holds options, profiles, theme, tool_path, window size, watched sources. |
| `downloader.py` | Job-owned staging → validate (ffprobe) → transform → manifest + SHA-256 → atomic rename to `VideoShadows-<job>[-rN]`. Recovers a verified existing bundle (also legacy `VideoBot-<job>`). |
| `engine.py` | `run_queue`, `inspect_urls`, `run_pipeline`, profiles. |
| `cli.py` | argparse CLI + `_task` JSON-events protocol used by the desktop worker. Commands: doctor inspect add list edit organize run clean-partials restore-backup clip transcribe relink profiles pipeline. |
| `worker.py` / `runtime.run_task_subprocess` | Desktop runs every task in a supervised subprocess (`--worker-task` in frozen builds). |
| `app.py` | PySide6 `MainWindow` (sidebar: Add Sources, Queue, Library, Settings) + `main()` (also handles `--worker-task`, `--background-queue`, `--smoke-ui`). |
| `player.py` | `MediaDialog` preview/clip/transcribe; `TranscriptSearch` dialog. |
| `table.py` | `StableTable` (ID-based selection, ≤100 reused row widgets, paging). |
| `media_tools.py` | relink, clip bundles, transcription publish. |
| `recovery.py` | import bundles, export collection. |
| `maintenance.py` | partial cleanup (both staging names), backup restore into a NEW db. |
| `background.py` | opt-in LaunchAgent; legacy VideoBot agent detection/disable. |
| `migration.py` | first-launch copy of the VideoBot library + preferences. |

Flow: GUI/CLI → `Store` (transactional claim with owner token + pid/create-time recovery) → worker subprocess → `Downloader` → bundle on disk + row update.

Packaging: `scripts/build.py` → `create_icon.create()` (sips/iconutil from `packaging/icon/VideoShadows-1024.png`) → `build-info.json` → `third_party.collect()` → PyInstaller `packaging/videoshadows.spec` (reads `VIDEOSHADOWS_BUILD_DIR`). Signing `scripts/sign_macos.sh`, install `scripts/install.sh`.

`VideoShadows.app` at the repo root is a small AppleScript launcher that runs `run.py` from the checkout (not the PyInstaller app).
