"""JSON-lines bridge between the native VideoShadows app and the Python engine.

Run with ``python -m videoshadows.bridge`` (or ``videoshadows-engine --bridge`` in the app bundle).
See ``docs/BRIDGE.md`` for the full protocol. In short, one JSON object per line on each stream:

- Request  (stdin):  ``{"v": 1, "id": "r1", "method": "jobs.list", "params": {...}}``
- Response (stdout): ``{"v": 1, "id": "r1", "ok": true, "result": ...}``
                     ``{"v": 1, "id": "r1", "ok": false, "error": {"code": "invalid", "message": "..."}}``
- Event    (stdout): ``{"v": 1, "event": "task.event", "task": "t…", "data": {...}}``

Safety rules: every parameter is type-checked against a small schema; nothing is passed to a shell;
long work runs in the same supervised worker subprocesses the CLI uses; every outgoing string goes
through ``public_data`` (URL queries, cookies and credentials are redacted). Discovered candidates keep
their full (possibly signed) URLs inside the engine and are referred to by opaque ``ref`` tokens.
When stdin closes (the app quit or crashed) or SIGTERM arrives, running tasks are cancelled and their
process trees terminated before the bridge exits.
"""

import base64
import json
import math
import os
import re
import signal
import sys
import threading
import time
import uuid
from collections import deque
from dataclasses import fields
from pathlib import Path

from . import __version__
from .models import Candidate, Options, normalize_url
from .runtime import Cancellation, Cancelled, public_data, redact, run_task_subprocess, terminate_process_tree
from .storage import Store, data_dir

PROTOCOL = 1
MAX_LINE = 4 * 1024 * 1024
MAX_IDS = 10000
SETTING_KEYS = {"options", "notifications", "auto_run", "tool_path", "metal_model", "onboarded", "theme"}
OPTION_FIELDS = {f.name for f in fields(Options)}
_OPTION_TYPES = {f.name: type(f.default) if f.default is not None else float for f in fields(Options)}
_ID = re.compile(r"^[A-Za-z0-9_.:-]{1,80}$")


class BridgeError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _invalid(message):
    return BridgeError("invalid", message)


# ---------------------------------------------------------------------------------------- validation
def _get(params, key, kind, *, required=True, default=None, max_len=4096):
    if key not in params or params[key] is None:
        if required:
            raise _invalid(f"Missing parameter: {key}")
        return default
    value = params[key]
    if kind is float and isinstance(value, int) and not isinstance(value, bool):
        value = float(value)
    if kind is int and isinstance(value, bool):
        raise _invalid(f"{key} must be an integer")
    if not isinstance(value, kind):
        raise _invalid(f"{key} has the wrong type")
    if isinstance(value, str) and (len(value) > max_len or "\x00" in value):
        raise _invalid(f"{key} is too long or contains invalid characters")
    return value


def _ids(params, key="ids"):
    ids = _get(params, key, list)
    if len(ids) > MAX_IDS or not all(isinstance(i, str) and _ID.match(i) for i in ids):
        raise _invalid(f"{key} must be a list of job identifiers")
    return ids


def _job_id(params, key="id"):
    value = _get(params, key, str, max_len=80)
    if not _ID.match(value):
        raise _invalid("Invalid job identifier")
    return value


def _path(params, key, *, must_exist=False, directory=False, required=True):
    value = _get(params, key, str, required=required)
    if value is None:
        return None
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise _invalid(f"{key} must be an absolute path")
    if must_exist and not (path.is_dir() if directory else path.exists()):
        raise _invalid(f"{key} does not exist")
    return str(path)


def _options(raw, *, allow_auth=False):
    if not isinstance(raw, dict):
        raise _invalid("options must be an object")
    data = {k: v for k, v in raw.items() if k in OPTION_FIELDS}
    if not allow_auth:
        data.pop("cookie_file", None)
        data.pop("cookie_browser", None)
    try:
        return Options(**{**Options().public_dict(), **data}).validate()
    except (TypeError, ValueError) as exc:
        raise _invalid(redact(exc)) from exc


def _auth(params):
    raw = _get(params, "auth", dict, required=False, default={})
    auth = {"cookie_file": raw.get("cookie_file") or "", "cookie_browser": raw.get("cookie_browser") or ""}
    if not all(isinstance(v, str) for v in auth.values()):
        raise _invalid("auth values must be strings")
    try:
        Options(**auth).validate()
    except ValueError as exc:
        raise _invalid(redact(exc)) from exc
    return auth


