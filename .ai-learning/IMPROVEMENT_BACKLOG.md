# Improvement backlog

## Next stage: native SwiftUI flagship — Qt UI parity inventory

Everything below is user-facing in the 2.8.0 Qt UI (`videoshadows/app.py`, `player.py`, `table.py`) and must exist in the SwiftUI app before the Qt UI is retired. The Python engine (CLI `_task` JSON-events protocol, `Store`, downloader, media tools) can stay behind the native UI; every GUI action today is a `start_task({...})` worker subprocess or a `Store` call.

### Window / shell
- [ ] Sidebar navigation: Add Sources, Queue (live count badge), Library (count), Settings; brand title + version; "Documentation & Help" link (README); tool status pill ("Missing: ffmpeg, ffprobe" → opens diagnostics).
- [ ] Themes: System / Dark / Light (persisted `theme`), SF system font.
- [ ] Bottom status strip: status text, determinate/indeterminate progress, **Stop** (cancels current worker run with grace period), **Log** toggle revealing a bounded plain-text activity log drawer.
- [ ] Keyboard: ⌘L focus URLs, ⌘↩ Inspect, ⌘R Run queue, ⌘F focus search, Esc Stop, ⌘1–⌘4 switch pages.
- [ ] Drag-and-drop URLs / text files onto the window (1 MiB bound); clipboard paste (1 MiB bound).
- [ ] Window size persisted (`window_size`), min 880×620.
- [ ] Notifications when the queue finishes (opt-in `notifications`), tray/menu-bar presence.
- [ ] Tool-path auto-discovery (Homebrew, /usr/local/bin, ~/.local/bin, ~/.deno/bin) for Finder launches.
- [ ] First launch: VideoBot library migration dialogs (welcome/migrated, blocked "quit VideoBot", failed) and the offer to disable VideoBot's background queue (`videoshadows/app.py: adopt_videobot_library`).

### Add Sources page
- [ ] Quick output preset menu ("Preset…", applies a saved profile), **Folder…** (destination), **Options** (jumps to Settings), output summary line ("Saving to … · best · native").
- [ ] Multi-line URL field (one per line), **Inspect URLs**, **Quick Download** (inspect + queue + run with the active preset), **Review Failed** (re-inspect URLs that failed), **Paste**, **Import…** (text file), **Clear**.
- [ ] Candidate table: Save checkbox, Title / Source, Duration, Formats, Creator; "N of M selected"; **All** / **None**.
- [ ] Preview pane: thumbnail (network fetch, LRU cache, 32 MB image limit) + details of the focused candidate.
- [ ] **Download Selected** (queue checked + run due) and **Queue for Later**.
- [ ] Truncated-discovery warnings, unknown sizes shown honestly.

### Queue page
- [ ] Search field + status filter (All active, queued, running, failed, cancelled, completed, Removed) + summary.
- [ ] Table: Title, Status (colour badge), Tries, Output / error, ID, Priority, Scheduled; paged (≤100 visible rows), ID-based multi-select retained across pages/filters.
- [ ] **Run Queue**, **Run Selected**, **Retry**, **Edit…** (loads job options into Settings with an "Editing settings for the selected queued job" banner, **Apply Changes** / **Cancel**; format-affecting edits create a revision `-rN`), **Schedule…** (priority + earliest start dialog), **Remove** (soft), **Undo**, **Restore Selected**, **Clean Partials…** (inventory, then confirm delete; only idle jobs' staging).
- [ ] **Auto-run due jobs while open** (5 s scheduler tick).
- [ ] Live per-job progress, speed/ETA when known, phases (downloading, validating, completed/failed/cancelled).

### Library page
- [ ] Search (title/project/tags/folder/ID), table: Title, Project, Tags, Folder, ID.
- [ ] Double-click → Preview / clip / transcribe window.
- [ ] **Search Transcripts…** dialog: substring or "Indexed word / phrase search (whole words)" (FTS5), results list, double-click seeks the preview.
- [ ] **Open in Finder**, **Copy Path**, **Copy JSON**, **Verify** (SHA-256 re-check), **Export JSON / CSV…** (redacted source credits), **Export Collection…** (portable copy, completion marker), **Relink Moved…** (choose parent or single bundle; ambiguity reported).

### Preview / clip / transcribe window (`player.py: MediaDialog`)
- [ ] Embedded player: Play/Pause, timeline with marked range highlight, clock (HH:MM:SS.mmm), volume slider; keys: Space play/pause, I / O mark in/out, ←/→ seek 5 s (ignored while a text field has focus).
- [ ] Mark In / Mark Out (buttons + numeric fields, persisted markers), **Export Marked Clip…** (new bundle, H.264/AAC MP4 or AAC M4A).
- [ ] **Save named excerpt…**, **Export saved excerpts…**.
- [ ] Transcription: model picker (tiny/base/small), "Allow model download on first use", "Use Apple Metal via whisper.cpp" + **Choose Metal model…** (GGML .bin), **Transcribe Locally**.
- [ ] Transcript list (click line to seek) with filter field, **Open TXT / VTT / JSON folder**, **Correct transcript…** (editor dialog, saves a new version), accuracy note.
- [ ] Footer: status message, **Stop background task**, **Close preview**.

### Settings page
- [ ] Saved profiles: picker, **Load**, **Save** (name prompt), **Delete**; defaults seeded (`engine.default_profiles`).
- [ ] Output: destination (+ chooser), max resolution (best/2160/1440/1080/720/480/360/worst), container (native/mp4/webm), Audio only, audio format (mp3/m4a/flac/wav/opus), lossy bitrate (64–320), project, tags, Editing-compatible H.264/AAC, subtitle languages, Include automatic captions, Save thumbnail, Embed metadata, Download a time range (start/end s), Accurate range, rights notes.
- [ ] Limits & Safety: page budget, item budget, maximum job size (GiB), free-space reserve (GiB), transfer retries, success cooldown (≥5 s), bandwidth limit (KiB/s, 0 = Unlimited).
- [ ] Session Authentication: browser cookies (chrome/chromium/firefox/edge/brave/safari), cookie file; session-only, never persisted.
- [ ] Appearance: theme, notify when queue finishes.
- [ ] System & Maintenance: tools folder (+ chooser), **Check Dependencies** (diagnostics), **Export Support Report** (redacted JSON), **Back Up Queue & Profiles** (SQLite backup), **Recovery / Import Bundles** (import verified bundles; restore a backup into a NEW database), **Background Queue…** (enable/disable LaunchAgent; disable old VideoBot agent), **Watched Sources…** (≤25 public sources, interval minutes, uses current output settings, requires background queue), **Check Releases**.

### Non-UI parity to keep
- [ ] CLI stays: doctor inspect add list edit organize run clean-partials restore-backup clip transcribe relink profiles pipeline (`videoshadows` command).
- [ ] Data: same `Application Support/VideoShadows/queue.sqlite3`; the SwiftUI app must read the existing schema (user_version 27) or keep using the Python engine.
- [ ] Accessibility names on controls (present in Qt via `accessibleName`).

## Other backlog
- Regenerate `docs/images/desktop.png` with VideoShadows branding and fixture data.
- At 880 px window width the Add Sources toolbar clips "Inspect URLs" / "Quick Download" labels (seen in the offscreen 2.8.0 smoke screenshot); give the buttons a minimum width or wrap the row.
- CI: the Desktop packages workflow still uploads an ad-hoc-signed DMG; consider Developer ID + notarization once the account is set up.
- Consider a `videoshadows migrate --status` CLI command that prints the migration marker.
- `packaging/windows.iss` could be deleted (platform unmaintained).
