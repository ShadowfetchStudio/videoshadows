# Architecture

VideoShadows 3 is two programs in one bundle:

- **The app** (`macos/`, Swift 6, SwiftUI, macOS 15+). `VideoShadowsCore` holds the bridge client (`EngineClient`, an actor) and the decoded models; `VideoShadowsUI` holds `AppModel` (`@MainActor @Observable`, the single source of UI state) and the views; the `VideoShadows` executable is the `@main` App. The app never opens the database or runs downloads itself.
- **The engine** (the Python package, frozen with PyInstaller into `Contents/Resources/engine/videoshadows-engine`). `enginehost.py` is its entry point: `--bridge` serves the JSON-lines protocol in `bridge.py` (see [BRIDGE.md](BRIDGE.md)); `--worker-task` and `--background-queue` are the same worker and LaunchAgent paths 2.x used; anything else is the `videoshadows` CLI.

```
VideoShadows.app/Contents/MacOS/VideoShadows   (SwiftUI)
        │ stdin/stdout, one JSON object per line (protocol v1)
        ▼
Resources/engine/videoshadows-engine --bridge  (bridge.py → engine, storage, library …)
        │ spawns per task, cancel file + process tree
        ▼
videoshadows-engine --worker-task <request>    (downloads, clips, transcription)
```

Supervision: `EngineClient` starts the engine with `VIDEOSHADOWS_PARENT_PID`; if the engine exits unexpectedly it is restarted with backoff (0.5, 1, 2, 4, 8 s; the count resets after 60 s of stable running) and the app reports the state. On quit the app closes the engine's stdin, waits up to 8 s, then sends SIGTERM and finally SIGKILL. The engine cancels its tasks on EOF/SIGTERM, and every engine and worker process watches its parent PID, so nothing is left running if the app is killed. The app's own executable forwards `--engine …`, `--worker-task` and `--background-queue` to the embedded engine, so a 2.8 LaunchAgent that points at `Contents/MacOS/VideoShadows` keeps working.

Signing: every nested Mach-O is signed inside-out with the hardened runtime; the engine executables get `packaging/native/engine.entitlements` (JIT and unsigned executable memory for Python/Chromium, library validation off for the bundled dylibs); the app itself gets no entitlements.

The 2.x Qt UI (`app.py`, `player.py`, `table.py`, `videoshadows-desktop`) is deprecated and kept until [PARITY.md](PARITY.md) is fully verified.

## Engine modules

`models.py` defines serializable options and candidates. `discovery.py` selects native extractor enumeration or bounded same-origin Playwright discovery. `storage.py` owns transactional queue state. `downloader.py` owns staged transfers, validation, transformation and publication. `engine.py` coordinates durable jobs. `cli.py` exposes headless operation and a JSON event protocol. `worker.py` supervises a separate process tree for the desktop. `app.py` renders those events and manages selection/profiles/history.

## States

`queued → running → completed | failed | cancelled`. Retry transitions failed/cancelled back to queued. A process owner token prevents another runner from finishing its jobs. SQLite transactions prevent concurrent claim of the same record. Restart recovery checks both PID and process creation time, so reused process IDs do not leave stale jobs running forever. Access-denied process checks are treated conservatively. When the app's engine starts, an interrupted job whose bundle folder already exists keeps its dead owner and stays `running` while a background thread hashes that bundle. It then becomes completed, or cancelled if any file fails verification. The first queue page no longer waits for that hashing. Quitting stops the check and the next start repeats it.

## File ownership

Only job-owned staging is modified or cleaned. Finished bundles appear by rename on the same filesystem after ffprobe validation. Exact postprocessor paths replace filename globs. An already-existing bundle is reused only when its job ID and all manifest hashes verify. Existing unrecognized files/folders cause a visible failure and are preserved.

## Authentication and privacy