def _urls(params):
    urls = _get(params, "urls", list)
    if not urls or len(urls) > 500 or not all(isinstance(u, str) and len(u) < 8192 for u in urls):
        raise _invalid("urls must be a list of 1-500 URLs")
    normalized = []
    for url in urls:
        try:
            normalized.append(normalize_url(url))
        except ValueError as exc:
            raise _invalid(f"{redact(url)}: {exc}") from exc
    return normalized


# ------------------------------------------------------------------------------------- public views
def _queue_scalar(value, expected):
    # Keep malformed legacy rows from invalidating an entire Swift Codable page.
    # bool is a subclass of int in Python but has a different JSON type.
    if type(value) is int:
        return expected in (int, float) and -(2**63) <= value < 2**63
    if type(value) is float:
        return expected is float and math.isfinite(value)
    return expected in (str, bool) and type(value) is expected


def job_view(job, *, queue=False):
    candidate, options = job["candidate"], job["options"]
    if queue:
        # Extra legacy metadata can exceed the transport limit on its own.
        # Keep all editable settings and leave the authoritative row intact.
        options = (
            {
                k: v
                for k, v in options.items()
                if k in _OPTION_TYPES
                and (_queue_scalar(v, _OPTION_TYPES[k]) or (v is None and k in ("segment_start", "segment_end")))
            }
            if isinstance(options, dict)
            else {}
        )
        candidate = (
            {
                k: v
                for k, v in candidate.items()
                if k in ("title", "url", "extractor", "creator", "duration", "thumbnail")
                and _queue_scalar(v, float if k == "duration" else str)
            }
            if isinstance(candidate, dict)
            else {}
        )
    return public_data(
        {
            "id": job["id"],
            "status": job["status"],
            "title": candidate.get("title") or "",
            "url": candidate.get("url") or "",
            "extractor": candidate.get("extractor") or "",
            "creator": candidate.get("creator") or "",
            "duration": candidate.get("duration"),
            "has_thumbnail": bool(candidate.get("thumbnail")),
            "options": options,
            "project": options.get("project", ""),
            "tags": options.get("tags", ""),
            "attempts": job["attempts"],
            "error": job["error"] or "",
            "output": job["output"] or "",
            "priority": job["priority"],
            "not_before": job["not_before"] or 0,
            "created": job["created"],
            "updated": job["updated"],
            "removed": bool(job["removed"]),
            "revision": job.get("revision", 0),
            "is_clip": str(job.get("identity", "")).startswith("clip:"),
        }
    )


def candidate_view(ref, candidate):
    formats = sorted(
        {
            (int(f["height"]) if str(f.get("height") or "").isdigit() else 0, f.get("ext") or "")
            for f in candidate.get("formats") or []
            if isinstance(f, dict)
        },
        key=lambda x: (-x[0], x[1]),
    )
    return public_data(
        {
            "ref": ref,
            "title": candidate.get("title") or "",
            "url": candidate.get("url") or "",
            "extractor": candidate.get("extractor") or "",
            "creator": candidate.get("creator") or "",
            "duration": candidate.get("duration"),
            "has_thumbnail": bool(candidate.get("thumbnail")),
            "formats": [f"{h}p {ext}".strip() if h else f"audio {ext}".strip() for h, ext in formats],
            "direct": bool(candidate.get("direct")),
        }
    )


# -------------------------------------------------------------------------------------------- tasks
class Task:
    def __init__(self, bridge, kind, request):
        self.bridge, self.kind, self.request = bridge, kind, dict(request)
        self.id = "t" + uuid.uuid4().hex[:12]
        self.owner = uuid.uuid4().hex
        self.request["owner"] = self.owner
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._run, name="task-" + self.id, daemon=True)

    def _run(self):
        bridge, seen_result, stopped_at = self.bridge, False, None
        status = "failed"

        def on_event(event):
            nonlocal seen_result, status
            kind = event.get("type")
            if kind == "candidate":
                ref = bridge.remember_candidate(event.get("candidate") or {})
                event = {"type": "candidate", "candidate": candidate_view(ref, event.get("candidate") or {})}
            if kind in ("result", "error"):
                seen_result = True
                status = event.get("status", "failed") if kind == "result" else "failed"
            bridge.event("task.event", self.id, **event)

        def on_tick(process, cancel_path):
            nonlocal stopped_at
            if self.stop.is_set():
                cancel_path.touch(exist_ok=True)
                stopped_at = stopped_at or time.monotonic()
                if process.poll() is None and time.monotonic() - stopped_at > 2:
                    terminate_process_tree(process)

        returncode = None
        try:
            env = {**os.environ, "PYTHONUNBUFFERED": "1", "VIDEOSHADOWS_PARENT_PID": str(os.getpid())}
            if self.stop.is_set():
                status = "cancelled"
            else:
                returncode = run_task_subprocess(self.request, on_event, on_tick=on_tick, env=env)
                if not seen_result:
                    status = "cancelled" if self.stop.is_set() else ("completed" if returncode == 0 else "failed")
        except Exception as exc:
            bridge.event("task.event", self.id, type="error", message=redact(exc))
            status = "failed"
        finally:
            if self.request.get("action") in ("run", "quick_download") and self.request.get("db"):
                try:
                    store = Store(self.request["db"])
                    try:
                        store.interrupt_owner(self.owner)
                    finally:
                        store.close()
                except Exception:
                    pass
            bridge.task_done(self, status, returncode)


