# Development and packaging — Apple silicon macOS

> **Platform policy:** Linux and Windows versions will no longer be updated going forward (macOS Apple silicon only).

```sh
python -m pip install --require-hashes -r requirements-dev-lock.txt
python -m pip install --no-deps --no-build-isolation -e .
python -m playwright install chromium
ruff check videoshadows tests
ruff format --check videoshadows tests run.py
PLAYWRIGHT_BROWSERS_PATH=0 QT_QPA_PLATFORM=offscreen python -m pytest -q
python -m build
```

Use Python 3.12 on an Apple silicon Mac. The test suite runs with a throwaway `HOME` (see `tests/conftest.py`), so it never reads or writes your real VideoShadows or VideoBot library. Tests generate local video with FFmpeg and use local HTTP fixtures; install ffmpeg/ffprobe before running them. Browser fixtures require Playwright Chromium. No private accounts are needed.

## Native app (3.0)

Needs Xcode 16 or later (Swift 6) as well as the Python environment above.

```sh
# Swift tests (bridge client with a fake engine, crash/restart, app model, offscreen rendering)
swift test --package-path macos --scratch-path <scratch>/swiftbuild

# Engine + app, signed (Apple Development identity if present, else ad hoc). --out must be outside the repo.
scripts/build_native.sh --out <scratch>/release --build-dir <scratch>/build
#   --bundle-id com.shadowfetchstudio.videoshadows.test   use a test identity for any build you launch
#   --reuse-engine                                       skip PyInstaller when only Swift changed
#   --no-sign                                            leave signing to a later step

# Install with a staged copy and a verified swap (refuses a running copy unless --force)
INSTALL_DIR=<scratch>/apps scripts/install.sh --app <scratch>/release/VideoShadows.app
```

For a development run against the source engine, set `VIDEOSHADOWS_ENGINE_PYTHON=$PWD/.venv/bin/python` (runs `-m videoshadows.bridge`) or `VIDEOSHADOWS_ENGINE=/path/to/videoshadows-engine` before launching the app. Launch only test bundle IDs, under a temporary `HOME` with `VIDEOSHADOWS_HOME` and `VIDEOSHADOWS_SKIP_PREFERENCES_MIGRATION=1`: preferences ignore `HOME`, so a launch with the real bundle ID writes to the real preference domain.

Tools for checking a running build: `scripts/ax_audit.swift` (accessibility tree, unnamed-control audit, pressing buttons by name) and `scripts/measure_launch.swift` (time to first window, idle CPU and memory of the app and its engine).

## Dependencies

`pyproject.toml` declares supported ranges. `requirements-lock.txt` records a universal resolved production environment with hashes. Install it with `python -m pip install --require-hashes -r requirements-lock.txt`, then `python -m pip install --no-deps -e .`. `requirements-dev-lock.txt` locks the build/test tools too. Package CI installs it with `--require-hashes`, then installs the project with `--no-deps --no-build-isolation`. This pins Python dependencies; OS tools and runners can still change, so it is not a claim of byte-for-byte reproducible binaries. Source CI runs the same locked dependencies as package CI. GitHub Actions are pinned to reviewed commit hashes; update the version comments and hashes together, then rerun source and packaged acceptance. Update yt-dlp intentionally and rerun fixtures: source sites change independently of VideoShadows. Do not suppress dependency audit failures without documenting a specific reviewed exception.

## Desktop packages

```sh
# Optional: bundle the browser instead of downloading it after installation.
PLAYWRIGHT_BROWSERS_PATH=0 python -m playwright install --only-shell chromium
python scripts/build.py                                   # build/ and dist/ in the repo
python scripts/build.py --build-dir /tmp/vs/build --dist-dir /tmp/vs/dist   # or anywhere else
python scripts/package_smoke.py /tmp/vs/dist/VideoShadows.app             # packaged self-test
scripts/sign_macos.sh /tmp/vs/dist/VideoShadows.app       # Apple Development identity, else ad hoc
```

The app icon is generated from `packaging/icon/VideoShadows-1024.png` (the Shadow-family master). `scripts/create_icon.py` builds every `.icns` size with `sips`/`iconutil` during the build; run `python scripts/create_icon.py --assets` after replacing the master to refresh the Qt window icon `videoshadows/assets/videoshadows.png`.