Authentication configuration is passed to the worker through a private temporary request file, removed immediately after reading. Cookie choices are excluded from persisted option profiles. Source URLs can contain credentials in query strings; these are retained privately for retry and redacted from logs/manifests. Do not share your queue database. No background telemetry is implemented.

## Extension points

Add source-specific discovery through yt-dlp before adding broad DOM heuristics. Add new output policies through Options and downloader validation, with CLI/GUI serialization tests. Keep GUI state out of the engine so it can run on a headless machine. Remote network control of the queue is not implemented in this release.

## Local library tools

`media_tools.py` owns verified relinking, new derived clip bundles and transcription publication. `player.py` owns QMediaPlayer preview, saved range markers and timestamp navigation. CLI and GUI call the same background operations through TaskWorker. Transcription uses local faster-whisper CPU int8, or the optional external whisper.cpp CLI with Metal and a user-selected GGML model. CPU model downloads require an explicit flag. SQLite `transcripts` and `transcript_segments` tables are additive migrations. Search offers a parameterized Unicode-casefolded literal substring or a quoted SQLite FTS5 phrase, limits results, and excludes soft-removed records. FTS insert/delete triggers track active transcript segments. Backups include the index; model caches and media require separate backup.

Relinking compares-and-updates the observed completed path after checking identity, options and hashes. Transcripts publish uniquely named sidecar folders before atomically replacing the index, preserving earlier versions. Clips publish a new UUID bundle and completed record with parent/hash/range provenance. Media originals are never overwritten.

## Recovery, tables and background execution

`recovery.py` verifies imports, active transcript identity and source hashes, restores excerpt notes, and rolls back newly registered rows if an import fails. Collection export copies real files, rejects symlinks, reverifies copied media and writes its completion marker last. Cancellation leaves a partial folder without that marker.

`table.py` uses an internal model for ID-based selection, with ordinary checkbox/label widgets for native presentation. It reuses at most 100 visible row controls and retains selection across pages. Filter refresh restores only still-visible IDs. No virtual native table-cell objects are tied to changing model rows. Repeated native accessibility inspection passed the former crash sequence; full screen-reader qualification remains a separate task.

`background.py` creates an opt-in per-user launch agent for an installed app. The agent polls bounded watched sources and uses the same transactional queue engine. It stores no cookies, does not wake the computer, and is not enabled automatically.

## Rename from VideoBot (2.8.0)

VideoShadows was previously called VideoBot. `migration.py` runs before the first `Store()` of a desktop or CLI launch that uses the default data folder. If `Application Support/VideoShadows` is absent and `Application Support/VideoBot` exists, it copies the folder into a hidden sibling (`.VideoShadows.migrating-*`), compares the inventory (paths, types, sizes) with the source before and after the copy, compares SHA-256 of database files and their WAL/SHM, runs SQLite `integrity_check` on every copied database, writes `migrated-from-videobot.json`, then renames the sibling into place. Any failure removes the partial copy and stops the launch (otherwise an empty library would be created and the copy never retried). A running VideoBot process blocks the copy. The VideoBot folder is never opened by SQLite; it is only read by the file copy. Preferences move with `defaults export`/`defaults import` only while the new domain is empty. `VIDEOSHADOWS_HOME`, the legacy `VIDEOBOT_HOME` and `VIDEOSHADOWS_SKIP_MIGRATION` disable the copy.

Library folders keep working across the rename: `runtime.job_staging` resumes partials in `.videobot-staging`, `maintenance.staging` inventories both staging names, and the downloader recovers a verified `VideoBot-<job-id>` bundle instead of downloading again. New output uses `VideoShadows-<job-id>` and `.videoshadows-staging`.

`background.py` knows VideoBot's agent label (`com.shadowfetchstudio.videobot.queue`). VideoShadows refuses to install its own agent (`com.shadowfetchstudio.videoshadows.queue`) while the old one is loaded, and `disable_legacy_agent()` uses `launchctl bootout` plus `launchctl disable`, leaving the plist file in place.
