# Improvement backlog

**Round 12 · 3.0.0 build 54** · [Review](CRUCIBLE_2026-12-17_R12.md). Measure claim latency with large damaged rows and consider filtering them in SQL. Time the five core jobs for new and returning users. Measure peak memory of paged queue loads at 10,000 rows.

**Round 11 · 3.0.0 build 53** · [Review](CRUCIBLE_2026-12-17_R11.md). Measure recovery and claim latency with a long prefix of damaged jobs. Confirm no invalid job is marked running, edited or deleted by recovery.

**Round 10 · 3.0.0 build 52** · [Review](CRUCIBLE_2026-12-17_R10.md). Store one job with malformed JSON in a disposable library and load the queue. Require the other jobs to load and the damaged row to stay unchanged.

**Round 9 · 3.0.0 build 51** · [Review](CRUCIBLE_2026-12-17_R9.md). Interrupt output publication with a disposable library and verify recovery on relaunch. Require consistent job status, checksum and file ownership without duplicate downloads.

**Round 8 · 3.0.0 build 50** · [Review](CRUCIBLE_2026-12-17_R8.md). Interrupt a refresh while a job completes and retry from the keyboard. Check focus, selection, row uniqueness and stored settings.

**Round 7 · 3.0.0 build 49** · [Review](CRUCIBLE_2026-12-17_R7.md). Interrupt a real refresh after the first page and trigger Retry from the keyboard. Require one consistent list, preserved selection and removal of the warning after recovery.

**Round 6 · 3.0.0 build 48** · [Review](CRUCIBLE_2026-12-17_R6.md). Measure peak and settled memory across repeated refreshes while the worker changes priorities. Require ordered unique IDs per snapshot, cancellation without partial display and stable memory after idle.

**Round 5 · 3.0.0 build 47** · [Review](CRUCIBLE_2026-12-16_R5.md). [Five follow-up experiments](LEARNING_LOOP.md) include a decision check for each pass. Close and reopen during library recovery and real provider behavior need separate checks.

[Continuous review](LEARNING_LOOP.md) · Run `python3 -B .ai-learning/loop.py` for the current priorities, evidence and next experiments.

## Next cycle (after 3.0.0)

1. Verify the remaining `docs/PARITY.md` rows by hand (needs a person at the Mac), then delete the Qt UI (`app.py`, `player.py`, `table.py`, `videoshadows-desktop`, `packaging/videoshadows.spec`, `scripts/build.py`, `install.sh --qt`) and PySide6 from the dependencies.
2. Notarize (Developer ID) so downloads open without warnings.
3. Shrink the engine: drop unused Chromium pieces, lazy-download speech runtimes.
4. XCUITest-style UI tests in an Xcode project (SwiftPM cannot host them) to replace the AX scripts.
5. Thumbnails in Library rows; Quick Look (space) for finished items.
6. Menu-bar extra showing queue progress (Qt had a tray icon).
7. Retry policy: show "will retry at …" for failed items that auto-retry.

## Done in 3.0.0: Qt UI parity inventory (implemented; verification status per row in docs/PARITY.md)

Everything below is user-facing in the 2.8.0 Qt UI (`videoshadows/app.py`, `player.py`, `table.py`) and must exist in the SwiftUI app before the Qt UI is retired. The Python engine (CLI `_task` JSON-events protocol, `Store`, downloader, media tools) can stay behind the native UI; every GUI action today is a `start_task({...})` worker subprocess or a `Store` call.

### Window / shell
- [x] Sidebar navigation: Add Sources, Queue (live count badge), Library (count), Settings; brand title + version; "Documentation & Help" link (README); tool status pill ("Missing: ffmpeg, ffprobe" → opens diagnostics).
- [x] Themes: System / Dark / Light (persisted `theme`), SF system font.
- [x] Bottom status strip: status text, determinate/indeterminate progress, **Stop** (cancels current worker run with grace period), **Log** toggle revealing a bounded plain-text activity log drawer.
- [x] Keyboard: ⌘L focus URLs, ⌘↩ Inspect, ⌘R Run queue, ⌘F focus search, Esc Stop, ⌘1–⌘4 switch pages.
- [x] Drag-and-drop URLs / text files onto the window (1 MiB bound); clipboard paste (1 MiB bound).
- [x] Window size persisted (`window_size`), min 880×620.
- [x] Notifications when the queue finishes (opt-in `notifications`), tray/menu-bar presence.
- [x] Tool-path auto-discovery (Homebrew, /usr/local/bin, ~/.local/bin, ~/.deno/bin) for Finder launches.
- [x] First launch: VideoBot library migration dialogs (welcome/migrated, blocked "quit VideoBot", failed) and the offer to disable VideoBot's background queue (`videoshadows/app.py: adopt_videobot_library`).

### Add Sources page
- [x] Quick output preset menu ("Preset…", applies a saved profile), **Folder…** (destination), **Options** (jumps to Settings), output summary line ("Saving to … · best · native").
- [x] Multi-line URL field (one per line), **Inspect URLs**, **Quick Download** (inspect + queue + run with the active preset), **Review Failed** (re-inspect URLs that failed), **Paste**, **Import…** (text file), **Clear**.
- [x] Candidate table: Save checkbox, Title / Source, Duration, Formats, Creator; "N of M selected"; **All** / **None**.
- [x] Preview pane: thumbnail (network fetch, LRU cache, 32 MB image limit) + details of the focused candidate.
- [x] **Download Selected** (queue checked + run due) and **Queue for Later**.
- [x] Truncated-discovery warnings, unknown sizes shown honestly.