# ------------------------------------------------------------------------------------------- bridge
class Bridge:
    def __init__(self, out=None, db=None):
        self.out = out or sys.stdout
        self.out_lock = threading.Lock()
        self.db = Path(db) if db else None
        self.store = None
        self.migration = None
        self.tasks = {}
        self.tasks_lock = threading.Lock()
        self.candidates = {}
        self.stopping = threading.Event()
        self.watcher = None
        self.recovery = None
        self.job_snapshot = None

    # -- output
    def send(self, message):
        line = json.dumps({"v": PROTOCOL, **message}, ensure_ascii=True, separators=(",", ":"))
        with self.out_lock:
            try:
                self.out.write(line + "\n")
                self.out.flush()
            except (BrokenPipeError, ValueError, OSError):
                self.stopping.set()

    def event(self, name, task=None, **data):
        self.send({"event": name, **({"task": task} if task else {}), "data": public_data(data)})

    def remember_candidate(self, candidate):
        ref = "c" + uuid.uuid4().hex[:16]
        if len(self.candidates) > 20000:
            self.candidates.pop(next(iter(self.candidates)))
        self.candidates[ref] = candidate
        return ref

    # -- lifecycle
    def require_store(self):
        if self.store is None:
            if self.migration is not None and not self.migration.get("ok", True):
                raise BridgeError("migration_blocked", self.migration.get("message") or "Library unavailable.")
            if self.migration is None:
                raise BridgeError("not_ready", "Send hello before other requests.")
        return self.store

    def hello(self, params):
        client = _get(params, "client", str, required=False, default="")
        if self.store is None:
            migration = {"status": "explicit-db", "ok": True, "message": ""}
            if self.db is None:
                from .migration import migrate_on_launch

                result = migrate_on_launch()
                migration = {**result.as_dict(), "ok": result.ok}
            self.migration = public_data(migration)
            if not migration["ok"]:
                return self._hello_result(client)
            self.store = Store(self.db)
            # Hashing an interrupted job's published bundle can take seconds per gigabyte.
            # Show the queue first; those jobs stay "running" until verified in the background.
            _, deferred = self.store.recover(defer_bundles=True)
            self.db = self.store.path
            self._apply_tool_path()
            self.watcher = threading.Thread(target=self._watch_jobs, name="jobs-watch", daemon=True)
            self.watcher.start()
            if deferred:
                self.recovery = threading.Thread(target=self._recover_bundles, name="recover-bundles", daemon=True)
                self.recovery.start()
        return self._hello_result(client)

    def _hello_result(self, client):
        return {
            "protocol": PROTOCOL,
            "engine_version": __version__,
            "client": client[:80],
            "data_dir": str(self.db.parent if self.db else data_dir()),
            "database": str(self.db) if self.db else "",
            "ready": self.store is not None,
            "migration": self.migration,
            "pid": os.getpid(),
        }

    def _apply_tool_path(self):
        from .runtime import configure_tool_path

        configure_tool_path()
        folder = self.store.setting("tool_path", "") if self.store else ""
        base = os.environ.get("VIDEOSHADOWS_BASE_PATH") or os.environ.get("PATH", "")
        os.environ["VIDEOSHADOWS_BASE_PATH"] = base
        os.environ["PATH"] = folder + os.pathsep + base if folder and Path(folder).is_dir() else base

    def _recover_bundles(self):
        store = None
        cancel = Cancellation()
        cancel.event = self.stopping
        try:
            store = Store(self.db)
            if store.recover(cancel=cancel):
                # The watcher may take its first sample after this change, so say so directly.
                self.event("jobs.changed")
        except Cancelled:
            pass  # Still owned by the dead process; the next start verifies it again.
        except Exception as exc:
            self.event("log", level="warning", message="Interrupted download check stopped: " + redact(exc))
        finally:
            if store:
                store.close()

    def _watch_jobs(self):
        store, last = None, None
        try:
            store = Store(self.db)
            while not self.stopping.wait(0.5):
                fingerprint = store.jobs_fingerprint()
                if fingerprint != last:
                    if last is not None:
                        self.event("jobs.changed")
                    last = fingerprint
        except Exception as exc:  # The app falls back to polling jobs.list.
            self.event("log", level="warning", message="Job watcher stopped: " + redact(exc))
        finally:
            if store:
                store.close()

    def shutdown(self, timeout=6.0):
        self.stopping.set()
        with self.tasks_lock:
            tasks = list(self.tasks.values())
        for task in tasks:
            task.stop.set()
        deadline = time.monotonic() + timeout
        for task in tasks:
            task.thread.join(max(0.1, deadline - time.monotonic()))
        if self.recovery:
            self.recovery.join(max(0.1, deadline - time.monotonic()))
        if self.store:
            self.store.close()
            self.store = None

    # -- tasks
    def start_task(self, kind, request):
        task = Task(self, kind, request)
        with self.tasks_lock:
            if kind in ("run", "quick_download") and any(
                t.kind in ("run", "quick_download") for t in self.tasks.values()
            ):
                raise BridgeError("busy", "The queue is already running.")
            self.tasks[task.id] = task
        self.event("task.started", task.id, kind=kind)
        task.thread.start()
        return {"task": task.id}

    def task_done(self, task, status, returncode):
        with self.tasks_lock:
            self.tasks.pop(task.id, None)
        self.event("task.finished", task.id, kind=task.kind, status=status, returncode=returncode)

    # -- dispatch
    def handle_line(self, line):
        if len(line) > MAX_LINE:
            return self.send({"id": None, "ok": False, "error": {"code": "invalid", "message": "Request too large"}})
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            return self.send({"id": None, "ok": False, "error": {"code": "invalid", "message": "Malformed JSON"}})
        rid = request.get("id") if isinstance(request, dict) else None
        if not isinstance(rid, str) or not _ID.match(rid):
            return self.send({"id": None, "ok": False, "error": {"code": "invalid", "message": "Missing request id"}})
        try:
            if request.get("v", PROTOCOL) != PROTOCOL:
                raise BridgeError("protocol", f"Unsupported protocol version; engine speaks {PROTOCOL}.")
            method = request.get("method")
            handler = METHODS.get(method) if isinstance(method, str) else None
            if handler is None:
                raise BridgeError("unknown_method", f"Unknown method: {str(method)[:80]}")
            params = request.get("params", {})
            if not isinstance(params, dict):
                raise _invalid("params must be an object")
            result = handler(self, params)
            self.send({"id": rid, "ok": True, "result": public_data(result)})
        except BridgeError as exc:
            self.send({"id": rid, "ok": False, "error": {"code": exc.code, "message": redact(exc)}})
        except (ValueError, FileExistsError, FileNotFoundError, PermissionError) as exc:
            self.send({"id": rid, "ok": False, "error": {"code": "failed", "message": redact(exc)}})
        except Exception as exc:
            self.send({"id": rid, "ok": False, "error": {"code": "internal", "message": redact(exc)}})
        if request.get("method") == "shutdown":
            self.stopping.set()

    def serve(self, stream):
        for raw in stream:
            line = raw.strip()
            if line:
                self.handle_line(line)
            if self.stopping.is_set():
                break
        self.shutdown()


