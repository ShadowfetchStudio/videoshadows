"""Performance, security, workflow, and Apple-native UI tests for the 2.7.0 release."""

import json
import time
from unittest.mock import patch

import pytest
from PySide6.QtWidgets import QApplication

from videoshadows.app import MainWindow
from videoshadows.library import bundle_files
from videoshadows.models import Candidate, Options
from videoshadows.runtime import read_safe_json


def test_in_memory_filter_cache_avoids_redundant_sqlite_reads(qtbot, tmp_path):
    win = MainWindow(tmp_path / "queue.sqlite3")
    qtbot.addWidget(win)
    opt = Options(destination=str(tmp_path / "media"))
    for i in range(50):
        win.store.add(Candidate(f"https://example.org/v{i}", title=f"Episode {i}"), opt)
    win.refresh_jobs()
    with patch.object(win.store, "rows", wraps=win.store.rows) as spy:
        win.search.setText("Episode 42")
        win.search.setText("Episode 7")
        win.search.setText("")
        assert spy.call_count == 0
    assert win.jobs.rowCount() == 50
    win.close()


def test_read_safe_json_and_bundle_files_reject_symlinks_and_oversized(tmp_path):
    target = tmp_path / "real.json"
    target.write_text('{"job_id":"abc","files":[]}', encoding="utf-8")
    link = tmp_path / "manifest.json"
    link.symlink_to(target)
    with pytest.raises(ValueError, match="Unsafe"):
        read_safe_json(link, 1024)
    with pytest.raises(ValueError, match="Unsafe"):
        bundle_files({"id": "abc", "output": str(tmp_path)})

    big = tmp_path / "big.json"
    big.write_text("x" * 2048, encoding="utf-8")
    with pytest.raises(ValueError, match="Unsafe"):
        read_safe_json(big, 1024)


def test_clipboard_paste_is_size_bounded(qtbot, tmp_path):
    win = MainWindow(tmp_path / "queue.sqlite3")
    qtbot.addWidget(win)
    QApplication.clipboard().setText("https://example.org/a\n" + "x" * (1024 * 1024 + 5000))
    win.paste_urls()
    assert len(win.urls.toPlainText()) <= 1024 * 1024
    win.close()


def test_apple_themes_sidebar_nav_and_empty_states(qtbot, tmp_path):
    win = MainWindow(tmp_path / "queue.sqlite3")
    qtbot.addWidget(win)
    assert win.jobs._empty_box.isHidden() is False
    assert win.library._empty_box.isHidden() is False

    for theme, marker in (("Dark", "#1C1C1E"), ("Light", "#F5F5F7")):
        win.theme.setCurrentText(theme)
        assert marker in win.styleSheet()
    win.theme.setCurrentText("System")
    assert "#0A84FF" in win.styleSheet() or "#007AFF" in win.styleSheet()

    for idx in range(4):
        win.tabs.setCurrentIndex(idx)
        assert win.tabs.currentIndex() == idx
        assert win.tabs._nav_buttons[idx].property("active") == "true"
    win.close()


def test_stress_1000_jobs_filter_and_paging(qtbot, tmp_path):
    win = MainWindow(tmp_path / "queue.sqlite3")
    qtbot.addWidget(win)
    opt = Options(destination=str(tmp_path / "media"))
    now = time.time()
    with win.store.db:
        win.store.db.executemany(
            "INSERT INTO jobs(id,identity,candidate,options,status,created,updated) VALUES(?,?,?,?,?,?,?)",
            [
                (
                    f"job-{i}",
                    f"id-{i}",
                    json.dumps(Candidate(f"https://example.org/{i}", title=f"Clip {i}").to_dict()),
                    json.dumps(opt.public_dict()),
                    "queued",
                    now + i * 0.001,
                    now + i * 0.001,
                )
                for i in range(1000)
            ],
        )
    win.refresh_jobs()
    assert win.jobs.rowCount() == 1000
    assert win.jobs.pager.isHidden() is False
    assert len(win.jobs._slots) == 100
    t0 = time.perf_counter()
    win.search.setText("Clip 999")
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert win.jobs.rowCount() == 1
    assert win.jobs.pager.isHidden() is True
    assert elapsed_ms < 250
    win.close()
