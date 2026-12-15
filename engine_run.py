#!/usr/bin/env python3
"""PyInstaller entry point for the engine embedded in the native app (no Qt)."""

import multiprocessing
import os
import sys
from pathlib import Path

if __name__ == "__main__":
    multiprocessing.freeze_support()

if getattr(sys, "frozen", False):
    bundled = Path(sys._MEIPASS) / "playwright" / "driver" / "package" / ".local-browsers"
    if bundled.is_dir():
        os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "0")
from videoshadows.enginehost import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