# ------------------------------------------------------------------------------------------ methods
def m_hello(b, p):
    return b.hello(p)


def m_ping(b, p):
    return {"pong": True, "tasks": len(b.tasks)}


def m_shutdown(b, p):
    return {"stopping": True}


def m_tools(b, p):
    import shutil

    b.require_store()
    b._apply_tool_path()
    tools = {name: shutil.which(name) for name in ("ffmpeg", "ffprobe", "deno", "node")}
    return {
        "tools": tools,
        "ready": bool(tools["ffmpeg"] and tools["ffprobe"]),
        "js_runtime": tools["deno"] or tools["node"] or "",
        "tool_path": b.store.setting("tool_path", ""),
    }


def m_diagnostics(b, p):
    b.require_store()
    return b.start_task("doctor", {"action": "doctor"})


def m_jobs_list(b, p):
    store = b.require_store()
    include_removed = _get(p, "include_removed", bool, required=False, default=False)
    if not _get(p, "paged", bool, required=False, default=False):
        return {"jobs": [job_view(j, queue=True) for j in store.rows(include_removed=include_removed)]}

    # Freeze one ordered view per bridge. Offsets into live rows would skip
    # or duplicate jobs when the worker changes status between requests.
    cursor = _get(p, "cursor", str, required=False, default=None, max_len=64)
    if cursor is None:
        b.job_snapshot = None
        remaining = deque(store.rows(include_removed=include_removed))
    else:
        if not b.job_snapshot or b.job_snapshot[:2] != (cursor, include_removed):
            raise _invalid("Expired queue cursor. Refresh the queue.")
        remaining = b.job_snapshot[2]
        b.job_snapshot = None

    jobs = []
    used = 0
    while remaining and len(jobs) < 256:
        job = job_view(remaining[0], queue=True)
        size = len(json.dumps(job, ensure_ascii=True, separators=(",", ":"))) + 1
        if used + size > MAX_LINE:
            if not jobs:
                raise _invalid("Job exceeds the queue page limit.")
            break
        jobs.append(job)
        remaining.popleft()
        used += size
    result = {"jobs": jobs}
    if remaining:
        token = uuid.uuid4().hex
        b.job_snapshot = (token, include_removed, remaining)
        result["next"] = token
    return result


