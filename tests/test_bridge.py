"""JSON-lines bridge used by the native app. Runs against temp databases and the temp HOME from conftest."""

import io
import json
import os
import signal
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import psutil
import pytest

from videoshadows import bridge as bridge_module
from videoshadows.bridge import Bridge
from videoshadows.models import Candidate, Options
from videoshadows.storage import Store


class Client:
    """In-process driver: feeds request lines, collects responses and events."""

    def __init__(self, db):
        self.out = io.StringIO()
        self.bridge = Bridge(self.out, db=db)
        self.count = 0
        self.seen = 0

    def messages(self):
        lines = self.out.getvalue().splitlines()
        return [json.loads(line) for line in lines]

    def call(self, method, **params):
        self.count += 1
        rid = f"r{self.count}"
        self.bridge.handle_line(json.dumps({"v": 1, "id": rid, "method": method, "params": params}))
        return next(m for m in self.messages() if m.get("id") == rid)

    def ok(self, method, **params):
        response = self.call(method, **params)
        assert response["ok"], response
        return response["result"]

    def events(self, task=None):
        return [m for m in self.messages() if "event" in m and (task is None or m.get("task") == task)]

    def wait_finished(self, task, timeout=120):
        end = time.time() + timeout
        while time.time() < end:
            done = [e for e in self.events(task) if e["event"] == "task.finished"]
            if done:
                return done[0]["data"]
            time.sleep(0.05)
        raise AssertionError("task did not finish: " + json.dumps(self.events(task))[-2000:])


@pytest.fixture
def client(tmp_path):
    c = Client(tmp_path / "queue.sqlite3")
    c.ok("hello", client="pytest")
    yield c
    c.bridge.shutdown()


def test_hello_reports_protocol_and_version(client, tmp_path):
    result = client.ok("hello")
    assert result["protocol"] == 1 and result["engine_version"] == "3.0.0" and result["ready"]
    assert result["database"] == str(tmp_path / "queue.sqlite3")
    assert all(m["v"] == 1 for m in client.messages())


def test_requests_are_validated(client):
    client.bridge.handle_line("not json")
    client.bridge.handle_line(json.dumps({"id": "x y z"}))
    bad = [m for m in client.messages() if m.get("id") is None]
    assert [m["error"]["code"] for m in bad] == ["invalid", "invalid"]
    assert client.call("no.such")["error"]["code"] == "unknown_method"
    assert client.call("jobs.retry", ids="abc")["error"]["code"] == "invalid"
    assert client.call("jobs.retry", ids=["../etc"])["error"]["code"] == "invalid"
    assert client.call("jobs.organize", ids=["a"], priority=True)["error"]["code"] == "invalid"
    assert client.call("library.export", path="relative.json")["error"]["code"] == "invalid"
    assert client.call("settings.set", key="evil", value=1)["error"]["code"] == "invalid"
    assert client.call("inspect", urls=["file:///etc/passwd"])["error"]["code"] == "invalid"
    assert client.call("jobs.add", refs=["nope"], options={})["error"]["code"] == "invalid"
    response = client.call("hello")
    assert response["ok"]
    client.bridge.handle_line(json.dumps({"v": 2, "id": "old", "method": "ping"}))
    assert next(m for m in client.messages() if m.get("id") == "old")["error"]["code"] == "protocol"


def test_methods_need_hello_first(tmp_path):
    c = Client(tmp_path / "q.sqlite3")
    assert c.call("jobs.list")["error"]["code"] == "not_ready"


def test_jobs_list_redacts_signed_urls_and_drops_cookies(client, tmp_path):
    store = Store(tmp_path / "queue.sqlite3")
    store.add(Candidate("https://example.com/v.mp4?token=SECRET", title="Signed"), Options(destination=str(tmp_path)))
    store.close()
    jobs = client.ok("jobs.list")["jobs"]
    assert len(jobs) == 1 and jobs[0]["title"] == "Signed"
    assert "SECRET" not in json.dumps(client.messages())
    assert "cookie_file" not in jobs[0]["options"] and jobs[0]["status"] == "queued"


