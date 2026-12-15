"""Build VideoShadows icons from the 1024x1024 master PNG.

Outputs (all generated, never hand-edited):
- ``<build>/VideoShadows.icns``: every macOS iconset size, via ``sips`` and ``iconutil``.
- ``videoshadows/assets/videoshadows.png`` (256 px): the Qt window/tray icon, only with ``--assets``.

Run ``python scripts/create_icon.py --assets`` after replacing the master PNG.
"""

import argparse
import shutil
import subprocess
from pathlib import Path

MASTER = Path("packaging/icon/VideoShadows-1024.png")
WINDOW_ICON = Path("videoshadows/assets/videoshadows.png")
WINDOW_ICON_SIZE = 256
ICONSET_SIZES = (16, 32, 128, 256, 512)


def _resize(source, size, target):
    subprocess.run(
        ["sips", "-s", "format", "png", "-z", str(size), str(size), str(source), "--out", str(target)],
        check=True,
        stdout=subprocess.DEVNULL,
    )


def create(root, build_dir=None):
    """Write ``VideoShadows.icns`` into ``build_dir`` (default ``<root>/build``) and return its path."""
    root = Path(root)
    master = root / MASTER
    if not master.is_file():
        raise SystemExit(f"Icon master is missing: {master}")
    build = Path(build_dir) if build_dir else root / "build"
    folder = build / "VideoShadows.iconset"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    for base in ICONSET_SIZES:
        for scale in (1, 2):
            size = base * scale
            name = f"icon_{base}x{base}{'@2x' if scale == 2 else ''}.png"
            if size == 1024:
                shutil.copyfile(master, folder / name)
            else:
                _resize(master, size, folder / name)
    icns = build / "VideoShadows.icns"
    subprocess.run(["iconutil", "-c", "icns", str(folder), "-o", str(icns)], check=True)
    return icns


def create_assets(root):
    """Regenerate the small PNG that the Qt app uses for its window and tray icon."""
    root = Path(root)
    target = root / WINDOW_ICON
    target.parent.mkdir(parents=True, exist_ok=True)
    _resize(root / MASTER, WINDOW_ICON_SIZE, target)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--build-dir", default=None, help="Folder for the iconset and .icns (default: build/)")
    parser.add_argument("--assets", action="store_true", help="Also regenerate the Qt window icon PNG")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    print(create(repo, args.build_dir))
    if args.assets:
        print(create_assets(repo))
