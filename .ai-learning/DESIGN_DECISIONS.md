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