def m_jobs_add(b, p):
    store = b.require_store()
    refs = _get(p, "refs", list)
    if not refs or not all(isinstance(r, str) and r in b.candidates for r in refs):
        raise _invalid("Unknown candidate reference; inspect the URL again.")
    options = _options(_get(p, "options", dict))
    ids, added = [], 0
    for ref in refs:
        job_id, new = store.add(Candidate(**b.candidates[ref]), options)
        ids.append(job_id)
        added += bool(new)
    store.set_setting("options", options.public_dict())
    return {"ids": ids, "added": added, "existing": len(ids) - added}


def _store_call(method):
    def handler(b, p):
        store = b.require_store()
        ids = _ids(p)
        getattr(store, method)(ids)
        return {"count": len(ids)}

    return handler


def m_jobs_organize(b, p):
    store = b.require_store()
    ids = _ids(p)
    priority = _get(p, "priority", int, required=False)
    not_before = _get(p, "not_before", float, required=False)
    store.organize(ids, priority, not_before)
    return {"count": len(ids)}


def m_jobs_edit(b, p):
    store = b.require_store()
    store.edit(_job_id(p), _options(_get(p, "options", dict)))
    return {"ok": True}


def m_jobs_partials(b, p):
    from .maintenance import staging

    store = b.require_store()
    return {"partials": staging(store, _ids(p), delete=_get(p, "delete", bool, required=False, default=False))}


def m_queue_run(b, p):
    b.require_store()
    ids = _ids(p) if p.get("ids") is not None else None
    return b.start_task("run", {"action": "run", "db": str(b.db), "ids": ids, "auth": _auth(p)})


def m_queue_quick(b, p):
    b.require_store()
    options = _options(_get(p, "options", dict))
    b.store.set_setting("options", options.public_dict())
    request = {
        "action": "quick_download",
        "db": str(b.db),
        "urls": _urls(p),
        "options": options.public_dict(),
        "auth": _auth(p),
    }
    return b.start_task("quick_download", request)


def m_inspect(b, p):
    b.require_store()
    options = _options(_get(p, "options", dict, required=False, default={}))
    data = {**options.public_dict(), **_auth(p)}
    return b.start_task("inspect", {"action": "inspect", "urls": _urls(p), "options": data})


def m_task_cancel(b, p):
    task_id = _get(p, "task", str, max_len=40)
    with b.tasks_lock:
        task = b.tasks.get(task_id)
    if task:
        task.stop.set()
    return {"cancelled": bool(task)}


def m_tasks_list(b, p):
    with b.tasks_lock:
        return {"tasks": [{"task": t.id, "kind": t.kind} for t in b.tasks.values()]}


def _completed_jobs(b, ids):
    rows = [j for j in b.require_store().rows() if j["id"] in set(ids) and j["status"] == "completed"]
    if not rows:
        raise _invalid("Select completed library items.")
    return rows


def m_library_verify(b, p):
    return b.start_task("verify", {"action": "verify", "jobs": _completed_jobs(b, _ids(p))})


def m_library_export(b, p):
    from .library import export_library

    path = _path(p, "path")
    if Path(path).suffix.lower() not in (".json", ".csv"):
        raise _invalid("Export to a .json or .csv file.")
    return {"count": export_library(b.require_store().rows(), path), "path": path}


def m_library_collection(b, p):
    ids = [j["id"] for j in _completed_jobs(b, _ids(p))]
    destination = _path(p, "destination")
    return b.start_task(
        "export_collection", {"action": "export_collection", "db": str(b.db), "ids": ids, "destination": destination}
    )


def m_library_relink(b, p):
    ids = [j["id"] for j in _completed_jobs(b, _ids(p))]
    root = _path(p, "root", must_exist=True, directory=True)
    return b.start_task("relink", {"action": "relink", "db": str(b.db), "ids": ids, "root": root})


