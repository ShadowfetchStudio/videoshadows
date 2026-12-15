# Qt → native parity (VideoShadows 3.0)

Every user-facing feature of the 2.8 Qt UI (inventory in `.ai-learning/IMPROVEMENT_BACKLOG.md`) and where it lives in the native app.

How each row was verified:

- **App** — exercised in the built, signed native app against a throwaway fixture library (temp `HOME`), driven through the accessibility API (`scripts/ax_audit.swift`) and checked with a window screenshot.
- **Bridge** — the engine call behind it is covered by `tests/test_bridge.py` (real engine, temp database).
- **Swift test** — `swift test` in `macos/` (unit, fake engine or offscreen rendering).
- **Code** — implemented and compiled, but not exercised here.
- **Owner** — needs a person at the Mac (real keyboard/mouse focus, system permission prompts, an install in /Applications).

## Window / shell

| Qt feature | Native location | Verified |
|---|---|---|
| Sidebar: Add Sources, Queue (count), Library (count), Settings | Sidebar: Discover, Queue (badge), Library, Clips, Transcripts; Projects and Tags sections; Settings is the standard Settings window (⌘,) | App |
| Brand title + version | Window title per section; version in Settings › General and About | App |
| Documentation & Help link | Help › VideoShadows Help, Keyboard Shortcuts, Report a Problem | Code |
| Tool status pill ("Missing: ffmpeg…") | Activity bar shows "Missing: …" linking to Settings › Tools; onboarding tool check | App (Tools pane), Code (missing state) |
| Themes System / Dark / Light | Settings › General › Appearance (Match System default) | App (light and dark screenshots use it) |
| Status strip with progress, Stop, Log drawer | Activity bar: status, determinate progress, Stop (⌘.), Activity log toggle (⇧⌘Y) | App |
| ⌘L URLs, ⌘↩ Inspect, ⌘R Run, ⌘F search, Esc Stop, ⌘1–⌘4 pages | ⌘L address field, ⌘↩ Inspect, ⌘R Start/Pause, ⌘F search, ⌘. Stop, ⌘1–⌘5 sections | App (⌘2–⌘5 and ⌘, sent as key events), Owner (⌘L/⌘F focus with a real keyboard) |
| Drag-and-drop URLs / text (1 MiB bound) | Drop links or text on the window or sidebar | Swift test (address parsing and 1 MiB bound), Owner (real drag) |
| Clipboard paste (1 MiB) | Discover › More › Paste Addresses, ⇧⌘V | Code |
| Window size persisted, min 880×620 | Standard window restoration; sidebar selection and inspector in `@SceneStorage`; minimum sizes on columns | App (default size), Owner (restore after relaunch) |
| Notifications when queue finishes (opt-in), tray | Settings › General › Notify me when downloads finish (asks for permission when turned on) | Code, Owner (permission prompt). No menu-bar extra (the Dock icon and notifications cover it) |
| Tool-path auto-discovery | Engine `configure_tool_path` (unchanged); Settings › Tools shows what was found | App |
| First launch: VideoBot migration dialogs, disable old background queue | Engine runs the migration on `hello`; in-window notice + onboarding line when copied; blocked state shows the reason; Settings › Background Queue offers to turn VideoBot's queue off | Bridge (migrated and blocked cases), Code (UI) |

## Add Sources → Discover

| Qt feature | Native location | Verified |
|---|---|---|
| Preset menu, Folder…, Options, output summary | Discover preset menu (presets, Change Save Folder…, Download Settings…), summary line under the address editor | App |
| Multi-line URL field, Inspect, Quick Download, Review Failed, Paste, Import…, Clear | Address editor; Inspect (⌘↩); Quick Download (⇧⌘↩); More › Paste, Import from Text File… (⌘O), Try Failed Addresses Again, Clear | App (Inspect), Bridge (quick download), Code (import/paste/clear) |
| Candidate table: Save checkbox, Title/Source, Duration, Formats, Creator; N of M; All/None | Discover table (sortable), "N of M selected", Select All / Select None, context menu | App |
| Preview pane with thumbnail | Inspector: thumbnail (fetched by the engine), source, site, creator, duration, formats | App (no thumbnail on the fixture pages), Code (thumbnail fetch) |
| Download Selected / Queue for Later | Discover bottom bar; toolbar Add to Queue | App |
| Truncated-discovery warnings, unknown sizes | "N addresses couldn't be read" disclosure with each reason; unknown durations shown as "—" | App |

## Queue

