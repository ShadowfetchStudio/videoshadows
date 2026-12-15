import os
import shutil
import subprocess
import tempfile
import threading
from functools import partial
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest
from playwright.sync_api import sync_playwright

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# Never let a test (or first-launch migration) see the owner's real VideoBot/VideoShadows library or
# preferences: every test run gets a throwaway HOME. Playwright's default browser cache lives under HOME,
# so keep pointing at the real one unless the bundled-browser mode is already selected.
_real_browsers = Path.home() / "Library/Caches/ms-playwright"
if "PLAYWRIGHT_BROWSERS_PATH" not in os.environ:
    import playwright

    _bundled_browsers = Path(playwright.__file__).parent / "driver/package/.local-browsers"
    if _real_browsers.is_dir():
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(_real_browsers)
    elif _bundled_browsers.is_dir():
        # Browsers installed with PLAYWRIGHT_BROWSERS_PATH=0 live inside the package; keep using them.
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = "0"
os.environ["HOME"] = tempfile.mkdtemp(prefix="videoshadows-test-home-")
for _key in ("VIDEOSHADOWS_HOME", "VIDEOBOT_HOME", "VIDEOSHADOWS_SKIP_MIGRATION"):
    os.environ.pop(_key, None)
# defaults(1) ignores HOME: subprocesses (e.g. run.py smoke launches) must not copy real preferences.
os.environ["VIDEOSHADOWS_SKIP_PREFERENCES_MIGRATION"] = "1"


@pytest.fixture(autouse=True)
def _no_real_preference_domains(monkeypatch):
    """In-process code must pass a fake runner; reaching the real defaults(1) fails the test."""
    from videoshadows import migration

    def guard(cmd, *args, **kwargs):
        raise AssertionError(f"test tried to run the real preferences tool: {cmd}")

    monkeypatch.setattr(migration, "_default_runner", guard)


for _key in ("NO_PROXY", "no_proxy"):
    _existing = [item.strip() for item in os.environ.get(_key, "").split(",") if item.strip()]
    for _host in ("127.0.0.1", "localhost"):
        if _host not in _existing:
            _existing.append(_host)
    os.environ[_key] = ",".join(_existing)


@pytest.fixture
def media_site(tmp_path):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("FFmpeg/ffprobe required")
    web = tmp_path / "web"
    web.mkdir()
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=blue:s=160x120:d=1",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(web / "tiny.mp4"),
        ],
        check=True,
    )
    (web / "single.html").write_text('<title>Small but valid</title><video src="/tiny.mp4"></video>')
    (web / "gallery.html").write_text('<div class="card"><a href="/single.html">A video</a></div>')

    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(web)))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}", web
    server.shutdown()
    server.server_close()
    thread.join()


@pytest.fixture
def browser():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        yield browser
        browser.close()
