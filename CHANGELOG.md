# Changelog

## Unreleased

Relinking a moved download now skips unrelated manifests with malformed job IDs. Valid downloads can still be matched and verified. [Round 13 evidence](.ai-learning/CRUCIBLE_2026-12-17_R13.md).

The queue now appears before the app checks a large interrupted download. That download stays Downloading until its files verify, then turns Completed. [Round 12 results and open checks](.ai-learning/CRUCIBLE_2026-12-17_R12.md).

A damaged queue record appears as an unreadable job. Other downloads remain visible and can start. [Round 11 results and open checks](.ai-learning/CRUCIBLE_2026-12-17_R11.md).

A queue process killed after publishing its verified download now reopens as completed, without a second download or leftover partial files. [Round 10 results and open checks](.ai-learning/CRUCIBLE_2026-12-17_R10.md).

A malformed setting or an unknown duration in one stored job no longer prevents the queue from loading. [Round 9 results and open checks](.ai-learning/CRUCIBLE_2026-12-17_R9.md).

Queue refresh now sends only recognized download settings. A large obsolete option can no longer hide all jobs. [Round 8 results and open checks](.ai-learning/CRUCIBLE_2026-12-17_R8.md).

Build 49 keeps the last complete queue visible after a failed refresh and offers an accessible Retry action. [Round 7 results and open checks](.ai-learning/CRUCIBLE_2026-12-17_R7.md).

The native app now refreshes large queues in bounded pages and applies the result only after all jobs arrive. [Round 6 results and open checks](.ai-learning/CRUCIBLE_2026-12-17_R6.md).

Eleven bridge trials covered local queue operations, cancellation, clipping, transcripts and worker cleanup. [Round 5 results and open checks](.ai-learning/CRUCIBLE_2026-12-16_R5.md).

Added a [continuous review](.ai-learning/LEARNING_LOOP.md) with measured baselines, five prioritized experiments and automated checks for missing evidence and stale updates.

Native packaging now checks the main executable before replacing a working copy. Incomplete staged apps are rejected before replacement. [Verification](.ai-learning/CRUCIBLE_2026-12-16_R4.md).

### VideoShadows for Mac · 3.0.0 build 45

Keep SQLite reader locks intact when the queue watcher or another store opens the same database. Build scripts now stage the complete Mac app before replacing the previous output in one filesystem operation. A mismatched bundle identifier stops replacement. Use a full Git clone for commit-count builds. Shallow checkouts now fail early. The launch probe now averages the middle pair for even samples and rejects invalid measurements. See the [Crucible review](.ai-learning/CRUCIBLE_2026-12-16_R4.md).

## 3.0.0 — A native Mac app

VideoShadows is now a native macOS app built with SwiftUI. The engine that finds, downloads, checks, clips and transcribes media is the same one as before; it now runs inside the app, and your library, presets and settings carry over as they are.

- **Feels like a Mac app.** A sidebar with Discover, Queue, Library, Clips and Transcripts, plus your Projects and Tags. Sortable tables, an inspector that shows where each item came from, its checksums, rights notes and folder, and context menus that match the menu bar. Follows light and dark appearance, and every control has a name for VoiceOver.
- **Paste and go.** Paste a link into the toolbar (⌘L) and press Return, or drop links onto the window. Pick what to keep, then Download or Queue for Later. Quick Download does everything in one step.
- **A clearer queue.** Each item shows its state with a symbol and words, a real progress bar with speed and time left, and its schedule. Retry, reorder, schedule, edit and remove from the context menu or the keyboard. Removing asks first and can be undone; your files are never deleted.
- **A real player.** Videos open in their own window. Space plays and pauses, J/K/L shuttle, I and O mark a range, and ⌘E exports it as a new clip with a progress bar. The transcript sits alongside: click a line to jump there, search it, or correct it (the original is kept).
- **Search what was said.** Transcripts searches every transcript in your library, and opens the video at the right moment.
- **Settings in one place,** grouped the macOS way: General, Downloads, Transcription, Background Queue, Tools, Privacy and Advanced. Tools shows whether FFmpeg is installed and how to fix it if not. Browser sign-in for a download lasts only until you quit and is never saved.
- **Sturdier.** If the engine stops unexpectedly, the app says so, restarts it and carries on; interrupted downloads resume. Quitting stops every download it started, so nothing keeps running in the background by accident.
- **Faster start, lighter at rest.** First window in about 0.38 s (was 0.44 s), 0 % CPU when idle (was 0.5 %), 167 MB with the engine (was 180 MB).
- **Coming from 2.8 or VideoBot:** the VideoBot library copy still happens on first launch, exactly as in 2.8. A 2.8 background queue keeps working.
- **For developers:** the engine speaks a documented JSON-lines protocol (`docs/BRIDGE.md`); `scripts/build_native.sh` builds and signs the app, and `scripts/install.sh` installs it. The old Qt window (`videoshadows-desktop`) is deprecated and will be removed in a later release; see `docs/PARITY.md`.