| Qt feature | Native location | Verified |
|---|---|---|
| Search + status filter (incl. Removed) + summary | Toolbar search with scopes; Show menu (Active, Queued, Downloading, Failed, Cancelled, Done, Removed); subtitle summary | App |
| Table: Title, Status badge, Tries, Output/error, ID, Priority, Scheduled; paging; multi-select | Table: Title (+ error or project), Status (symbol + text), Progress (bar, speed, ETA, or schedule), Tries, Priority, Added; sortable; multi-select. ID is in Copy Details as JSON. No paging needed (Table is virtualised) | App |
| Run Queue / Run Selected | Toolbar Start/Pause (⌘R); Download Now (context menu, Queue menu) | App |
| Retry | Context menu, Queue › Retry (⇧⌘R) | Bridge, Code (UI) |
| Edit… (options of a queued job; revision on format change) | Edit Download Settings… sheet | Bridge, Code (UI) |
| Schedule… (priority + earliest start) | Schedule… sheet; Move Up / Move Down (⌥⌘↑/↓) | Bridge, Code (UI) |
| Remove (soft), Undo, Restore | Remove… with confirmation (⌘⌫ / Delete), Edit › Undo, Restore from the Removed filter | Bridge, Code (UI) |
| Clean Partials… (inventory then confirm) | Clean Up Partial Downloads… → confirmation listing count and size | Bridge (inventory), Code (UI) |
| Auto-run due jobs while open (5 s) | "Start due items automatically" (Queue header and Settings › General) | App (fixture's due item started on launch) |
| Live progress, speed/ETA, phases | Progress column and inspector; activity bar | App |

## Library (plus Clips, Projects, Tags)

| Qt feature | Native location | Verified |
|---|---|---|
| Search; Title, Project, Tags, Folder, ID | Search field; Title, Duration, Project, Tags, Creator, Saved; folder in the inspector | App |
| Double-click → player | Double-click / Return / Open (⌘↓) opens the player window | App |
| Search Transcripts… (substring or whole words) | Transcripts section (⌘5): Any text / Whole words; choosing a line opens the player there | App |
| Open in Finder, Copy Path, Copy JSON | Context menu and Library menu: Show in Finder (⌥⌘R), Copy Path, Copy Details as JSON; inspector buttons | Code |
| Verify (SHA-256) | Verify Checksums (context menu, Library menu, inspector); seal badge per row | Bridge, Code (UI) |
| Export JSON / CSV… | File › Export Library List… (⇧⌘E), Settings › Advanced | Bridge, Code (UI) |
| Export Collection… | Context menu / Library menu | Code (engine path unchanged from Qt) |
| Relink Moved… | Context menu / Library menu | Code (engine path unchanged from Qt) |

## Player window (was MediaDialog)

| Qt feature | Native location | Verified |
|---|---|---|
| Player: play/pause, timeline with range, HH:MM:SS.mmm clock | AVFoundation player; timeline with the marked range; timecode | App |
| Space, I/O, ←/→ 5 s (not while typing) | Space, J/K/L, I/O, ←/→ (⇧ for one frame) handled by the window, so typing in fields is never captured; listed in the Playback menu | App (buttons), Owner (real key presses) |
| Mark In / Mark Out buttons + numeric fields, persisted | Mark In / Mark Out buttons and fields; saved per item | App |
| Export Marked Clip… (new bundle) | Export Clip (⌘E) with determinate progress and Stop | App (clip created), Bridge |
| Save named excerpt…, Export saved excerpts… | Excerpts menu: Save Marked Range as Excerpt… (⌘S), Export All Excerpts…, jump to an excerpt | Bridge, Code (UI) |
| Transcription: model, allow download, Metal + model file, Transcribe | Transcript panel form; Settings › Transcription for the Metal model | Code (needs a model download), engine path unchanged |
| Transcript list (click to seek) + filter, Open folder, Correct transcript…, accuracy note | Transcript panel: click a line to seek, current line highlighted, Find field, Show Transcript Files in Finder, Correct Transcript… sheet, "Machine transcript" note | App (list, highlight), Code (correction sheet) |
| Footer: status, Stop background task, Close | Message line under the controls, Stop for clip/transcription, standard window close | App |

## Settings

| Qt feature | Native location | Verified |
|---|---|---|
| Saved profiles: picker, Load, Save, Delete, defaults | Settings › Downloads › Presets (apply, save, delete with confirmation); Discover preset menu | Bridge, App (pane) |
| Output options (destination … rights notes) | Settings › Downloads (shared form, also used by Edit Download Settings) | App |
| Limits & safety | Settings › Downloads › Limits and safety | App |
| Session authentication (browser cookies / cookie file, never saved) | Settings › Privacy (session only; kept in memory) | Code |
| Appearance, notify | Settings › General | App |
| Tools folder, Check Dependencies | Settings › Tools (status per tool, fix-it steps, folder chooser, Check Again) | App |
| Export Support Report | Settings › Advanced › Save Support Report… | Bridge |
| Back Up Queue & Profiles | Settings › Advanced › Back Up Library…, File › Back Up Library… | Bridge |
| Recovery / Import Bundles; restore backup into a new DB | Settings › Advanced › Import Downloaded Bundles…, Restore Backup to a New Library…; Library › Import Bundles… | Bridge (restore), Code (import) |
| Background Queue… (enable/disable; disable VideoBot's) | Settings › Background Queue | App (pane), Owner (needs the app in /Applications) |
| Watched Sources… (≤25, interval) | Settings › Background Queue › Watched sources | Bridge |
| Check Releases | Settings › General › Check for Updates (opens the releases page) | Code |

## Non-UI parity

| Item | Status | Verified |
|---|---|---|
| CLI (`videoshadows …`) unchanged | Unchanged; also reachable as `VideoShadows.app/Contents/MacOS/VideoShadows --engine <cli args>` | pytest |
| Same data (`Application Support/VideoShadows/queue.sqlite3`, schema 27) | The engine owns the database; the app never opens it directly | Bridge |
| 2.8 background LaunchAgent (`…/MacOS/VideoShadows --background-queue DB`) | The native executable forwards `--background-queue` / `--worker-task` to the embedded engine | App (`--engine` forwarding), Code (LaunchAgent path) |
| Accessibility names | `scripts/ax_audit.swift audit` reports every control named in the main, player and settings windows | App |

## Status

All rows have a native location. Rows marked **Code** or **Owner** were not exercised end to end in this session, so parity is **not fully verified**. The native app is what `scripts/install.sh` now builds; the Qt UI (`videoshadows/app.py`, `player.py`, `table.py`, `videoshadows-desktop`) is deprecated but kept, and `scripts/install.sh --qt` still builds it. Remove it only after the Owner rows are checked.
