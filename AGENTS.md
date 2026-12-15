# VideoShadows — agent guide

VideoShadows (previously VideoBot) is a native macOS app (SwiftUI, `macos/`) for discovering, queueing, downloading, clipping and transcribing media. The work is done by a Python 3.12 engine (yt-dlp, Playwright, FFmpeg, faster-whisper) that the app runs as a child process over a JSON-lines bridge (`docs/BRIDGE.md`); the same engine is the `videoshadows` CLI. The 2.x PySide6 UI is deprecated (see `docs/PARITY.md`). macOS 15+ on Apple silicon only. Workspace-wide rules in `/Volumes/NVME1TB/AI-Workspace/AGENTS.md` also apply.

Start every session by reading `.ai-learning/SESSION_HANDOFF.md`, then `.ai-learning/PROJECT_PROFILE.md` and `KNOWN_ISSUES.md`. Record what you learn in the matching `.ai-learning/` file before you finish.

## Setup
```sh
python3.12 -m venv .venv   # an existing .venv is already set up
.venv/bin/python -m pip install --require-hashes -r requirements-dev-lock.txt
.venv/bin/python -m pip install --no-deps --no-build-isolation -e .
```
FFmpeg/ffprobe must be on PATH (on the owner's Mac they live in `~/.local/bin`).

## Test and lint (run before every commit)
```sh
PLAYWRIGHT_BROWSERS_PATH=0 QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q
.venv/bin/ruff check videoshadows tests
.venv/bin/ruff format --check videoshadows tests run.py
```
`tests/conftest.py` gives every run a throwaway HOME and blocks the real `defaults` tool. Keep it that way.
```sh
swift test --package-path macos --scratch-path <scratch>/swiftbuild    # warnings are errors
```

## Build, sign, install
Native app (what ships):
```sh
scripts/build_native.sh --out <scratch>/test-app --build-dir <scratch>/build --bundle-id com.shadowfetchstudio.videoshadows.test   # for anything you launch
scripts/build_native.sh --out <scratch>/release --build-dir <scratch>/build     # real ID: build/sign/zip only, never launch
INSTALL_DIR=<scratch>/apps scripts/install.sh --app <scratch>/release/VideoShadows.app
```
Launch test builds only with a temp HOME, `VIDEOSHADOWS_HOME` and `VIDEOSHADOWS_SKIP_PREFERENCES_MIGRATION=1`. `scripts/ax_audit.swift` audits/drives the running app; `scripts/measure_launch.swift` measures launch, CPU and memory.

Deprecated Qt app:
```sh
PLAYWRIGHT_BROWSERS_PATH=0 .venv/bin/python scripts/build.py --build-dir <scratch>/build --dist-dir <scratch>/dist
scripts/sign_macos.sh <scratch>/dist/VideoShadows.app        # Apple Development (team MJ53Q33F9P) else ad hoc
.venv/bin/python scripts/package_smoke.py <scratch>/dist/VideoShadows.app   # run under a temp HOME
INSTALL_DIR=<scratch>/apps scripts/install.sh --app <scratch>/dist/VideoShadows.app
```
Put build output in a scratch folder, not the repo. The icon master is `packaging/icon/VideoShadows-1024.png`; regenerate the Qt icon with `python scripts/create_icon.py --assets`.

## Rules
- Never commit secrets, cookie files, signed URLs, queue databases or downloaded media. Keys go in `.env` (gitignored).
- Never read, change, move or delete the owner's data: `~/Library/Application Support/VideoBot` and `.../VideoShadows`, preference domains `com.shadowfetchstudio.videobot` / `com.shadowfetchstudio.videoshadows`, `~/Library/LaunchAgents`, the media library. Test with a temporary HOME and `VIDEOSHADOWS_HOME`; `defaults` ignores HOME, so also set `VIDEOSHADOWS_SKIP_PREFERENCES_MIGRATION=1` for any launch you make.
- Don't launch the GUI against the owner's real data.
- Don't install into /Applications, change the Dock, push, tag, release, change git remotes or publish without the owner's go-ahead.
- Check `git status` before editing; don't overwrite changes you didn't make. Commit in focused commits.
- Migration code must only ever copy. Any change to `videoshadows/migration.py` needs tests in `tests/test_migration.py`.
- Historical docs (old CHANGELOG entries, `docs/RELEASE-AUDIT*`, `docs/releases/`) keep the VideoBot name on purpose.