### Queue page
- [x] Search field + status filter (All active, queued, running, failed, cancelled, completed, Removed) + summary.
- [x] Table: Title, Status (colour badge), Tries, Output / error, ID, Priority, Scheduled; paged (≤100 visible rows), ID-based multi-select retained across pages/filters.
- [x] **Run Queue**, **Run Selected**, **Retry**, **Edit…** (loads job options into Settings with an "Editing settings for the selected queued job" banner, **Apply Changes** / **Cancel**; format-affecting edits create a revision `-rN`), **Schedule…** (priority + earliest start dialog), **Remove** (soft), **Undo**, **Restore Selected**, **Clean Partials…** (inventory, then confirm delete; only idle jobs' staging).
- [x] **Auto-run due jobs while open** (5 s scheduler tick).
- [x] Live per-job progress, speed/ETA when known, phases (downloading, validating, completed/failed/cancelled).

### Library page
- [x] Search (title/project/tags/folder/ID), table: Title, Project, Tags, Folder, ID.
- [x] Double-click → Preview / clip / transcribe window.
- [x] **Search Transcripts…** dialog: substring or "Indexed word / phrase search (whole words)" (FTS5), results list, double-click seeks the preview.
- [x] **Open in Finder**, **Copy Path**, **Copy JSON**, **Verify** (SHA-256 re-check), **Export JSON / CSV…** (redacted source credits), **Export Collection…** (portable copy, completion marker), **Relink Moved…** (choose parent or single bundle; ambiguity reported).

### Preview / clip / transcribe window (`player.py: MediaDialog`)
- [x] Embedded player: Play/Pause, timeline with marked range highlight, clock (HH:MM:SS.mmm), volume slider; keys: Space play/pause, I / O mark in/out, ←/→ seek 5 s (ignored while a text field has focus).
- [x] Mark In / Mark Out (buttons + numeric fields, persisted markers), **Export Marked Clip…** (new bundle, H.264/AAC MP4 or AAC M4A).
- [x] **Save named excerpt…**, **Export saved excerpts…**.
- [x] Transcription: model picker (tiny/base/small), "Allow model download on first use", "Use Apple Metal via whisper.cpp" + **Choose Metal model…** (GGML .bin), **Transcribe Locally**.
- [x] Transcript list (click line to seek) with filter field, **Open TXT / VTT / JSON folder**, **Correct transcript…** (editor dialog, saves a new version), accuracy note.
- [x] Footer: status message, **Stop background task**, **Close preview**.

### Settings page
- [x] Saved profiles: picker, **Load**, **Save** (name prompt), **Delete**; defaults seeded (`engine.default_profiles`).
- [x] Output: destination (+ chooser), max resolution (best/2160/1440/1080/720/480/360/worst), container (native/mp4/webm), Audio only, audio format (mp3/m4a/flac/wav/opus), lossy bitrate (64–320), project, tags, Editing-compatible H.264/AAC, subtitle languages, Include automatic captions, Save thumbnail, Embed metadata, Download a time range (start/end s), Accurate range, rights notes.
- [x] Limits & Safety: page budget, item budget, maximum job size (GiB), free-space reserve (GiB), transfer retries, success cooldown (≥5 s), bandwidth limit (KiB/s, 0 = Unlimited).
- [x] Session Authentication: browser cookies (chrome/chromium/firefox/edge/brave/safari), cookie file; session-only, never persisted.
- [x] Appearance: theme, notify when queue finishes.
- [x] System & Maintenance: tools folder (+ chooser), **Check Dependencies** (diagnostics), **Export Support Report** (redacted JSON), **Back Up Queue & Profiles** (SQLite backup), **Recovery / Import Bundles** (import verified bundles; restore a backup into a NEW database), **Background Queue…** (enable/disable LaunchAgent; disable old VideoBot agent), **Watched Sources…** (≤25 public sources, interval minutes, uses current output settings, requires background queue), **Check Releases**.

### Non-UI parity to keep
- [x] CLI stays: doctor inspect add list edit organize run clean-partials restore-backup clip transcribe relink profiles pipeline (`videoshadows` command).
- [x] Data: same `Application Support/VideoShadows/queue.sqlite3`; the SwiftUI app must read the existing schema (user_version 27) or keep using the Python engine.
- [x] Accessibility names on controls (present in Qt via `accessibleName`).

## Other backlog
- Regenerate `docs/images/desktop.png` with VideoShadows branding and fixture data.
- At 880 px window width the Add Sources toolbar clips "Inspect URLs" / "Quick Download" labels (seen in the offscreen 2.8.0 smoke screenshot); give the buttons a minimum width or wrap the row.
- CI: the Desktop packages workflow still uploads an ad-hoc-signed DMG; consider Developer ID + notarization once the account is set up.
- Consider a `videoshadows migrate --status` CLI command that prints the migration marker.
- `packaging/windows.iss` could be deleted (platform unmaintained).