## 2.8.0 — VideoShadows

VideoBot is now **VideoShadows**, the sixth app in the ShadowfetchStudio "Shadow" family. Nothing about how downloads, the queue, clips or transcripts work has changed.

- **New name everywhere:** app, window titles, menus, notifications, dialogs, docs, the command-line tools (`videoshadows`, `videoshadows-desktop`), the Python package (`videoshadows`), the macOS bundle ID (`com.shadowfetchstudio.videoshadows`) and package names (`VideoShadows-<version>-macOS-arm64.*`). The repository moves to `ShadowfetchStudio/videoshadows`.
- **New icon** matching the Shadow family, built into every macOS icon size from one 1024 px master.
- **Your VideoBot library comes along, untouched.** On first launch VideoShadows copies `~/Library/Application Support/VideoBot` to `~/Library/Application Support/VideoShadows`, checks the copy (file count and sizes, database checksums and an SQLite integrity check) and only then uses it. The VideoBot folder is never moved, changed or deleted. Window/panel preferences are copied the same way. If VideoBot is still running, or the copy cannot be verified, VideoShadows says so and does not start with an empty library.
- **Old media folders keep working.** `VideoBot-<job-id>` bundles and `.videobot-staging` partial downloads are still recognised for recovery, resume and cleanup. New downloads are saved as `VideoShadows-<job-id>`.
- **VideoBot's background queue** is detected. VideoShadows offers to disable it (its file is kept) and will not run its own background queue alongside it.
- `VIDEOSHADOWS_HOME` relocates application data; `VIDEOBOT_HOME` is still honoured. `VIDEOSHADOWS_SKIP_MIGRATION=1` skips the copy.
- Build and install tooling: `scripts/build.py --build-dir/--dist-dir`, `scripts/sign_macos.sh` (Apple Development identity when available, otherwise ad hoc) and `scripts/install.sh` (staged copy, verified swap, keeps `.previous` until success).

Earlier entries below describe the app under its previous name, VideoBot.

## 2.7.0 — Apple-Native macOS UI, Speed & Security Polish (macOS Apple silicon only)

- **Apple-Native macOS Interface & Workflow:**
  - Redesigned the desktop shell around a native macOS sidebar (`Add Sources`, `Queue`, `Library`, `Settings`), crisp SF Pro (`.AppleSystemUIFont`) typography, authentic Apple Light (`#F5F5F7` / `#007AFF`), Apple Dark (`#1C1C1E` / `#0A84FF`), and automatic macOS `System` appearance support.
  - Eliminated global `QWidget` background-stripe artifacts inside grouped settings cards, removed vertical row-number clutter and harsh gridlines from the discovery table, added color-coded status pills (`Queued`, `Running`, `Failed`, `Cancelled`, `Completed`) and project badges to `StableTable`, and replaced the tall idle progress bar with a slim bottom status strip and expandable log drawer.
  - Added Apple-style empty states, automatic pagination hiding for lists ≤ 100 items, a contextual blue job-editing banner in Settings, and a filled System Blue In/Out range indicator in the embedded media player.
