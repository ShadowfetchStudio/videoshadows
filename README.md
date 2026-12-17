# VideoShadows

**3.0.0 build 56** · [Round 13 comparison and tests](.ai-learning/CRUCIBLE_2026-12-17_R13.md). Certification remains blocked. Existing downloads are unchanged.

**Find videos, choose what to keep, and build a library you can trust.**

VideoShadows is a native Mac app for saving media you are allowed to keep. Paste a link, pick what you want, and VideoShadows downloads it into a tidy library with the source, checksums and rights notes beside every file. Mark a range to export a clip, or transcribe speech on your Mac and search everything that was said.

It is part of the ShadowfetchStudio "Shadow" family (StreamShadows, ClipShadows, VoiceShadows, SnapShadows, WireShadows). VideoShadows was previously called VideoBot; see [Coming from VideoBot](#coming-from-videobot). Free and open source under the MIT license.

> **Requires macOS 15 or later on Apple silicon.** FFmpeg must be installed (see [First launch](#first-launch)).

![VideoShadows queue with a download in progress](docs/images/desktop.png)

## Features

- **Discover** — paste video, playlist, channel or web-page addresses (or drop links on the window). VideoShadows lists what it finds with title, length, formats and creator, so you choose before anything downloads.
- **Queue** — every item shows its state with a symbol and words, a progress bar with speed and time left, tries, priority and schedule. Retry, reorder, schedule a start time, change download settings, or remove (with Undo). Downloads that are interrupted resume where they stopped. After a crash the queue appears at once; a download that had already finished is checked in the background and then shown as completed.
- **Library** — each download is a folder with the media, `manifest.json` (source, retrieval time, rights notes) and SHA-256 checksums. Verify checksums any time, show items in Finder, export a CSV/JSON list or a portable collection, and relink items you moved. Relinking a moved download now skips unrelated manifests with malformed job IDs. Valid downloads can still be matched and verified.
- **Clips** — open any item in the player, press I and O to mark a range, and ⌘E exports it as a new clip with its own checksum and a link back to the original. Save named excerpts and export them together.
- **Transcripts** — transcribe on your Mac (faster-whisper on the CPU, or whisper.cpp on Apple Metal). Nothing is uploaded. Click a line to jump there, correct mistakes (the original is kept), and search every transcript from the sidebar.
- **Projects and tags** — organise downloads and browse them from the sidebar.
- **Background queue** — optionally keep downloading scheduled items and check up to 25 watched channels or playlists while the app is closed.
- **Private by default** — browser sign-in for a download lasts only until you quit and is never saved, logged or exported. Exports and support reports shorten web addresses and remove sign-in details.
- **Command line** — the `videoshadows` command uses the same engine and library.

## Keyboard shortcuts

| Action | Shortcut |
|---|---|
| Type or paste an address | ⌘L |
| New download | ⌘N |
| Import addresses from a text file | ⌘O |
| Inspect addresses | ⌘↩ |
| Quick Download (inspect, queue and download) | ⇧⌘↩ |
| Download the checked results | ⇧⌘D |
| Paste addresses | ⇧⌘V |
| Discover / Queue / Library / Clips / Transcripts | ⌘1 … ⌘5 |
| Search | ⌘F |
| Search transcripts | ⇧⌘F |
| Start or pause the queue | ⌘R |
| Retry selected | ⇧⌘R |
| Stop everything | ⌘. |
| Move selected up / down | ⌥⌘↑ / ⌥⌘↓ |
| Schedule selected | ⌥⌘T |
| Remove selected (asks first) | ⌘⌫ or Delete |
| Undo / Redo | ⌘Z / ⇧⌘Z |
| Open the selected item | ⌘↓ or Return / double-click |
| Show in Finder | ⌥⌘R |
| Export library list | ⇧⌘E |
| Show or hide the inspector | ⌥⌘I |
| Show or hide the activity log | ⇧⌘Y |
| Settings | ⌘, |

In the player window:

| Action | Shortcut |
|---|---|
| Play / pause | Space |
| Play backward / stop / play forward (repeat to go faster) | J / K / L |
| Mark In / Mark Out | I / O |
| Back / forward 5 seconds (one frame with ⇧) | ← / → |
| Export the marked clip | ⌘E |
| Save the marked range as a named excerpt | ⌘S |
| Show or hide the transcript | ⇧⌘T |

## First launch

1. Open VideoShadows. A short welcome checks for FFmpeg.
2. If FFmpeg is missing, run `brew install ffmpeg` in Terminal (or put `ffmpeg` and `ffprobe` in a folder and choose it in **Settings › Tools**), then click **Check Again**.
3. Paste a link into the address field (⌘L) and press Return. Pick what to keep and click **Download Selected**. Your files go to `~/Downloads/VideoShadows` unless you choose another folder in **Settings › Downloads**.

Some sites need a JavaScript runtime to be read correctly; install [Deno](https://docs.deno.com/runtime/getting_started/installation/) or Node.js if **Settings › Tools** says it is missing. To download something you can only watch when signed in, choose your browser in **Settings › Privacy** (for this session only).

## Coming from VideoBot

On first launch VideoShadows looks for VideoBot's data in `~/Library/Application Support/VideoBot`. If `~/Library/Application Support/VideoShadows` does not exist yet, it **copies** the VideoBot folder (queue, history, settings, presets, transcript index, speech models), checks the copy (file count and sizes, database checksums, SQLite `integrity_check`) and only then uses it. VideoBot's folder is never moved, changed or deleted. Preferences are copied from `com.shadowfetchstudio.videobot` the same way.

- Quit VideoBot first. If it is running, VideoShadows says so and does not open an empty library.
- Existing `VideoBot-<job-id>` folders and partial downloads keep working. New downloads are saved as `VideoShadows-<job-id>`.
- If VideoBot's background queue is on, **Settings › Background Queue** offers to turn it off (its file is kept). Only one background queue runs at a time.
- `VIDEOSHADOWS_SKIP_MIGRATION=1` skips the copy; `VIDEOSHADOWS_HOME` chooses another data folder.
- Once you are happy, you can delete VideoBot and its folder yourself; VideoShadows never does.

## Build and install from source

You need Xcode 16 or later (Swift 6), Python 3.12 and an Apple silicon Mac.

```sh
git clone https://github.com/ShadowfetchStudio/videoshadows.git
cd videoshadows
python3.12 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements-dev-lock.txt
.venv/bin/python -m pip install --no-deps --no-build-isolation -e .
PLAYWRIGHT_BROWSERS_PATH=0 .venv/bin/python -m playwright install chromium

# Build, sign and install into /Applications (keeps the old copy until the new one is verified):
scripts/install.sh
# Or build only, into any folder outside the repository:
scripts/build_native.sh --out ~/Builds/VideoShadows
```

`scripts/build_native.sh` builds the engine (PyInstaller, no Qt), the SwiftUI app (`macos/`, release, warnings are errors), assembles `VideoShadows.app` with the engine in `Contents/Resources/engine`, and signs it inside-out with the hardened runtime: with your Apple Development certificate if you have one, otherwise ad hoc. `scripts/install.sh` refuses to replace a running copy unless you pass `--force`, and never touches your library or preferences. Set `INSTALL_DIR` to install somewhere else.

Tests:

```sh
.venv/bin/python -m pytest -q            # engine, bridge and migration
(cd macos && swift test)                 # Swift client, crash recovery, app model, rendering
.venv/bin/ruff check videoshadows tests
```

More in [development and packaging](docs/DEVELOPMENT.md), [architecture](docs/ARCHITECTURE.md), [the engine bridge](docs/BRIDGE.md) and [Qt → native parity](docs/PARITY.md).

The 2.x Qt window (`videoshadows-desktop`, `scripts/install.sh --qt`) is deprecated and will be removed once every item in the parity list has been checked.

## Command line

```sh
videoshadows doctor
videoshadows inspect "https://example.com/videos"
videoshadows add "https://example.com/video.mp4" --destination "/path/to/library" --quality 1080 --container mp4
videoshadows list
videoshadows run
videoshadows clip JOB_ID 12.5 22.5 "/media/clips"
videoshadows transcribe JOB_ID --model tiny --allow-download
videoshadows search-transcripts "golden telescope"
videoshadows pipeline "https://example.com/video.mp4" --profile "Editing H.264" --project "edit-stack" --json
```

The installed app includes the same tool: `/Applications/VideoShadows.app/Contents/MacOS/VideoShadows --engine <command>`. Use `--db /path/to/queue.sqlite3` for another queue.

## Outputs and limits

- Each finished item is published as `VideoShadows-<job-id>/` under your download folder with the media, requested subtitles/thumbnails and `manifest.json`. Changes that affect the file create a new version (`-r1`) beside the old one. Unfinished work stays in a hidden `.videoshadows-staging/` folder and never appears as finished.
- A quality ceiling never silently downloads something larger. MP4/WebM conversion can fail for some codecs; use Original or the H.264 editing option.
- Removing an item hides it from the list; it never deletes media. Partial downloads are only deleted when you confirm Clean Up Partial Downloads.
- Rights notes default to "Unknown — verify rights before reuse." Sign-in through browser cookies does not bypass account restrictions or DRM.
- Scheduled starts need the app open, or the background queue (which needs the app in Applications). The Mac is not woken for them.
- Builds are signed for development and are not notarized; Gatekeeper on other Macs will ask before opening them.

See [troubleshooting](docs/TROUBLESHOOTING.md), the [changelog](CHANGELOG.md) and [security](SECURITY.md).

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md). Test fixtures must be local or generated and must not contain cookies or signed URLs. Downloader changes need failure-path tests, not only a successful transfer.

[Support ShadowfetchStudio](https://www.buymeacoffee.com/shadowfetcu) · [Report a bug](https://github.com/ShadowfetchStudio/videoshadows/issues)

## Continuous quality review

[Testing history and next experiments](.ai-learning/LEARNING_LOOP.md) · [Round 12 findings](.ai-learning/CRUCIBLE_2026-12-17_R12.md). Run `python3 -B .ai-learning/loop.py` to review open risks before contributing.