def test_store_actions_settings_profiles_and_watches(client, tmp_path):
    store = Store(tmp_path / "queue.sqlite3")
    job_id, _ = store.add(Candidate("https://example.com/a.mp4"), Options(destination=str(tmp_path)))
    store.close()
    client.ok("jobs.organize", ids=[job_id], priority=7, not_before=time.time() + 3600)
    job = client.ok("jobs.list")["jobs"][0]
    assert job["priority"] == 7 and job["not_before"] > time.time()
    client.ok("jobs.remove", ids=[job_id])
    assert client.ok("jobs.list")["jobs"] == []
    assert client.ok("jobs.list", include_removed=True)["jobs"][0]["removed"]
    client.ok("jobs.restore", ids=[job_id])
    client.ok("jobs.edit", id=job_id, options={"destination": str(tmp_path), "quality": "720"})
    assert client.ok("jobs.list")["jobs"][0]["options"]["quality"] == "720"
    client.ok("settings.set", key="notifications", value=False)
    client.ok("settings.set", key="options", value={"destination": str(tmp_path / "media"), "quality": "1080"})
    values = client.ok("settings.get", keys=["notifications", "options"])["values"]
    assert values["notifications"] is False and values["options"]["quality"] == "1080"
    assert client.call("settings.set", key="options", value={"quality": "999"})["error"]["code"] == "invalid"
    profiles = client.ok("profiles.list")["profiles"]
    assert "Editing H.264" in profiles
    client.ok("profiles.save", name="Mine", options={"destination": str(tmp_path), "audio_only": True})
    assert client.ok("profiles.list")["profiles"]["Mine"]["audio_only"] is True
    client.ok("profiles.delete", name="Mine")
    watches = client.ok("watches.add", url="https://example.com/channel", minutes=60, options={})["watches"]
    assert watches[0]["url"] == "https://example.com/channel"
    assert client.call("watches.add", url="https://example.com/x", minutes=1, options={})["error"]["code"] == "invalid"
    assert client.ok("watches.remove", url="https://example.com/channel")["watches"] == []
    backup = tmp_path / "backup.sqlite3"
    assert client.ok("backup.create", path=str(backup))["path"] == str(backup)
    restored = client.ok("backup.restore", source=str(backup), target=str(tmp_path / "restored.sqlite3"))
    assert Path(restored["path"]).exists()


def test_inspect_add_run_clip_and_transcript_flow(client, media_site, tmp_path):
    origin, _ = media_site
    destination = tmp_path / "media"
    task = client.ok("inspect", urls=[origin + "/single.html"], options={"destination": str(destination)})["task"]
    finished = client.wait_finished(task)
    assert finished["status"] in ("completed", "partial"), client.events(task)
    candidates = [e["data"]["candidate"] for e in client.events(task) if e["data"].get("type") == "candidate"]
    assert candidates and candidates[0]["ref"].startswith("c")
    options = {"destination": str(destination), "min_free_bytes": 0, "retries": 0}
    added = client.ok("jobs.add", refs=[c["ref"] for c in candidates], options=options)
    assert added["added"] == len(candidates)
    run = client.ok("queue.run", ids=added["ids"])["task"]
    assert client.call("queue.run")["error"]["code"] == "busy"
    assert client.wait_finished(run)["status"] == "completed"
    job = next(j for j in client.ok("jobs.list")["jobs"] if j["id"] == added["ids"][0])
    assert job["status"] == "completed" and Path(job["output"]).is_dir()
    info = client.ok("media.info", id=job["id"])
    assert Path(info["media"]).is_file() and info["files"][0]["sha256"]
    assert info["manifest"]["rights_notes"]
    client.ok("media.markers", id=job["id"], **{"in": 0.1, "out": 0.6})
    assert client.ok("media.info", id=job["id"])["markers"] == [0.1, 0.6]
    clip = client.ok("media.clip", id=job["id"], start=0.1, end=0.6, destination=str(tmp_path / "clips"))["task"]
    assert client.wait_finished(clip)["status"] == "completed"
    assert any(j["is_clip"] for j in client.ok("jobs.list")["jobs"])
    phases = [e["data"] for e in client.events(clip) if e["data"].get("type") == "progress"]
    assert all(0 <= e["percent"] <= 99 for e in phases)
    verify = client.ok("library.verify", ids=[job["id"]])["task"]
    assert client.wait_finished(verify)["status"] == "completed"
    assert any(e["data"].get("type") == "verification" and e["data"]["ok"] for e in client.events(verify))
    exported = client.ok("library.export", path=str(tmp_path / "library.csv"))
    assert exported["count"] >= 1 and (tmp_path / "library.csv").exists()
    assert client.ok("media.transcript", id=job["id"])["transcript"] is None
    assert client.ok("transcripts.search", query="anything")["results"] == []


