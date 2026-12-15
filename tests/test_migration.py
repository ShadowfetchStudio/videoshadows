"""VideoBot -> VideoShadows data continuity. Everything runs in temp dirs / a temp HOME (see conftest)."""

import hashlib
import json
import os
import plistlib
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from videoshadows import background, migration
from videoshadows.models import Candidate, Options
from videoshadows.storage import Store, data_dir


def snapshot(root: Path):
    """Path -> (sha256, size, mtime_ns) for every file, to prove the VideoBot folder is untouched."""
    out = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            stat = path.stat()
            out[str(path.relative_to(root))] = (
                hashlib.sha256(path.read_bytes()).hexdigest(),
                stat.st_size,
                stat.st_mtime_ns,
            )
    return out


def make_videobot_library(folder: Path, *, jobs=3):
    folder.mkdir(parents=True)
    store = Store(folder / "queue.sqlite3")
    for index in range(jobs):
        store.add(
            Candidate(f"https://example.com/video-{index}.mp4", title=f"Video {index}"),
            Options(destination=str(folder.parent / "media")),
        )
    store.set_setting("profiles", {"Mine": Options().public_dict()})
    store.set_setting("theme", "Dark")
    store.close()
    (folder / "speech-models").mkdir()
    (folder / "speech-models" / "model.bin").write_bytes(os.urandom(4096))
    (folder / "background.log").write_text("old log\n")
    return folder


def never_running():
    return False


class FakeDefaults:
    """In-memory stand-in for /usr/bin/defaults so tests never touch real preference domains."""

    def __init__(self, domains=None):
        self.domains = {k: dict(v) for k, v in (domains or {}).items()}
        self.calls = []

    def __call__(self, cmd, input=None, capture_output=False, **kw):
        self.calls.append(cmd)
        assert cmd[0] == "defaults" and cmd[3] == "-"
        verb, domain = cmd[1], cmd[2]
        if verb == "export":
            return SimpleNamespace(returncode=0, stdout=plistlib.dumps(self.domains.get(domain, {})), stderr=b"")
        if verb == "import":
            self.domains[domain] = plistlib.loads(input)
            return SimpleNamespace(returncode=0, stdout=b"", stderr=b"")
        raise AssertionError(cmd)


def test_copy_verifies_and_leaves_videobot_untouched(tmp_path):
    old = make_videobot_library(tmp_path / "VideoBot")
    before = snapshot(old)
    new = tmp_path / "VideoShadows"

    result = migration.migrate_data(old, new, legacy_running=never_running)

    assert result.status == "migrated" and result.ok
    assert snapshot(old) == before, "the VideoBot folder must not change"
    assert result.files == len(before) and result.bytes == sum(v[1] for v in before.values())
    assert result.databases == ["queue.sqlite3"]
    assert (new / "speech-models/model.bin").read_bytes() == (old / "speech-models/model.bin").read_bytes()
    marker = json.loads((new / migration.MARKER).read_text())
    assert marker["source"] == str(old) and marker["files"] == result.files
    assert oct(new.stat().st_mode & 0o777) == oct(0o700)
    assert not [p for p in tmp_path.iterdir() if ".migrating-" in p.name]
    store = Store(new / "queue.sqlite3")
    assert len(store.rows()) == 3
    assert store.setting("theme") == "Dark" and "Mine" in store.setting("profiles")
    store.close()


def test_uncheckpointed_wal_is_carried_over(tmp_path):
    live = tmp_path / "live"
    live.mkdir()
    db = sqlite3.connect(live / "queue.sqlite3")
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA wal_autocheckpoint=0")
    db.execute("CREATE TABLE t (v TEXT)")
    db.executemany("INSERT INTO t VALUES (?)", [("row",)] * 50)
    db.commit()
    # Snapshot the files as a crashed VideoBot would have left them: data still in -wal.
    old = tmp_path / "VideoBot"
    shutil.copytree(live, old)
    db.close()
    assert (old / "queue.sqlite3-wal").stat().st_size > 0
    before = snapshot(old)

    result = migration.migrate_data(old, tmp_path / "VideoShadows", legacy_running=never_running)

    assert result.status == "migrated"
    assert snapshot(old) == before
    copy = sqlite3.connect(tmp_path / "VideoShadows/queue.sqlite3")
    assert copy.execute("SELECT count(*) FROM t").fetchone()[0] == 50
    copy.close()


def test_existing_videoshadows_folder_is_never_overwritten(tmp_path):
    old = make_videobot_library(tmp_path / "VideoBot")
    new = tmp_path / "VideoShadows"
    new.mkdir()
    (new / "queue.sqlite3").write_bytes(b"")
    result = migration.migrate_data(old, new, legacy_running=never_running)
    assert result.status == "already-present"
    assert sorted(p.name for p in new.iterdir()) == ["queue.sqlite3"]


def test_nothing_to_migrate(tmp_path):
    result = migration.migrate_data(tmp_path / "VideoBot", tmp_path / "VideoShadows", legacy_running=never_running)
    assert result.status == "not-needed" and result.ok
    assert not (tmp_path / "VideoShadows").exists()


