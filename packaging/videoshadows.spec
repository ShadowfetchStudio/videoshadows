# PyInstaller bundles Python, Qt, yt-dlp and Playwright. FFmpeg remains an explicit
# external dependency so users can select an appropriate licensed build.
from PyInstaller.utils.hooks import collect_all, copy_metadata
from pathlib import Path
import os
root = Path(SPECPATH).parent
# scripts/build.py writes generated inputs (icon, build info, notices) here; default is the repo's build/.
build = Path(os.environ.get('VIDEOSHADOWS_BUILD_DIR', str(root/'build')))

datas=[(str(build/"build-info.json"), "."),(str(root/"videoshadows/assets"), "videoshadows/assets"),(str(build/"third-party-notices"), "THIRD-PARTY-NOTICES"), (str(root/"LICENSE"), ".")]; binaries=[]; hiddenimports=[]
for package in ('yt_dlp','yt_dlp_ejs','playwright','faster_whisper','ctranslate2'):
    d,b,h=collect_all(package); datas+=d; binaries+=b; hiddenimports+=h
for package in ('videoshadows','yt-dlp','yt-dlp-ejs','playwright','PySide6-Essentials','PySide6-Addons','shiboken6','faster-whisper','ctranslate2','av','tokenizers','huggingface-hub'):
    datas+=copy_metadata(package)
a=Analysis([str(root/'run.py')],pathex=[str(root)],binaries=binaries,datas=datas,hiddenimports=hiddenimports,
           excludes=['pytest','ruff','pip_audit','PyQt6','PyQt5','PySide2'],noarchive=False)
# Discovery uses headless Chromium only. Exclude the unused full Chrome app;
# rewriting its nested signed frameworks during collection breaks macOS bundles.
def needed(entry):
    return not any('/.local-browsers/chromium-' in str(value).replace('\\','/') for value in entry[:2])
a.binaries = [entry for entry in a.binaries if needed(entry)]
a.datas = [entry for entry in a.datas if needed(entry)]
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,[],exclude_binaries=True,name='VideoShadows',console=False)
coll=COLLECT(exe,a.binaries,a.datas,name='VideoShadows')
import json, sys
if sys.platform=='darwin':
    _version = json.loads((build/'build-info.json').read_text(encoding='utf-8'))['version']
    app=BUNDLE(coll,name='VideoShadows.app',icon=str(build/'VideoShadows.icns'),bundle_identifier='com.shadowfetchstudio.videoshadows',
               info_plist={'CFBundleName':'VideoShadows','CFBundleDisplayName':'VideoShadows','CFBundleShortVersionString':_version,'CFBundleVersion':_version,
                           'NSHighResolutionCapable':True,'LSApplicationCategoryType':'public.app-category.video',
                           'NSHumanReadableCopyright':'VideoShadows (previously VideoBot) by ShadowfetchStudio. MIT License.'})
