# The Python engine embedded in the native app (VideoShadows.app/Contents/Resources/engine).
# Same engine as the Qt app, without Qt: yt-dlp, Playwright (headless Chromium), faster-whisper.
# Built by scripts/build_native.sh; FFmpeg stays an external dependency.
from PyInstaller.utils.hooks import collect_all, copy_metadata
from pathlib import Path
import os
root = Path(SPECPATH).parent
build = Path(os.environ['VIDEOSHADOWS_BUILD_DIR'])

datas = [(str(build/"build-info.json"), "."), (str(build/"third-party-notices"), "THIRD-PARTY-NOTICES"), (str(root/"LICENSE"), ".")]
binaries = []
hiddenimports = ['videoshadows.bridge', 'videoshadows.cli', 'videoshadows.background', 'videoshadows.migration']
for package in ('yt_dlp', 'yt_dlp_ejs', 'playwright', 'faster_whisper', 'ctranslate2'):
    d, b, h = collect_all(package); datas += d; binaries += b; hiddenimports += h
for package in ('videoshadows', 'yt-dlp', 'yt-dlp-ejs', 'playwright', 'faster-whisper', 'ctranslate2', 'av', 'tokenizers', 'huggingface-hub'):
    datas += copy_metadata(package)
a = Analysis([str(root/'engine_run.py')], pathex=[str(root)], binaries=binaries, datas=datas, hiddenimports=hiddenimports,
             excludes=['pytest', 'ruff', 'pip_audit', 'PySide6', 'shiboken6', 'PyQt6', 'PyQt5', 'PySide2', 'tkinter',
                       'videoshadows.app', 'videoshadows.player', 'videoshadows.table', 'videoshadows.worker'],
             noarchive=False)
# Discovery uses headless Chromium only; drop the full Chrome app (its nested signed frameworks break bundles).
def needed(entry):
    return not any('/.local-browsers/chromium-' in str(value).replace('\\', '/') for value in entry[:2])
a.binaries = [entry for entry in a.binaries if needed(entry)]
a.datas = [entry for entry in a.datas if needed(entry)]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='videoshadows-engine', console=True, codesign_identity=None)
coll = COLLECT(exe, a.binaries, a.datas, name='engine')
