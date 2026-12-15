"""One-time carry-over of a VideoBot library into VideoShadows.

VideoShadows was previously called VideoBot. On first launch, if the VideoShadows data folder does not
exist yet and the VideoBot one does, the old folder is COPIED (never moved or changed) into a hidden
temporary sibling, verified, then renamed into place. Only a verified copy is ever used. The old folder,
old preferences and any old launch agent are left exactly as they were.

What is carried over:
- The application-data folder: ``queue.sqlite3`` (queue, history, settings, saved profiles, watched
  sources, transcripts index), ``speech-models/`` and background-queue logs.
- macOS preferences (``com.shadowfetchstudio.videobot`` -> ``com.shadowfetchstudio.videoshadows``),
  copied with ``defaults export``/``defaults import`` only while the new domain is still empty.

Not carried over: regenerable caches (``~/Library/Caches``, ``~/Library/HTTPStorages``). VideoBot kept
no Keychain items.
"""

import hashlib
import json
import os
import plistlib
import shutil
import sqlite3
import subprocess
import sys
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .storage import explicit_home, platform_data_dir

LEGACY_NAME, NEW_NAME = "VideoBot", "VideoShadows"
LEGACY_DOMAIN, NEW_DOMAIN = "com.shadowfetchstudio.videobot", "com.shadowfetchstudio.videoshadows"
MARKER = "migrated-from-videobot.json"
SKIP_ENV = "VIDEOSHADOWS_SKIP_MIGRATION"
# defaults(1) talks to cfprefsd for the logged-in user and ignores $HOME, so a launch under a temporary
# HOME (tests, smoke runs) would still read/write the real preference domains. This switch prevents that.
SKIP_PREFERENCES_ENV = "VIDEOSHADOWS_SKIP_PREFERENCES_MIGRATION"
_default_runner = subprocess.run  # tests replace this with a guard; real launches use defaults(1)
SQLITE_SUFFIXES = (".sqlite3", ".sqlite", ".db")


class MigrationError(RuntimeError):
    """The VideoBot library could not be copied safely; nothing was changed."""


@dataclass
class MigrationResult:
    status: str  # migrated | not-needed | already-present | explicit-home | skipped | blocked | failed
    source: str = ""
    target: str = ""
    files: int = 0
    bytes: int = 0
    databases: list = field(default_factory=list)
    preferences: str = ""
    message: str = ""

    @property
    def ok(self):
        return self.status not in ("blocked", "failed")

    def as_dict(self):
        return asdict(self)


def _inventory(root: Path):
    """Relative path -> (kind, size) for everything under root, without following links."""
    items = {}
    for directory, dirs, files in os.walk(root, followlinks=False):
        base = Path(directory)
        for name in dirs + files:
            path = base / name
            info = path.lstat()
            rel = str(path.relative_to(root))
            if path.is_symlink():
                items[rel] = ("link", os.readlink(path))
            elif path.is_dir():
                items[rel] = ("dir", 0)
            else:
                items[rel] = ("file", info.st_size, info.st_mtime_ns)
    return items