def test_task_cancel_stops_a_slow_download(client, slow_server, tmp_path):
    candidate = Candidate(slow_server + "/slow.mp4", direct=True)
    ref = client.bridge.remember_candidate(candidate.to_dict())
    options = {"destination": str(tmp_path / "media"), "min_free_bytes": 0, "retries": 0}
    ids = client.ok("jobs.add", refs=[ref], options=options)["ids"]
    task = client.ok("queue.run", ids=ids)["task"]
    time.sleep(1.5)
    assert client.ok("task.cancel", task=task)["cancelled"]
    finished = client.wait_finished(task, timeout=30)
    assert finished["status"] == "cancelled"
    assert client.ok("jobs.list")["jobs"][0]["status"] in ("cancelled", "queued", "failed")


@pytest.fixture
def slow_server():
    class Slow(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Content-Length", str(10_000_000))
            self.end_headers()
            try:
                for _ in range(1000):
                    self.wfile.write(b"\0" * 1000)
                    self.wfile.flush()
                    time.sleep(0.1)
            except OSError:
                pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Slow)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def _spawn_bridge(tmp_path):
    env = {**os.environ, "PYTHONUNBUFFERED": "1"}
    return subprocess.Popen(
        [sys.executable, "-m", "videoshadows.bridge", "--db", str(tmp_path / "queue.sqlite3")],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
    )