def m_library_import(b, p):
    b.require_store()
    root = _path(p, "root", must_exist=True, directory=True)
    return b.start_task("import_bundles", {"action": "import_bundles", "db": str(b.db), "root": root})


def m_media_info(b, p):
    from .library import bundle_files, playable

    job_id = _job_id(p)
    job = next((j for j in b.require_store().rows(include_removed=True) if j["id"] == job_id), None)
    if not job:
        raise BridgeError("not_found", "That item is no longer in the library.")
    info = {"job": job_view(job), "media": "", "files": [], "manifest": None, "error": ""}
    if job["status"] == "completed" and job["output"]:
        try:
            root, manifest = bundle_files(job)
            media = playable(job)
            info["media"] = str(media) if media else ""
            info["files"] = [
                {"name": f["name"], "bytes": f.get("bytes"), "sha256": f.get("sha256"), "path": str(root / f["name"])}
                for f in manifest.get("files", [])
            ]
            info["manifest"] = {
                k: manifest.get(k)
                for k in (
                    "title",
                    "creator",
                    "source_url",
                    "extractor",
                    "media_id",
                    "retrieved_at",
                    "rights_notes",
                    "duration",
                    "chapters",
                    "derived_from",
                )
                if k in manifest
            }
        except (OSError, ValueError, KeyError) as exc:
            info["error"] = redact(exc)
    info["markers"] = b.store.setting("markers:" + job_id, [0, 0])
    info["excerpts"] = b.store.setting("excerpts:" + job_id, [])
    return info


def m_media_clip(b, p):
    job_id = _job_id(p)
    start, end = _get(p, "start", float), _get(p, "end", float)
    if not 0 <= start < end:
        raise _invalid("Mark In must be before Mark Out.")
    request = {
        "action": "clip",
        "db": str(b.db),
        "job_id": job_id,
        "start": start,
        "end": end,
        "destination": _path(p, "destination"),
    }
    _completed_jobs(b, [job_id])
    return b.start_task("clip", request)


def m_media_transcribe(b, p):
    job_id = _job_id(p)
    _completed_jobs(b, [job_id])
    backend = _get(p, "backend", str, required=False, default="cpu")
    if backend not in ("cpu", "metal"):
        raise _invalid("backend must be cpu or metal")
    model = _get(p, "model", str, required=False, default="tiny")
    if model not in ("tiny", "base", "small"):
        raise _invalid("model must be tiny, base or small")
    request = {
        "action": "transcribe",
        "db": str(b.db),
        "job_id": job_id,
        "model": model,
        "allow_download": _get(p, "allow_download", bool, required=False, default=False),
        "backend": backend,
    }
    if backend == "metal":
        request["model_path"] = _path(p, "model_path", must_exist=True)
        b.store.set_setting("metal_model", request["model_path"])
    return b.start_task("transcribe", request)


def m_media_transcript(b, p):
    return {"transcript": b.require_store().transcript(_job_id(p))}


def m_media_correct(b, p):
    job_id = _job_id(p)
    segments = _get(p, "segments", list)
    clean = []
    for seg in segments[:20000]:
        if not isinstance(seg, dict):
            raise _invalid("segments must be objects")
        clean.append(
            {
                "start": float(seg.get("start", 0)),
                "end": float(seg.get("end", 0)),
                "text": str(seg.get("text", ""))[:10000],
            }
        )
    request = {
        "action": "correct_transcript",
        "db": str(b.db),
        "job_id": job_id,
        "revision": _get(p, "revision", str, max_len=512),
        "segments": clean,
    }
    _completed_jobs(b, [job_id])
    return b.start_task("correct_transcript", request)


def m_media_markers(b, p):
    store, job_id = b.require_store(), _job_id(p)
    mark_in, mark_out = _get(p, "in", float), _get(p, "out", float)
    if mark_in < 0 or mark_out < 0:
        raise _invalid("Markers must be positive.")
    store.set_setting("markers:" + job_id, [mark_in, mark_out])
    return {"ok": True}


def m_excerpt_save(b, p):
    store, job_id = b.require_store(), _job_id(p)
    name = _get(p, "name", str, max_len=200).strip()
    start, end = _get(p, "start", float), _get(p, "end", float)
    if not name or not 0 <= start < end:
        raise _invalid("Name the excerpt and mark a range first.")
    excerpts = store.setting("excerpts:" + job_id, [])
    excerpts.append({"name": name, "start": start, "end": end})
    store.set_setting("excerpts:" + job_id, excerpts)
    return {"excerpts": excerpts}