- **Speed & Responsiveness:**
  - Eliminated Qt's 34 ms startup missing-font alias scan by configuring `.AppleSystemUIFont` explicitly at launch.
  - Cached decoded SQLite job rows in memory keyed by `jobs_fingerprint()`, cutting 1,000-row live search/filter latency from 42.6 ms to 1.5 ms (28× faster) with zero redundant SQLite queries per keystroke.
  - Added additive SQLite composite indexes (`idx_jobs_active_order`, `idx_jobs_claim`, schema `user_version=27`) and adaptive subprocess event polling (`10–50 ms`) for snappier transfer progress.
  - Optimized browser discovery to exit the adaptive scroll loop immediately on non-scrollable static pages and reuse the final DOM scan without redundant re-evaluation.
- **Security & Hardening:**
  - Unified symlink-safe, size-bounded JSON loading (`read_safe_json`) across `library.py`, `downloader.py`, `media_tools.py`, and `recovery.py`.
  - Enforced a 1 MiB clipboard bound on `paste_urls()` matching `import_urls()` and drag-and-drop.

## 2.6.0 — Performance, Security & Codebase Consolidation (macOS Apple silicon only)

> **Platform policy:** Linux and Windows versions will no longer be updated going forward. All active development, CI, and packaged releases target **macOS on Apple silicon (arm64) only**.

- **Performance & Responsiveness:**
  - Cached native extractor lists and `is_native()` lookups, added `PRAGMA user_version` schema fast-path and `jobs_fingerprint()` change detection in SQLite, cached tool readiness probes, added an LRU thumbnail cache, tracked checked preview rows in O(1), and batched queue updates with `executemany`.
- **UI & Theme Polish:**
  - Modernized Dark and Light themes with explicit high-contrast styling and native Light palette alignment, improved quick-workflow preset switching, and live Queue/Library tab counters.
- **Security & Hardening:**
  - Enforced strict protocol whitelisting across FFmpeg/ffprobe invocations, symlink and size-bounded manifest/notes/transcript loading, strict job-ID validation, and session-only credential isolation.
- **Structural Code Consolidation (>5% LOC Reduction):**
  - Consolidated duplicated subprocess JSONL runners (`run_task_subprocess`), Playwright cookie loading (`playwright_cookies`), bounded manifest walking (`walk_manifests`), shared H.264/FFmpeg helpers, CLI output argument builders, and desktop form/dialog/palette builders — cutting over 5% of total Python LOC (`videobot/*.py`) with zero feature loss.
  - Updated the macOS packaging workflow to derive the DMG version dynamically from `videobot.__version__` and generate macOS-only `.dmg` checksums.

## 2.5.0 — Workflow Studio UI & Stack Pipeline

- **Streamlined Workflow Studio UI (zero capabilities removed):**
  - Added a compact inline Quick-Workflow bar on Tab 1 (`1 Add sources`) with live preset switching (`Source archive`, `Editing H.264`, `Audio MP3`, and custom saved profiles), shortened destination/format summary, one-click **Folder…**, and **All options…** jump to Settings.
  - Added one-step **Quick Download** (inspect → queue → download immediately) and **Paste** clipboard buttons alongside **Inspect URLs** and **Import file**.
  - Added Library **Copy path** and **Copy JSON** actions to hand off completed media bundles (`job_id`, `title`, `output`, `manifest`, `project`, `tags`, with query parameters redacted) directly into editors, shell scripts, or AI agent stacks.
  - Replaced redundant double-scrolling and stacked full-width header buttons with a clean header (`Tools ready` pill, `Check tools`, `Settings`, `Help`), a framed Preview & Action card kept above the fold, and modernized Dark & Light themes.
- **Composable Workflow & Stack CLI:**
  - Added `videobot pipeline` supporting URL arguments, `--stdin`, and `--from-file`, saved `--profile` selection, optional local `--transcribe tiny|base|small`, optional `--export-json` / `--export-csv`, URL deduplication, and single-document redacted `--json` output for shell/jq/agent pipelines.
  - Added `videobot profiles list` and `videobot profiles show <name>` for discovering saved presets from automation scripts.
- **Reliability & Testing:**
  - Fixed a transient `FileNotFoundError` race in `Downloader._ytdlp` when calculating workspace budget while HLS/fragmented downloads rename or delete `.part-Frag*` files.
  - Ensured loopback `NO_PROXY` hygiene in local test fixtures and added end-to-end pipeline, security (embedded-credential refusal), and desktop workflow UI tests (`tests/test_workflow_250.py`).