def _read_until(proc, predicate, timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        line = proc.stdout.readline()
        if not line:
            break
        message = json.loads(line)  # stdout carries protocol lines only
        if predicate(message):
            return message
    raise AssertionError("no matching message")


def test_subprocess_bridge_protocol_and_clean_exit_on_eof(tmp_path):
    proc = _spawn_bridge(tmp_path)
    started = _read_until(proc, lambda m: m.get("event") == "engine.started")
    assert started["data"]["protocol"] == 1
    proc.stdin.write(json.dumps({"v": 1, "id": "h", "method": "hello", "params": {}}) + "\n")
    proc.stdin.flush()
    assert _read_until(proc, lambda m: m.get("id") == "h")["result"]["ready"]
    proc.stdin.close()  # the app quit or crashed
    assert proc.wait(timeout=20) == 0


def _descendants(pid):
    try:
        return psutil.Process(pid).children(recursive=True)
    except psutil.NoSuchProcess:
        return []


def test_no_orphan_workers_when_the_bridge_is_killed(tmp_path, slow_server):
    proc = _spawn_bridge(tmp_path)
    _read_until(proc, lambda m: m.get("event") == "engine.started")
    store = Store(tmp_path / "queue.sqlite3")
    job_id, created = store.add(
        Candidate(slow_server + "/slow.mp4", direct=True),
        Options(destination=str(tmp_path / "m"), min_free_bytes=0, retries=0),
    )
    assert created
    store.close()
    for rid, method in (("h", "hello"), ("run", "queue.run")):
        proc.stdin.write(json.dumps({"v": 1, "id": rid, "method": method, "params": {}}) + "\n")
        proc.stdin.flush()
        _read_until(proc, lambda m, rid=rid: m.get("id") == rid)
    _read_until(proc, lambda m: m.get("data", {}).get("type") == "job")
    workers = _descendants(proc.pid)
    assert workers, "a worker process should be running"
    os.kill(proc.pid, signal.SIGKILL)
    proc.wait(timeout=10)
    gone, alive = psutil.wait_procs(workers, timeout=20)
    assert not alive, f"orphaned workers: {[p.pid for p in alive]}"

    # Reopen after both the bridge and child have gone. An interrupted job
    # must survive exactly once, even across repeated recovery and retry.
    for attempt in range(2):
        reopened = Store(tmp_path / "queue.sqlite3")
        try:
            reopened.recover()
            assert reopened.recover() == 0
            (job,) = reopened.rows()
            assert job["id"] == job_id
            assert job["status"] == ("cancelled" if attempt == 0 else "queued")
            assert not job["output"]
            reopened.retry([job_id])
            reopened.retry([job_id])
            (queued,) = reopened.rows()
            assert queued["id"] == job_id and queued["status"] == "queued"
            assert reopened.db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        finally:
            reopened.close()


def test_sigterm_cancels_tasks_and_exits(tmp_path, slow_server):
    proc = _spawn_bridge(tmp_path)
    _read_until(proc, lambda m: m.get("event") == "engine.started")
    store = Store(tmp_path / "queue.sqlite3")
    store.add(
        Candidate(slow_server + "/slow.mp4", direct=True),
        Options(destination=str(tmp_path / "m"), min_free_bytes=0, retries=0),
    )
    store.close()
    for rid, method in (("h", "hello"), ("run", "queue.run")):
        proc.stdin.write(json.dumps({"v": 1, "id": rid, "method": method, "params": {}}) + "\n")
        proc.stdin.flush()
        _read_until(proc, lambda m, rid=rid: m.get("id") == rid)
    _read_until(proc, lambda m: m.get("data", {}).get("type") == "job")
    workers = _descendants(proc.pid)
    proc.send_signal(signal.SIGTERM)
    assert proc.wait(timeout=20) == 0
    gone, alive = psutil.wait_procs(workers, timeout=10)
    assert not alive


def test_first_hello_migrates_a_videobot_library(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    home = Path(os.environ["HOME"]) / "bridge-migration"
    monkeypatch.setenv("HOME", str(home))
    old = home / "Library/Application Support/VideoBot"
    old.mkdir(parents=True)
    store = Store(old / "queue.sqlite3")
    store.add(Candidate("https://example.com/a.mp4", title="From VideoBot"), Options(destination=str(tmp_path)))
    store.close()
    c = Client(None)
    monkeypatch.setattr(bridge_module, "data_dir", lambda: home / "Library/Application Support/VideoShadows")
    result = c.ok("hello")
    assert result["ready"] and result["migration"]["status"] == "migrated"
    assert c.ok("jobs.list")["jobs"][0]["title"] == "From VideoBot"
    assert (old / "queue.sqlite3").exists()
    c.bridge.shutdown()


def test_blocked_migration_keeps_library_closed(tmp_path, monkeypatch):
    from videoshadows import migration

    monkeypatch.setattr(sys, "platform", "darwin")
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    old = home / "Library/Application Support/VideoBot"
    old.mkdir(parents=True)
    Store(old / "queue.sqlite3").close()
    monkeypatch.setattr(migration, "legacy_app_running", lambda: True)
    c = Client(None)
    result = c.ok("hello")
    assert not result["ready"] and result["migration"]["status"] == "blocked"
    assert c.call("jobs.list")["error"]["code"] == "migration_blocked"
    assert not (home / "Library/Application Support/VideoShadows").exists()


def test_engine_host_dispatch(tmp_path):
    out = subprocess.run(
        [sys.executable, "-m", "videoshadows.enginehost", "--db", str(tmp_path / "q.sqlite3"), "list"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert out.returncode == 0, out.stderr


def test_parent_watchdog_cancels(monkeypatch):
    from videoshadows import runtime

    monkeypatch.setattr(runtime, "_watched_parent", None)  # restored to None at teardown
    monkeypatch.setenv(runtime.PARENT_ENV, "999999")
    runtime.watch_parent()
    assert os.environ[runtime.PARENT_ENV] == str(os.getpid())
    assert runtime.Cancellation().cancelled()
    runtime._watched_parent = None
    assert not runtime.Cancellation().cancelled()


def test_clip_progress_reads_ffmpeg_progress_file(tmp_path):
    from videoshadows.media_tools import clip_progress

    progress = tmp_path / "p"
    assert clip_progress(progress, 10) is None
    progress.write_text("frame=1\nout_time_us=2500000\nprogress=continue\nout_time_us=5000000\n")
    assert clip_progress(progress, 10) == 50
    progress.write_text("out_time_us=N/A\n")
    assert clip_progress(progress, 10) is None


@pytest.mark.skipif(os.name != "posix", reason="POSIX byte-range locks")
def test_second_store_preserves_sqlite_reader_lock(tmp_path):
    """A separate process must not acquire exclusive access while a reader is active."""
    path = tmp_path / "queue.sqlite3"
    reader = Store(path)
    probe = """
import fcntl, sys
with open(sys.argv[1], "r+b") as db:
    try:
        fcntl.lockf(db, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit(0)
    sys.exit(1)
"""
    try:
        reader.db.execute("BEGIN")
        reader.rows()
        command = [sys.executable, "-c", probe, str(path)]
        assert subprocess.run(command).returncode == 0
        watcher = Store(path)
        watcher.close()
        assert subprocess.run(command).returncode == 0
    finally:
        reader.close()


def test_jobs_snapshot_stays_below_native_line_limit(client, tmp_path):
    # The native receiver bounds a partially read line at 8 MiB.
    count = 10000 if os.getenv("VIDEOSHADOWS_QUEUE_STRESS") == "1" else 600
    store = client.bridge.require_store()
    options = json.dumps(Options(destination=str(tmp_path / "media")).public_dict())
    candidate = json.dumps(Candidate("https://example.org/video", title="例" * 100).to_dict())
    with store.db:
        store.db.executemany(
            "INSERT INTO jobs(id,identity,candidate,options,status,created,updated) VALUES (?,?,?,?,'queued',?,?)",
            [(str(i), str(i), candidate, options, i, i) for i in range(count)],
        )
    ids = []
    cursor = None
    sizes = []
    start = time.monotonic()
    while True:
        page = bridge_module.m_jobs_list(client.bridge, {"paged": True, "cursor": cursor})
        sizes.append(len(json.dumps(page, ensure_ascii=True, separators=(",", ":"))))
        assert sizes[-1] < 8 * 1024 * 1024
        assert 0 < len(page["jobs"]) <= 256
        ids.extend(job["id"] for job in page["jobs"])
        if cursor is None:
            # A concurrent edit must not shift records across page boundaries.
            store.remove(["400"])
        cursor = page.get("next")
        if not cursor:
            break
    print("Queue snapshot", count, "pages", len(sizes), "max bytes", max(sizes), "seconds", time.monotonic() - start)
    assert ids == [str(i) for i in range(count)]
    assert len(bridge_module.m_jobs_list(client.bridge, {})["jobs"]) == count - 1


def test_new_snapshot_invalidates_previous_cursor(client, tmp_path):
    store = client.bridge.require_store()
    with store.db:
        store.db.executemany(
            "INSERT INTO jobs(id,identity,candidate,options,status,created,updated) VALUES (?,?,'{}','{}','queued',?,?)",
            [(str(i), str(i), i, i) for i in range(300)],
        )
    cursor = client.ok("jobs.list", paged=True)["next"]
    second = client.ok("jobs.list", paged=True)["next"]
    assert client.call("jobs.list", paged=True, cursor=cursor)["error"]["code"] == "invalid"
    assert len(client.ok("jobs.list", paged=True, cursor=second)["jobs"]) == 44
    assert client.call("jobs.list", paged=True, cursor=second)["error"]["code"] == "invalid"


def test_jobs_snapshot_limits_bytes_even_with_few_rows(client, monkeypatch):
    store = client.bridge.require_store()
    with store.db:
        store.db.executemany(
            "INSERT INTO jobs(id,identity,candidate,options,status,created,updated) VALUES (?,?,'{}','{}','queued',?,?)",
            [(str(i), str(i), i, i) for i in range(3)],
        )
    # Keep the request smaller than the limit while forcing one job per page.
    sample = client.ok("jobs.list")["jobs"][0]
    monkeypatch.setattr(bridge_module, "MAX_LINE", len(json.dumps(sample)) + 8)
    page = client.ok("jobs.list", paged=True)
    assert len(page["jobs"]) == 1
    assert client.call("jobs.list", paged=True, cursor=page["next"], include_removed=True)["error"]["code"] == "invalid"
    monkeypatch.setattr(bridge_module, "MAX_LINE", 200)
    assert client.call("jobs.list", paged=True, cursor=page["next"])["error"]["code"] == "invalid"
    assert client.bridge.job_snapshot is None


def test_oversized_legacy_options_do_not_hide_queue_or_change_storage(client):
    store = client.bridge.require_store()
    options = json.dumps({"project": "Keep", "legacy": ["🎬" * 3600] * 100})
    with store.db:
        store.db.execute(
            "INSERT INTO jobs(id,identity,candidate,options,status,created,updated) VALUES ('a','a','{}',?,'queued',1,1)",
            (options,),
        )
    job = client.ok("jobs.list", paged=True)["jobs"][0]
    assert job["options"] == {"project": "Keep"}
    assert next(iter(store.rows()))["options"] == json.loads(options)


def test_malformed_nested_settings_do_not_block_other_jobs(client):
    store = client.bridge.require_store()
    bad = {"tags": ["🎬" * 3600] * 100, "project": "kept", "quality": {}, "max_items": 2**80, "retries": True}
    with store.db:
        store.db.executemany(
            "INSERT INTO jobs(id,identity,candidate,options,status,created,updated) VALUES (?,?,?,?,'queued',?,?)",
            [
                (str(i), str(i), '{"title":"ok","duration":"unknown"}', json.dumps(opts), i, i)
                for i, opts in enumerate([{}, bad, {}])
            ],
        )
    for paged in (True, False):
        jobs = client.ok("jobs.list", paged=paged)["jobs"]
        assert [j["id"] for j in jobs] == ["0", "1", "2"]
        assert jobs[1]["options"] == {"project": "kept"}
        assert jobs[1]["tags"] == "" and jobs[1]["duration"] is None
        assert jobs[1]["title"] == "ok"
    assert list(store.rows())[1]["options"] == bad


@pytest.mark.parametrize("field", ["candidate", "options"])
def test_bad_json_cannot_block_queue_or_claim(client, field):
    store = client.bridge.require_store()
    with store.db:
        store.db.executemany(
            "INSERT INTO jobs(id,identity,candidate,options,status,created,updated) VALUES (?,?,?,?,'queued',?,?)",
            [(str(i), str(i), '{"title":"ok"}', "{}", i, i) for i in range(2)],
        )
        store.db.execute(f"UPDATE jobs SET {field}=? WHERE id='0'", ("{bad",))
    for paged in (True, False):
        damaged, healthy = client.ok("jobs.list", paged=paged)["jobs"]
        assert damaged["status"] == "failed" and damaged["error"]
        assert healthy["title"] == "ok"
    assert store.claim("test-owner")["id"] == "1"
    assert store.claim("test-owner") is None
    assert tuple(store.db.execute(f"SELECT {field},status FROM jobs WHERE id='0'").fetchone()) == ("{bad", "queued")


def test_long_damaged_prefix_is_never_claimed_edited_or_deleted(client):
    store = client.bridge.require_store()
    damaged = [("{bad", "{}"), ("[1]", "{}"), ('{"title":"ok"}', "{bad"), ("[" * 5000, "{}")]
    with store.db:
        store.db.executemany(
            "INSERT INTO jobs(id,identity,candidate,options,status,priority,created,updated) "
            "VALUES (?,?,?,?,'queued',9,?,?)",
            [(f"d{i}", f"d{i}", *damaged[i % len(damaged)], i, i) for i in range(2000)],
        )
        store.db.execute(
            "INSERT INTO jobs(id,identity,candidate,options,status,created,updated,owner,pid,process_created) "
            "VALUES ('dead','dead','{bad','{bad','running',1,1,'gone',999999,1)"
        )
        store.db.execute(
            "INSERT INTO jobs(id,identity,candidate,options,status,created,updated) "
            """VALUES ('ok','ok','{"title":"ok"}','{}','queued',5000,5000)"""
        )
    before = store.db.execute("SELECT id,candidate,options FROM jobs ORDER BY id").fetchall()
    with patch.object(psutil, "Process", side_effect=psutil.NoSuchProcess(999999)):
        assert store.recover() == 1
        assert store.recover() == 0
    assert store.claim("test-owner")["id"] == "ok"
    assert store.claim("test-owner") is None
    assert store.db.execute("SELECT id,candidate,options FROM jobs ORDER BY id").fetchall() == before
    statuses = dict(store.db.execute("SELECT id,status FROM jobs").fetchall())
    assert statuses.pop("ok") == "running" and statuses.pop("dead") == "cancelled"
    assert set(statuses.values()) == {"queued"} and len(statuses) == 2000
    jobs = client.ok("jobs.list")["jobs"]
    assert len(jobs) == 2002 and sum(j["status"] == "failed" for j in jobs) == 2001


def _interrupted_bundle(store, tmp_path):
    import hashlib

    destination = tmp_path / "library"
    job_id, _ = store.add(
        Candidate("https://example.invalid/a.mp4", direct=True), Options(destination=str(destination))
    )
    bundle = destination / ("VideoShadows-" + job_id)
    bundle.mkdir(parents=True)
    (bundle / "a.mp4").write_bytes(b"media")
    manifest = {
        "job_id": job_id,
        "files": [{"name": "a.mp4", "sha256": hashlib.sha256(b"media").hexdigest(), "bytes": 5}],
    }
    (bundle / "manifest.json").write_text(json.dumps(manifest))
    with store.db:
        store.db.execute(
            "UPDATE jobs SET status='running',owner='gone',pid=999999,process_created=1 WHERE id=?", (job_id,)
        )
    return job_id, bundle


def test_bundle_verification_does_not_delay_the_first_queue_page(tmp_path, monkeypatch):
    from videoshadows import library

    store = Store(tmp_path / "queue.sqlite3")
    job_id, bundle = _interrupted_bundle(store, tmp_path)
    store.add(Candidate("https://example.invalid/b.mp4", direct=True), Options(destination=str(tmp_path)))
    store.close()
    hashing, release = threading.Event(), threading.Event()
    real_hash = library.sha256_file

    def slow_hash(path, cancel=None):
        hashing.set()
        assert release.wait(10), "verification ran on the request thread"
        return real_hash(path, cancel)

    monkeypatch.setattr(library, "sha256_file", slow_hash)
    monkeypatch.setattr(psutil, "Process", lambda pid: (_ for _ in ()).throw(psutil.NoSuchProcess(pid)))
    c = Client(tmp_path / "queue.sqlite3")
    try:
        started = time.monotonic()
        c.ok("hello")
        jobs = {j["id"]: j for j in c.ok("jobs.list", paged=True)["jobs"]}
        assert time.monotonic() - started < 5, "the first queue page waited for crash-recovery hashing"
        assert hashing.wait(5) and not release.is_set()
        assert len(jobs) == 2 and jobs[job_id]["status"] == "running" and not jobs[job_id]["output"]
    finally:
        release.set()
    end = time.time() + 30
    while time.time() < end and client_status(c, job_id) == "running":
        time.sleep(0.05)
    job = next(j for j in c.ok("jobs.list")["jobs"] if j["id"] == job_id)
    assert (job["status"], job["output"]) == ("completed", str(bundle))
    while time.time() < end and not any(e["event"] == "jobs.changed" for e in c.events()):
        time.sleep(0.05)
    assert any(e["event"] == "jobs.changed" for e in c.events()), "the app was not told about the recovered job"
    c.bridge.shutdown()


def test_shutdown_stops_deferred_verification_and_keeps_the_job_recoverable(tmp_path, monkeypatch):
    from videoshadows import library

    store = Store(tmp_path / "queue.sqlite3")
    job_id, bundle = _interrupted_bundle(store, tmp_path)
    store.close()
    hashing = threading.Event()

    def blocked_hash(path, cancel=None):
        hashing.set()
        end = time.time() + 10
        while time.time() < end:
            if cancel is not None:
                cancel.check()
            time.sleep(0.01)
        raise AssertionError("shutdown did not cancel bundle verification")

    monkeypatch.setattr(library, "sha256_file", blocked_hash)
    monkeypatch.setattr(psutil, "Process", lambda pid: (_ for _ in ()).throw(psutil.NoSuchProcess(pid)))
    c = Client(tmp_path / "queue.sqlite3")
    started = time.monotonic()
    c.ok("hello")
    assert time.monotonic() - started < 5, "hello waited for crash-recovery hashing"
    assert hashing.wait(5)
    c.bridge.shutdown(timeout=5)
    assert not any(t.name == "recover-bundles" and t.is_alive() for t in threading.enumerate())
    store = Store(tmp_path / "queue.sqlite3")
    try:
        row = store.db.execute("SELECT status,output,owner FROM jobs WHERE id=?", (job_id,)).fetchone()
        assert tuple(row) == ("running", "", "gone")
        monkeypatch.undo()
        with patch.object(psutil, "Process", side_effect=psutil.NoSuchProcess(999999)):
            assert store.recover() == 1
        assert store.rows()[0]["output"] == str(bundle)
    finally:
        store.close()


def client_status(c, job_id):
    store = Store(c.bridge.db)
    try:
        return store.db.execute("SELECT status FROM jobs WHERE id=?", (job_id,)).fetchone()[0]
    finally:
        store.close()