def m_excerpt_export(b, p):
    job_id = _job_id(p)
    _completed_jobs(b, [job_id])
    excerpts = b.store.setting("excerpts:" + job_id, [])
    if not excerpts:
        raise _invalid("Save at least one named excerpt first.")
    request = {
        "action": "export_excerpts",
        "db": str(b.db),
        "job_id": job_id,
        "excerpts": excerpts,
        "destination": _path(p, "destination"),
    }
    return b.start_task("export_excerpts", request)


def m_transcripts_search(b, p):
    store = b.require_store()
    query = _get(p, "query", str, max_len=500)
    job_id = _job_id(p) if p.get("id") else None
    words = _get(p, "words", bool, required=False, default=False)
    try:
        return {"results": store.search_transcripts(query, job_id=job_id, words=words)}
    except Exception as exc:
        raise _invalid("Search could not run: " + redact(exc)) from exc


def m_settings_get(b, p):
    store = b.require_store()
    keys = _get(p, "keys", list)
    if not all(isinstance(k, str) and k in SETTING_KEYS for k in keys):
        raise _invalid("Unknown setting")
    values = {k: store.setting(k) for k in keys}
    if values.get("options") is None and "options" in keys:
        values["options"] = Options().public_dict()
    return {"values": values}


def m_settings_set(b, p):
    store = b.require_store()
    key = _get(p, "key", str, max_len=40)
    if key not in SETTING_KEYS:
        raise _invalid("Unknown setting")
    value = p.get("value")
    if key == "options":
        value = _options(value).public_dict()
    elif key == "tool_path":
        value = _get(p, "value", str)
        if value and not Path(value).expanduser().is_dir():
            raise _invalid("The tools folder does not exist.")
        value = str(Path(value).expanduser()) if value else ""
    elif key in ("notifications", "auto_run", "onboarded"):
        value = _get(p, "value", bool)
    elif key in ("metal_model", "theme"):
        value = _get(p, "value", str)
    store.set_setting(key, value)
    if key == "tool_path":
        b._apply_tool_path()
    return {"ok": True}


def m_profiles_list(b, p):
    from .engine import default_profiles

    store = b.require_store()
    profiles = store.setting("profiles")
    if profiles is None:
        profiles = default_profiles()
        store.set_setting("profiles", profiles)
    return {"profiles": profiles}


def m_profiles_save(b, p):
    store = b.require_store()
    name = _get(p, "name", str, max_len=80).strip()
    if not name:
        raise _invalid("Name the profile.")
    profiles = store.setting("profiles", {})
    profiles[name] = _options(_get(p, "options", dict)).public_dict()
    store.set_setting("profiles", profiles)
    return {"profiles": profiles}


def m_profiles_delete(b, p):
    store = b.require_store()
    profiles = store.setting("profiles", {})
    profiles.pop(_get(p, "name", str, max_len=80), None)
    store.set_setting("profiles", profiles)
    return {"profiles": profiles}


def m_watches_list(b, p):
    store = b.require_store()
    watches = store.setting("watched_sources", [])
    return {
        "watches": [
            {
                **w,
                "result": store.setting("watch_result:" + w["url"]),
                "last": store.setting("watch_last:" + w["url"], 0),
            }
            for w in watches
        ]
    }


def m_watches_add(b, p):
    store = b.require_store()
    url = _urls({"urls": [_get(p, "url", str)]})[0]
    minutes = _get(p, "minutes", int)
    if not 15 <= minutes <= 10080:
        raise _invalid("Check interval must be 15 minutes to 7 days.")
    watches = store.setting("watched_sources", [])
    if len(watches) >= 25 or any(w["url"] == url for w in watches):
        raise _invalid("Source already exists or the 25-source limit has been reached.")
    watches.append({"url": url, "minutes": minutes, "options": _options(_get(p, "options", dict)).public_dict()})
    store.set_setting("watched_sources", watches)
    return m_watches_list(b, p)


def m_watches_remove(b, p):
    store = b.require_store()
    url = _get(p, "url", str)
    store.set_setting("watched_sources", [w for w in store.setting("watched_sources", []) if w["url"] != url])
    return m_watches_list(b, p)


def m_backup_create(b, p):
    return {"path": b.require_store().backup(_path(p, "path"))}


def m_backup_restore(b, p):
    from .maintenance import restore_backup

    b.require_store()
    return {"path": restore_backup(_path(p, "source", must_exist=True), _path(p, "target"))}


def m_support_export(b, p):
    path = Path(_path(p, "path"))
    payload = public_data(
        {
            "engine_version": __version__,
            "diagnostics": _get(p, "diagnostics", dict, required=False, default={}),
            "activity": _get(p, "activity", str, required=False, default="", max_len=1024 * 1024),
        }
    )
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return {"path": str(path)}