def _sha256(path: Path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def _is_database(path: Path):
    return path.suffix in SQLITE_SUFFIXES and path.is_file() and not path.is_symlink()


def legacy_app_running():
    """True while a VideoBot app, CLI or background queue process is alive (it could be writing)."""
    import psutil

    me = os.getpid()
    for proc in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            if proc.info["pid"] == me:
                continue
            if proc.info["name"] == LEGACY_NAME:
                return True
            for arg in proc.info["cmdline"] or []:
                tail = os.path.basename(arg)
                if tail in ("videobot", "videobot-desktop") or arg in ("videobot.cli", "videobot.app"):
                    return True
                if "/VideoBot.app/Contents/MacOS/" in arg:
                    return True
        except (psutil.Error, OSError):
            continue
    return False


def migrate_data(source: Path, target: Path, *, legacy_running=None) -> MigrationResult:
    """Copy ``source`` to ``target`` when target is absent. Never modifies ``source``."""
    legacy_running = legacy_running or legacy_app_running
    source, target = Path(source), Path(target)
    result = MigrationResult("not-needed", str(source), str(target))
    if target.exists() or target.is_symlink():
        result.status = "already-present"
        return result
    if not source.is_dir() or source.is_symlink():
        return result
    if legacy_running():
        result.status = "blocked"
        result.message = (
            f"{LEGACY_NAME} is still running. Quit {LEGACY_NAME} (and its background queue) so its library "
            f"can be copied into {NEW_NAME} safely, then open {NEW_NAME} again."
        )
        return result
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.parent / f".{target.name}.migrating-{uuid.uuid4().hex[:8]}"
    try:
        before = _inventory(source)
        shutil.copytree(source, temporary, symlinks=True, copy_function=shutil.copy2)
        after = _inventory(source)
        if before != after:
            raise MigrationError(f"{LEGACY_NAME}'s library changed while it was being copied.")
        copied = _inventory(temporary)
        for rel, entry in before.items():
            got = copied.get(rel)
            if got is None or got[:2] != entry[:2]:
                raise MigrationError(f"Copy verification failed for {rel}.")
        if set(copied) != set(before):
            raise MigrationError("Copy verification failed: unexpected extra files.")
        files = [rel for rel, entry in before.items() if entry[0] == "file"]
        # Databases and their write-ahead logs must match byte for byte before SQLite touches the copy.
        for rel in files:
            if Path(rel).name.split("-")[0].endswith(SQLITE_SUFFIXES) or Path(rel).suffix in SQLITE_SUFFIXES:
                if _sha256(source / rel) != _sha256(temporary / rel):
                    raise MigrationError(f"Checksum mismatch for {rel}.")
        for rel in files:
            path = temporary / rel
            if not _is_database(path):
                continue
            db = sqlite3.connect(path)
            try:
                verdict = db.execute("PRAGMA integrity_check").fetchone()[0]
            finally:
                db.close()
            if verdict != "ok":
                raise MigrationError(f"SQLite integrity check failed for {rel}: {verdict}")
            result.databases.append(rel)
        result.files = len(files)
        result.bytes = sum(before[rel][1] for rel in files)
        (temporary / MARKER).write_text(
            json.dumps(
                {
                    "migrated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                    "source": str(source),
                    "files": result.files,
                    "bytes": result.bytes,
                    "databases": result.databases,
                    "note": f"Copied from {LEGACY_NAME}; the original folder was left unchanged.",
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        if os.name != "nt":
            temporary.chmod(0o700)
        if target.exists():
            raise FileExistsError(target)
        os.rename(temporary, target)
    except FileExistsError:
        shutil.rmtree(temporary, ignore_errors=True)
        result.status = "already-present"
        return result
    except Exception as exc:
        shutil.rmtree(temporary, ignore_errors=True)
        result.status = "failed"
        result.message = f"Could not copy the {LEGACY_NAME} library ({exc}). {LEGACY_NAME}'s files were not changed."
        return result
    result.status = "migrated"
    result.message = (
        f"Copied the {LEGACY_NAME} library ({result.files} files) into {NEW_NAME}. "
        f"The original {LEGACY_NAME} folder was left unchanged."
    )
    return result


def _defaults_export(domain, runner):
    completed = runner(["defaults", "export", domain, "-"], capture_output=True)
    if completed.returncode:
        return None
    try:
        return plistlib.loads(completed.stdout)
    except Exception:
        return None


def migrate_preferences(old=LEGACY_DOMAIN, new=NEW_DOMAIN, *, runner=None) -> str:
    """Copy macOS preferences once, only while the new domain is empty. Returns a short status."""
    runner = runner or _default_runner
    old_values = _defaults_export(old, runner)
    if not old_values:
        return "not-needed"
    current = _defaults_export(new, runner)
    if current is None:
        return "failed"
    if current:
        return "already-present"
    payload = plistlib.dumps(old_values, fmt=plistlib.FMT_XML)
    if runner(["defaults", "import", new, "-"], input=payload, capture_output=True).returncode:
        return "failed"
    copied = _defaults_export(new, runner) or {}
    return "migrated" if all(copied.get(k) == v for k, v in old_values.items()) else "failed"


def migrate_on_launch(*, runner=None, legacy_running=None) -> MigrationResult:
    """Run before the first Store() of a launch that uses the default data folder."""
    target = platform_data_dir(NEW_NAME)
    if os.environ.get(SKIP_ENV):
        return MigrationResult("skipped", "", str(target), message=f"{SKIP_ENV} is set.")
    if explicit_home() is not None:
        return MigrationResult("explicit-home", "", str(explicit_home()))
    result = migrate_data(platform_data_dir(LEGACY_NAME), target, legacy_running=legacy_running)
    # Preferences are handled on the first launch only (before the VideoShadows data folder exists).
    if (
        result.status in ("migrated", "not-needed")
        and sys.platform == "darwin"
        and not os.environ.get(SKIP_PREFERENCES_ENV)
    ):
        try:
            result.preferences = migrate_preferences(runner=runner)
        except Exception as exc:  # Preferences are cosmetic (window/panel state); never block launch.
            result.preferences = f"failed: {exc}"
    return result
