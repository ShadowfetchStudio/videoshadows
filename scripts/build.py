"""Build the VideoShadows.app bundle (Apple silicon macOS) with PyInstaller.

    python scripts/build.py                                   # build/ and dist/ in the repo
    python scripts/build.py --build-dir /tmp/b --dist-dir /tmp/d  # keep every output outside the repo

The bundle is ad-hoc signed by PyInstaller. Use scripts/sign_macos.sh (or scripts/install.sh) to sign it
with an Apple Development identity.
"""

import argparse
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

from create_icon import create
from third_party import collect
from videoshadows import __version__

if sys.platform != "darwin" or platform.machine() != "arm64":
    raise SystemExit("Maintained desktop releases target Apple silicon macOS only.")

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description="Build VideoShadows.app")
parser.add_argument("--build-dir", type=Path, default=root / "build", help="Generated inputs and PyInstaller work")
parser.add_argument("--dist-dir", type=Path, default=root / "dist", help="Where VideoShadows.app is written")
args = parser.parse_args()
build_dir, dist_dir = args.build_dir.resolve(), args.dist_dir.resolve()
build_dir.mkdir(parents=True, exist_ok=True)
os.chdir(root)

create(root, build_dir)

commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
(build_dir / "build-info.json").write_text(
    json.dumps(
        {
            "version": __version__,
            "commit": commit,
            "architecture": platform.machine(),
            "python": platform.python_version(),
            "qt": importlib.metadata.version("PySide6-Essentials"),
            "dirty": bool(subprocess.check_output(["git", "status", "--porcelain"], text=True).strip()),
        },
        indent=2,
    )
)

collect(build_dir / "third-party-notices")
subprocess.run(
    [
        sys.executable,
        "-m",
        "PyInstaller",
        "--clean",
        "--noconfirm",
        "--workpath",
        str(build_dir / "pyinstaller"),
        "--distpath",
        str(dist_dir),
        "packaging/videoshadows.spec",
    ],
    check=True,
    env={**os.environ, "VIDEOSHADOWS_BUILD_DIR": str(build_dir)},
)
print(dist_dir / "VideoShadows.app")