def m_background_status(b, p):
    from . import background

    agent = Path.home() / "Library/LaunchAgents" / (background.LABEL + ".plist")
    return {"enabled": agent.exists(), "legacy_active": background.legacy_agent_active(), "label": background.LABEL}


def m_background_set(b, p):
    from . import background

    store = b.require_store()
    if _get(p, "enabled", bool):
        # In the app bundle sys.executable is the embedded engine, which handles --background-queue.
        background.install(store.path)
    else:
        background.disable()
    return m_background_status(b, p)


def m_background_disable_legacy(b, p):
    from . import background

    background.disable_legacy_agent()
    return m_background_status(b, p)


def m_thumbnail(b, p):
    """Fetch a candidate's or job's thumbnail inside the engine so (possibly signed) URLs never leave it."""
    import requests

    ref = _get(p, "ref", str, max_len=80)
    if ref in b.candidates:
        url = b.candidates[ref].get("thumbnail") or ""
    else:
        job = next((j for j in b.require_store().rows(include_removed=True) if j["id"] == ref), None)
        url = (job or {}).get("candidate", {}).get("thumbnail") or ""
    if not url.startswith(("https://", "http://")):
        return {"data": ""}
    with requests.get(url, timeout=8, stream=True, headers={"User-Agent": "VideoShadows/" + __version__}) as resp:
        resp.raise_for_status()
        data = b""
        for chunk in resp.iter_content(65536):
            data += chunk
            if len(data) > 2 * 1024 * 1024:
                return {"data": ""}
    return {"data": base64.b64encode(data).decode("ascii"), "type": resp.headers.get("Content-Type", "")}


METHODS = {
    "hello": m_hello,
    "ping": m_ping,
    "shutdown": m_shutdown,
    "tools.status": m_tools,
    "diagnostics.run": m_diagnostics,
    "jobs.list": m_jobs_list,
    "jobs.add": m_jobs_add,
    "jobs.retry": _store_call("retry"),
    "jobs.remove": _store_call("remove"),
    "jobs.restore": _store_call("restore"),
    "jobs.organize": m_jobs_organize,
    "jobs.edit": m_jobs_edit,
    "jobs.partials": m_jobs_partials,
    "queue.run": m_queue_run,
    "queue.quick": m_queue_quick,
    "inspect": m_inspect,
    "task.cancel": m_task_cancel,
    "tasks.list": m_tasks_list,
    "library.verify": m_library_verify,
    "library.export": m_library_export,
    "library.export_collection": m_library_collection,
    "library.relink": m_library_relink,
    "library.import": m_library_import,
    "media.info": m_media_info,
    "media.clip": m_media_clip,
    "media.transcribe": m_media_transcribe,
    "media.transcript": m_media_transcript,
    "media.correct_transcript": m_media_correct,
    "media.markers": m_media_markers,
    "media.excerpt_save": m_excerpt_save,
    "media.excerpts_export": m_excerpt_export,
    "transcripts.search": m_transcripts_search,
    "settings.get": m_settings_get,
    "settings.set": m_settings_set,
    "profiles.list": m_profiles_list,
    "profiles.save": m_profiles_save,
    "profiles.delete": m_profiles_delete,
    "watches.list": m_watches_list,
    "watches.add": m_watches_add,
    "watches.remove": m_watches_remove,
    "backup.create": m_backup_create,
    "backup.restore": m_backup_restore,
    "support.export": m_support_export,
    "background.status": m_background_status,
    "background.set": m_background_set,
    "background.disable_legacy": m_background_disable_legacy,
    "thumbnail": m_thumbnail,
}


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(description="VideoShadows engine bridge (JSON lines on stdin/stdout)")
    parser.add_argument("--db", help="Use this queue database instead of the default library (no migration)")
    args = parser.parse_args(argv)
    # Protocol owns the real stdout; anything else printing to fd 1 (libraries, warnings) goes to stderr.
    protocol_out = os.fdopen(os.dup(1), "w", encoding="utf-8", buffering=1)
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    bridge = Bridge(protocol_out, db=args.db)

    def on_term(signum, frame):
        bridge.shutdown()
        os._exit(0)

    signal.signal(signal.SIGTERM, on_term)
    stdin = open(sys.stdin.fileno(), "r", encoding="utf-8", errors="replace", closefd=False)
    bridge.event("engine.started", version=__version__, protocol=PROTOCOL)
    try:
        bridge.serve(stdin)
    finally:
        bridge.shutdown()
        protocol_out.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
