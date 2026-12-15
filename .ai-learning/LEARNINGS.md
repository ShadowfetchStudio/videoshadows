# Learnings

- Tests must run with a throwaway HOME: `tests/conftest.py` now sets `HOME` to a temp dir at import, so first-launch migration and `Store()` defaults never see the owner's real library. Keep that block first in conftest.
- Playwright browsers live inside the venv package (`.venv/.../playwright/driver/package/.local-browsers`); run tests and builds with `PLAYWRIGHT_BROWSERS_PATH=0`. There is no `~/Library/Caches/ms-playwright` on the owner's Mac.
- FFmpeg/ffprobe are in `~/.local/bin` (not Homebrew). `runtime.configure_tool_path()` adds `~/.local/bin` based on `HOME`, so when smoke-testing a bundle under a temp HOME, symlink `<tempHOME>/.local/bin` to the real one.
- Settings, profiles, theme and the last options live in the SQLite `settings` table, not QSettings. The only macOS preference keys VideoBot ever wrote were Cocoa open-panel state.
- `defaults export <missing-domain> -` exits 0 with an empty dict; treat "empty" as "absent".
- `shutil.copytree` recurses through the module-level name `copytree`; a monkeypatched wrapper must accept `*args` and only act on the top-level call.
- Copying an SQLite WAL database: copy `.sqlite3`, `-wal`, `-shm` byte-for-byte first, compare hashes, and only then open the COPY (opening it checkpoints the WAL into the copy). Never open the source.
- PyInstaller output is already ad-hoc signed; `codesign --force --deep --sign <id>` re-signs it with the Apple Development identity and passes `--verify --deep --strict` (see TEST_HISTORY for the 2.8.0 result).
- `git mv` stages the rename; a later `git rm` of a renamed file needs `-f`.
- `osacompile` produces an applet with `Assets.car` + `CFBundleIconName`; to use a custom `.icns`, replace `applet.icns`, delete `Assets.car` and the `CFBundleIconName` key, then re-sign ad hoc.