## 2.4.0 — Mac download workflow

- Start checked downloads directly from inspection or queue them for later. Scheduled items keep their start times.
- Show a live checked count, reveal failed-link review when needed and clear stale queue filters when adding items.
- Clear old preview details on inspection and keep submission disabled until the active worker finishes.

## 2.3.0 — Apple silicon research workspace

- Maintain macOS Apple silicon only; archive earlier platform guidance without deleting old releases.
- Fix filtered selection, Generic source identity collisions, audio-only ceilings, raw audio discovery, tools-path editing, schedule preservation and the clipped footer.
- Add verified bundle recovery, portable collections with saved excerpts, transcript corrections and indexed phrase search.
- Add optional whisper.cpp / Apple Metal transcription, background queue runs and bounded watched sources.
- Replace virtual table cells with paged native checkbox controls after reproducing the accessibility crash; repeated native filter/select/clear checks then passed.
- Package a native icon and exact source/runtime metadata; run Mac-only source and packaged checks with locked dependencies.

See [release notes and validation limits](docs/releases/2.3.0.md).

## 2.2.0 — Library playback and speech tools (source/development builds)

- Embedded Qt media player with scrubbing, volume, persistent visual In/Out markers and immutable-source clip export.
- Relink selected moved bundles with bounded discovery, duplicate detection, revision checks and file hashes.
- Local faster-whisper transcription with explicit model-download opt-in, CPU execution, versioned TXT/VTT/JSON sidecars and a persistent timestamp search index.
- Search across transcripts and open matching media at its timestamp; matching CLI commands and background cancellation.
- Add real decoder compatibility and media operation regressions; extend packaged smoke checks to player, clipping and local transcription.

## 2.1.0 — Daily workspace

- Separate Add, Queue, Library and Settings pages, search/filter, contextual controls, compact layout, themes, shortcuts and optional notifications.
- Edit idle jobs; priority, earliest-start scheduling, selected-only runs, soft removal/restore and undo.
- Project/tags, readable media names, default-player playback, background checksum checks, JSON/CSV credits, backup/restore and scoped partial cleanup.
- MP3/M4A/FLAC/WAV/Opus, bitrate selection, 1440p, accurate ranges and bandwidth controls; matching CLI options.
- Fix thumbnail reply lifetime, recovery ownership race, SQLite sidecar modes, nested signed-link export leakage, fault-isolated discovery, QuickTime identification, retry policy editing and UI-blocking diagnostics.
- Package dependency lock, refreshed capability/workflow audit and regression tests.


## 2.0.0 — November 26, 2026 (source and CI packages)

- Replace the gallery-only loop with native single/playlist/channel inspection and bounded generic discovery.
- Add preview/selection, SQLite queue/history, retry/recovery, profiles, URL imports and library manifests.
- Validate media streams, retain valid small clips, stage partial downloads and publish verified bundles atomically.
- Track exact final output paths, enforce resolution ceilings and correct WebM merge selection.
- Add process-supervised cancellation, coordinated window close, real progress and explicit outcome states.
- Add audio-only output, subtitles, metadata, thumbnails, time ranges and editing-compatible conversion.
- Repair relative/nested metadata extraction, pagination cycles, button handling, scope filtering and JavaScript escapes.
- Add session-only cookie configuration, redacted plain-text logs, disk budgets, bounded retries and diagnostics.
- Switch to PySide6 Essentials and collect third-party notices for desktop packages.
- Add local regression/integration fixtures, platform CI, packaging workflows and updated documentation.
- Fix native desktop shutdown ordering on Linux/Windows and test the real executable through GUI startup, browser inspection and native downloads.
- Redact entire authorization/cookie values, including multi-word Bearer credentials and multiple cookies.
- Find standard Homebrew/user tools when launched from macOS Finder; package acceptance uses a Finder-style PATH.
- Pin current GitHub Actions by commit and bound CI job time.

Current release validation limits are recorded in docs/releases/2.3.0.md; docs/RELEASE-AUDIT.md is historical. CI artifacts are separate from publishing a signed installer or a GitHub Release.
