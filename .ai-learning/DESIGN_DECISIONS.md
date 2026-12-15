# Design decisions

1. **Copy, never move (2.8.0).** The VideoBot folder, its preferences and its LaunchAgent plist are never modified. The copy goes to a hidden sibling and is renamed into place only after verification, so a crash leaves either nothing or a complete library.
2. **Fail closed on migration problems.** If VideoBot is running or the copy cannot be verified, the desktop app shows the reason and quits; the CLI exits 2. Starting anyway would create an empty VideoShadows folder and the copy would never be retried.
3. **First launch only.** Migration runs when the VideoShadows data folder does not exist. Preferences are copied only while `com.shadowfetchstudio.videoshadows` is empty. `VIDEOSHADOWS_HOME`, `VIDEOBOT_HOME` and `VIDEOSHADOWS_SKIP_MIGRATION=1` disable it.
4. **Library folders stay compatible.** New bundles are `VideoShadows-<job>` and partials `.videoshadows-staging`, but legacy `VideoBot-<job>` bundles are recovered and `.videobot-staging` partials resumed/cleaned. Stored output paths in the database are absolute, so old bundles need no rewrite.
5. **Old background agent:** detect `com.shadowfetchstudio.videobot.queue`; offer `launchctl bootout` + `launchctl disable` (reversible with `launchctl enable`), never delete the plist; refuse to install the new agent while the old one is loaded (prevents two runners on two copies of one queue).
6. **Caches are not migrated** (`~/Library/Caches`, `HTTPStorages`): regenerable.
7. **Icon:** single 1024 px master in `packaging/icon/`; everything else is generated (`.icns` at build time, 256 px window icon committed under `videoshadows/assets/`).
8. **Signing:** Apple Development identity of team MJ53Q33F9P when present, otherwise ad hoc; no hardened runtime (not notarized, embedded Python loads native extensions).
9. **Installer:** staged copy in the destination folder (same volume) + rename swap, `.previous` kept until the new bundle verifies; refuses to replace a running copy without `--force`.

## 3.0.0 — native app

10. **Keep the Python engine, replace only the UI.** The engine (yt-dlp, Playwright, FFmpeg, faster-whisper) is the product's value and is well tested; rewriting it in Swift would lose that. The app talks to it over a versioned JSON-lines protocol on stdin/stdout (no sockets, no shell, no ports), documented in `docs/BRIDGE.md`.
11. **The engine owns all data.** The app never opens SQLite. Candidates stay engine-side behind opaque `ref`s, so the app never round-trips URLs it could alter; cookies/auth are passed per call and never stored or echoed in events.
12. **Supervised child, no orphans.** Restart with backoff; parent-PID watchdog in engine and workers; graceful stop on quit with escalating signals. 2.8 LaunchAgents keep working because the app executable forwards `--background-queue`/`--worker-task`.
13. **Qt kept, deprecated.** Parity is not fully verified (see `docs/PARITY.md`), so the Qt UI stays in the tree and `install.sh --qt` still builds it.
14. **Hardened runtime, inside-out signing**, entitlements only on the engine executables (Python/Chromium need JIT + unsigned executable memory; bundled dylibs need library validation off). The app binary has none.
15. **Test identity for every launch.** Builds that are launched use `com.shadowfetchstudio.videoshadows.test` and a temporary HOME, because preferences ignore HOME.

## UI audit checklist (3.0.0): gap → fix → verified how

| Gap (Qt 2.8 or first native build) | Fix | Verified |
|---|---|---|
| Custom-drawn Qt chrome, fixed palette, forced themes | SwiftUI NavigationSplitView/Table/inspector, semantic colours only; Appearance defaults to Match System | Real-window light/dark screenshots |
| Liquid Glass | Only behind `if #available(macOS 26, *)` (`GlassBackground`), material fallback | Compiles with warnings-as-errors; visible on macOS 27 |
| Status shown by colour only | Symbol + words for every state (`StatusLabel`) | Screenshots, AX names |
| Empty views were blank | `ContentUnavailableView` for empty queue/library/results/selection | Screenshots (Clips, inspector) |
| Destructive actions without confirmation | Remove and Clean Up Partials use confirmation dialogs; remove is undoable | Code only (remove/undo not exercised in this session) |
| Unnamed controls | Accessibility labels on icon buttons, checkboxes, thumbnails | `ax_audit.swift audit`: 0 unnamed in main (48 controls), player and settings windows; the Discover "Save" column header was the last one fixed |
| Selection leaked across sections ("2 Items Selected" with one row visible) | `selection` didSet clears `selectedJobs` | Swift regression test + real app screenshot |
| Watched-source field collapsed to 1 character; footers right-aligned | Hidden-label field in a VStack; `.formFooter()` | Real-window screenshot |
| Player controls crowded | Timeline + timecode row, transport + marks row | Real-window screenshot |
| Long work blocking the UI | Every engine call is async on the `EngineClient` actor; no synchronous IO on the main actor | Code review; UI stayed responsive during downloads/inspect in fixture runs |
| Reduce Motion | Notice/activity animations check `accessibilityReduceMotion` | Code only |
| Keyboard | Full menu bar with shortcuts; player keys handled by the window, not while typing | Menu shortcuts ⌘2–⌘5, ⌘, sent as events; player keys NOT verified with a real keyboard |