### Installing a local build

`scripts/install.sh` builds a Release bundle (or takes `--app PATH`), signs it with `scripts/sign_macos.sh`, copies it to a hidden staging folder next to the destination, verifies the signature, then swaps it into `${INSTALL_DIR:-/Applications}/VideoShadows.app`. The previous copy is kept as `VideoShadows.app.previous` until the new one verifies, and restored if it does not. It refuses to replace a running copy unless `--force` is given. It writes only the app bundle: no user data, preferences or Dock items. Try it with `INSTALL_DIR=/some/scratch/folder` first.

The PyInstaller build bundles Python, Qt/PySide6 Essentials, yt-dlp, EJS and Playwright. It collects installed production dependency license/notice files under `THIRD-PARTY-NOTICES`, with a version and upstream-link index. Qt libraries remain separate shared libraries in the directory-style bundle. Bundled headless Chromium requires the install command above. FFmpeg/ffprobe and a JS runtime remain explicit system dependencies. The Diagnostics action shows what is available. Distribution must include applicable third-party license notices; the repository's MIT license does not replace dependency licenses.

The Desktop packages workflow builds only an Apple silicon macOS disk image with SHA-256 checksums; Linux and Windows versions will no longer be updated going forward. The app is ad-hoc signed and is not Apple notarized. Workflow artifacts are build outputs; they are not automatically advertised as a published release. Verify the release audit before publishing.

`VideoShadows.app` in the repository (formerly `VideoBot.app`) is the AppleScript source launcher; it runs `run.py` from the checkout and logs to `~/Library/Logs/VideoShadows.log`. New generated bundles live only under `dist/`; do not replace the tracked launcher with a large generated build.

## Qt binding and licensing

The maintained release uses PySide6 Essentials and Addons (Qt for Python), with LGPL-available Qt modules, in place of the original GPL/commercial PyQt binding. The project source retains its existing MIT license; dependency licenses remain applicable. See the [Qt for Python license documentation](https://doc.qt.io/qtforpython-6/licenses.html) and [PyQt licensing](https://www.riverbankcomputing.com/software/pyqt/intro). Do not remove bundled notices or prevent users from replacing compatible shared Qt libraries. The build does not bundle a system FFmpeg build.

## Library feature tests

`tests/test_media_tools.py` covers real clip encoding, rendered player frames, persisted markers, relink ambiguity/corruption/revision rejection, cancellation, transcript replacement/search/backup, and actual PyAV audio decoding without a model download. `scripts/package_smoke.py` additionally loads the tiny model and transcribes macOS-generated spoken audio inside the frozen executable and checks expected words, exercising the bundled native speech stack and VAD. This package check requires network access for model weights. This short recognition check is not a general accuracy benchmark.

`multiprocessing.freeze_support()` must run before Qt imports in `run.py`: model-download libraries can create a multiprocessing resource tracker which otherwise reopens the desktop app in frozen builds. Production and dev locks must both be regenerated after dependency changes.

Keep native speech libraries in worker processes rather than importing PyAV beside Qt's multimedia backend in UI tests. Decoder compatibility is exercised in a subprocess, matching production isolation. The optional Metal test requires `whisper-cli` and `VIDEOSHADOWS_METAL_MODEL` pointing to a local GGML model; without those weights CI skips that one test.

## Release procedure

Commit a clean source tree, run locked tests and dependency audit, then build. `build/build-info.json` records the commit, architecture, runtime versions and dirty state inside the app. Run `python scripts/package_smoke.py`, verify the ad-hoc signature and arm64 executable, build the DMG, compute SHA-256, then publish a matching version tag and accurate release notes. Source CI, packaged workflow artifacts and public GitHub releases are distinct states. Native walkthroughs still matter: see [known accessibility limits](MAC-2.3.md).

The packaging job sets `PLAYWRIGHT_BROWSERS_PATH=0` for both installation and tests so the same bundled Chromium is found in a clean runner. A manual Desktop packages run accepts `source_ref` to validate an existing release tag using the current workflow without moving the tag. Its embedded build metadata must identify the requested source commit.