def test_running_videobot_blocks_without_creating_anything(tmp_path):
    old = make_videobot_library(tmp_path / "VideoBot")
    result = migration.migrate_data(old, tmp_path / "VideoShadows", legacy_running=lambda: True)
    assert result.status == "blocked" and not result.ok and "Quit VideoBot" in result.message
    assert sorted(p.name for p in tmp_path.iterdir()) == ["VideoBot"]


def test_corrupt_database_fails_safely(tmp_path):
    old = make_videobot_library(tmp_path / "VideoBot")
    raw = bytearray((old / "queue.sqlite3").read_bytes())
    raw[4096:8192] = b"\xff" * 4096  # trash a b-tree page, keep the header valid
    (old / "queue.sqlite3").write_bytes(bytes(raw))
    before = snapshot(old)
    result = migration.migrate_data(old, tmp_path / "VideoShadows", legacy_running=never_running)
    assert result.status == "failed" and not result.ok
    assert "were not changed" in result.message
    assert snapshot(old) == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["VideoBot"], "no partial copy is left behind"


def test_source_changing_during_copy_fails(tmp_path, monkeypatch):
    old = make_videobot_library(tmp_path / "VideoBot")
    real_copytree = shutil.copytree

    def copy_then_write(src, dst, *args, **kw):
        out = real_copytree(src, dst, *args, **kw)
        if Path(src) == old:  # copytree recurses through this patched name for subfolders
            (old / "background.log").write_text("old log\nnew line written by VideoBot\n")
        return out

    monkeypatch.setattr(migration.shutil, "copytree", copy_then_write)
    result = migration.migrate_data(old, tmp_path / "VideoShadows", legacy_running=never_running)
    assert result.status == "failed" and "changed while it was being copied" in result.message
    assert not (tmp_path / "VideoShadows").exists()


def test_first_launch_with_temp_home_migrates_data_and_preferences(tmp_path, monkeypatch):
    monkeypatch.delenv(migration.SKIP_PREFERENCES_ENV)
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(sys, "platform", "darwin")
    support = home / "Library/Application Support"
    make_videobot_library(support / "VideoBot")
    prefs = FakeDefaults(
        {migration.LEGACY_DOMAIN: {"NSNavPanelExpandedSizeForOpenMode": "{880, 448}", "Blob": b"\x00\x01"}}
    )

    first = migration.migrate_on_launch(runner=prefs, legacy_running=never_running)

    assert first.status == "migrated" and first.preferences == "migrated"
    assert data_dir() == support / "VideoShadows"
    assert prefs.domains[migration.NEW_DOMAIN] == prefs.domains[migration.LEGACY_DOMAIN]
    store = Store()  # default location, exactly what the app opens next
    assert store.path == support / "VideoShadows/queue.sqlite3" and len(store.rows()) == 3
    store.close()

    prefs.calls.clear()
    second = migration.migrate_on_launch(runner=prefs, legacy_running=never_running)
    assert second.status == "already-present" and prefs.calls == []
    assert (support / "VideoBot/queue.sqlite3").exists()


def test_preferences_skip_switch_and_guard(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setattr(sys, "platform", "darwin")
    prefs = FakeDefaults({migration.LEGACY_DOMAIN: {"a": 1}})
    assert migration.migrate_on_launch(runner=prefs, legacy_running=never_running).preferences == ""
    assert prefs.calls == [], "VIDEOSHADOWS_SKIP_PREFERENCES_MIGRATION (set by conftest) is honoured"
    with pytest.raises(AssertionError, match="real preferences tool"):
        migration.migrate_preferences()


def test_preferences_never_overwrite_existing_values():
    prefs = FakeDefaults({migration.LEGACY_DOMAIN: {"a": 1}, migration.NEW_DOMAIN: {"a": 2}})
    assert migration.migrate_preferences(runner=prefs) == "already-present"
    assert prefs.domains[migration.NEW_DOMAIN] == {"a": 2}
    assert migration.migrate_preferences(runner=FakeDefaults()) == "not-needed"


def test_explicit_home_and_skip_switch_disable_migration(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setattr(sys, "platform", "darwin")
    make_videobot_library(tmp_path / "home/Library/Application Support/VideoBot")
    monkeypatch.setenv("VIDEOBOT_HOME", str(tmp_path / "scripted"))
    assert data_dir() == tmp_path / "scripted", "VIDEOBOT_HOME keeps working for old scripts"
    assert migration.migrate_on_launch(runner=FakeDefaults(), legacy_running=never_running).status == "explicit-home"
    monkeypatch.setenv("VIDEOSHADOWS_HOME", str(tmp_path / "chosen"))
    assert data_dir() == tmp_path / "chosen"
    monkeypatch.delenv("VIDEOSHADOWS_HOME")
    monkeypatch.delenv("VIDEOBOT_HOME")
    monkeypatch.setenv(migration.SKIP_ENV, "1")
    assert migration.migrate_on_launch(runner=FakeDefaults(), legacy_running=never_running).status == "skipped"
    assert not (tmp_path / "home/Library/Application Support/VideoShadows").exists()


def test_cli_refuses_to_start_an_empty_library_while_videobot_runs(tmp_path, monkeypatch, capsys):
    from videoshadows import cli

    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setattr(sys, "platform", "darwin")
    make_videobot_library(tmp_path / "home/Library/Application Support/VideoBot")
    monkeypatch.setattr(migration, "legacy_app_running", lambda: True)
    assert cli.main(["list"]) == 2
    assert "Quit VideoBot" in capsys.readouterr().err
    assert not (tmp_path / "home/Library/Application Support/VideoShadows").exists()


def test_legacy_launch_agent_is_detected_disabled_and_kept(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    assert not background.legacy_agent_active(home=tmp_path, runner=lambda *a, **k: pytest.fail("no launchctl"))
    plist = background.legacy_agent_path(tmp_path)
    plist.parent.mkdir(parents=True)
    plist.write_bytes(plistlib.dumps({"Label": background.LEGACY_LABEL}))
    state = {"loaded": True}
    calls = []

    def launchctl(cmd, **kw):
        calls.append(cmd[1])
        if cmd[1] == "bootout":
            state["loaded"] = False
        return SimpleNamespace(returncode=0 if (cmd[1] != "print" or state["loaded"]) else 113, stdout="", stderr="")

    assert background.legacy_agent_active(home=tmp_path, runner=launchctl)
    background.disable_legacy_agent(runner=launchctl)
    assert calls[-3:] == ["bootout", "disable", "print"]
    assert not background.legacy_agent_active(home=tmp_path, runner=launchctl)
    assert plist.exists(), "the owner's VideoBot agent file is never deleted"


def test_new_agent_refuses_while_videobot_agent_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", "/Applications/VideoShadows.app/Contents/MacOS/VideoShadows")
    monkeypatch.setattr(background, "legacy_agent_active", lambda *a, **k: True)
    monkeypatch.setattr(background.subprocess, "run", lambda *a, **k: pytest.fail("must not call launchctl"))
    with pytest.raises(ValueError, match="VideoBot's background queue"):
        background.install(tmp_path / "queue.sqlite3")
    assert not (Path.home() / "Library/LaunchAgents" / (background.LABEL + ".plist")).exists()


def test_videobot_partials_are_resumed_and_cleanable(tmp_path):
    from videoshadows.maintenance import staging
    from videoshadows.runtime import job_staging

    media = tmp_path / "media"
    legacy = media / ".videobot-staging" / "job1" / "work"
    legacy.mkdir(parents=True)
    (legacy / "direct.part").write_bytes(b"x" * 100)
    assert job_staging(media, "job1") == media / ".videobot-staging" / "job1"
    assert job_staging(media, "job2") == media / ".videoshadows-staging" / "job2"
    store = Store(tmp_path / "queue.sqlite3")
    store.add(Candidate("https://example.com/a.mp4"), Options(destination=str(media)))
    job = store.rows()[0]["id"]
    (media / ".videobot-staging" / job).mkdir()
    (media / ".videobot-staging" / job / "x.part").write_bytes(b"y" * 10)
    found = staging(store, [job])
    assert [Path(r["path"]).parent.name for r in found] == [".videobot-staging"] and found[0]["bytes"] == 10
    staging(store, [job], delete=True)
    assert not (media / ".videobot-staging" / job).exists()
    assert (legacy / "direct.part").exists(), "other jobs' partials are untouched"
    store.close()


def test_verified_videobot_bundle_is_recovered_not_redownloaded(media_site, tmp_path):
    from videoshadows.downloader import Downloader
    from videoshadows.runtime import Cancellation

    origin, _ = media_site
    opt = Options(destination=str(tmp_path / "output"), min_free_bytes=0, retries=0)
    dl = Downloader(opt, Cancellation(), lambda *a, **k: None)
    first = Path(dl.download("legacy1", Candidate(origin + "/tiny.mp4", direct=True)))
    assert first.name == "VideoShadows-legacy1"
    old_name = first.with_name("VideoBot-legacy1")
    first.rename(old_name)
    assert dl.download("legacy1", Candidate(origin + "/tiny.mp4", direct=True)) == str(old_name)
    # An unverified VideoBot-era folder is preserved and never adopted.
    junk = Path(opt.destination) / "VideoBot-other"
    junk.mkdir()
    (junk / "keep.txt").write_text("keep")
    made = Path(dl.download("other", Candidate(origin + "/tiny.mp4", direct=True)))
    assert made.name == "VideoShadows-other" and (junk / "keep.txt").read_text() == "keep"


@pytest.mark.skipif(sys.platform != "darwin", reason="defaults(1) is macOS-only")
def test_real_defaults_reads_a_missing_domain_as_empty():
    # Read-only check of the export contract migrate_preferences relies on; writes nothing.
    out = subprocess.run(
        ["defaults", "export", "com.shadowfetchstudio.videoshadows-test-missing", "-"], capture_output=True
    )
    assert out.returncode == 0 and plistlib.loads(out.stdout) == {}
