"""VideoShadows desktop: inspect, select, queue, recover."""

from collections import OrderedDict
from dataclasses import asdict
import json
import os
from pathlib import Path
import shutil
import sys
import time

from PySide6.QtCore import QDateTime, QSignalBlocker, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QFont,
    QIcon,
    QImageReader,
    QKeySequence,
    QPalette,
    QPixmap,
    QShortcut,
)
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDateTimeEdit,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QSystemTrayIcon,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import delete

from . import __version__
from .engine import default_profiles
from .library import export_library
from .models import Candidate, Options
from .runtime import configure_tool_path, public_data, redact
from .storage import Store
from .table import StableTable
from .worker import TaskWorker


def _build_style(p):
    return f"""
QWidget {{
    background: {p["bg"]};
    color: {p["fg"]};
    font-family: ".AppleSystemUIFont", "SF Pro Text", "Helvetica Neue", sans-serif;
    font-size: 13px;
}}
QMainWindow, QScrollArea, QStackedWidget {{ background: {p["bg"]}; border: 0; }}
QLabel, QCheckBox {{ background: transparent; }}
QFrame#sidebar {{
    background: {p["side"]};
    border: 0;
    border-right: 1px solid {p["sep"]};
}}
QFrame#sidebar QWidget {{ background: transparent; }}
QLabel#brandTitle {{
    font-size: 18px;
    font-weight: 700;
    letter-spacing: -0.4px;
    color: {p["fg"]};
}}
QLabel#versionPill {{
    background: {p["pill"]};
    color: {p["muted"]};
    border-radius: 9px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}}
QLabel#pageTitle {{
    font-size: 21px;
    font-weight: 700;
    letter-spacing: -0.4px;
    color: {p["fg"]};
}}
QLabel#sectionCaption {{
    font-size: 11px;
    font-weight: 600;
    color: {p["muted"]};
    letter-spacing: 0.4px;
}}
QLabel#muted {{ color: {p["muted"]}; }}
QLabel#emptyTitle {{ font-size: 15px; font-weight: 600; color: {p["fg"]}; }}
QLabel#rowTitle {{ font-size: 13px; font-weight: 600; color: {p["fg"]}; }}
QLabel#rowSub {{ font-size: 12px; color: {p["muted"]}; }}
QLabel#statusBadge {{
    border-radius: 9px;
    padding: 2px 9px;
    font-size: 11px;
    font-weight: 600;
}}
QLabel#statusBadge[kind="queued"] {{ background: {p["b_q_bg"]}; color: {p["b_q_fg"]}; }}
QLabel#statusBadge[kind="running"] {{ background: {p["b_r_bg"]}; color: {p["b_r_fg"]}; }}
QLabel#statusBadge[kind="completed"] {{ background: {p["b_ok_bg"]}; color: {p["b_ok_fg"]}; }}
QLabel#statusBadge[kind="failed"] {{ background: {p["b_err_bg"]}; color: {p["b_err_fg"]}; }}
QLabel#statusBadge[kind="cancelled"] {{ background: {p["pill"]}; color: {p["muted"]}; }}
QLabel#statusBadge[kind="project"] {{ background: {p["b_r_bg"]}; color: {p["b_r_fg"]}; }}
QPushButton#navBtn {{
    background: transparent;
    color: {p["fg"]};
    border: 0;
    border-radius: 8px;
    padding: 8px 11px;
    text-align: left;
    font-size: 13px;
    font-weight: 500;
}}
QPushButton#navBtn:hover {{ background: {p["nav_h"]}; }}
QPushButton#navBtn[active="true"] {{
    background: {p["pri"]};
    color: #ffffff;
    font-weight: 600;
}}
QPushButton#statusPill {{
    background: {p["card"]};
    color: {p["fg"]};
    border: 1px solid {p["sep"]};
    border-radius: 9px;
    padding: 7px 10px;
    text-align: left;
    font-size: 12px;
    font-weight: 500;
}}
QPushButton#statusPill:hover {{ background: {p["btn_h"]}; }}
QPushButton#linkBtn {{
    background: transparent;
    color: {p["muted"]};
    border: 0;
    padding: 4px 10px;
    text-align: left;
    font-size: 12px;
}}
QPushButton#linkBtn:hover {{ color: {p["fg"]}; }}
QFrame#quickBar, QFrame#previewCard, QFrame#editBanner {{
    background: {p["card"]};
    border: 1px solid {p["sep"]};
    border-radius: 12px;
}}
QFrame#editBanner {{
    background: {p["b_r_bg"]};
    border: 1px solid {p["pri"]};
}}
QFrame#statusStrip {{
    background: {p["side"]};
    border: 0;
    border-top: 1px solid {p["sep"]};
}}
QFrame#statusStrip QWidget {{ background: transparent; }}
QFrame#listRow {{
    background: {p["card"]};
    border: 1px solid {p["sep"]};
    border-radius: 10px;
}}
QFrame#listRow:hover {{ border-color: {p["inp_h"]}; }}
QFrame#listRow[selected="true"] {{
    background: {p["sel_bg"]};
    border: 1px solid {p["pri"]};
}}
QWidget#listCanvas, QWidget#emptyState {{ background: transparent; }}
QScrollArea#listScroll {{ background: transparent; border: 0; }}
QGroupBox {{
    background: {p["card"]};
    border: 1px solid {p["sep"]};
    border-radius: 12px;
    margin-top: 18px;
    padding: 16px 14px 14px;
    font-weight: 600;
    font-size: 13px;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: {p["muted"]};
    font-size: 12px;
    font-weight: 600;
}}
QPushButton {{
    background: {p["btn"]};
    color: {p["fg"]};
    border: 1px solid {p["btn_b"]};
    border-radius: 8px;
    padding: 6px 13px;
    font-weight: 500;
}}
QPushButton:hover {{ background: {p["btn_h"]}; border-color: {p["inp_h"]}; }}
QPushButton:pressed {{ background: {p["btn_p"]}; }}
QPushButton:disabled {{ color: {p["dis_fg"]}; background: {p["dis_bg"]}; border-color: {p["dis_b"]}; }}
QPushButton#primary {{
    background: {p["pri"]};
    color: #ffffff;
    border: 1px solid {p["pri"]};
    font-weight: 600;
}}
QPushButton#primary:hover {{ background: {p["pri_h"]}; border-color: {p["pri_h"]}; }}
QPushButton#primary:pressed {{ background: {p["pri_p"]}; }}
QPushButton#primary:disabled {{ background: {p["pri_d"]}; color: {p["pri_dfg"]}; border-color: {p["pri_d"]}; }}
QPushButton#accent {{
    background: {p["acc"]};
    color: {p["acc_fg"]};
    border: 1px solid {p["acc_b"]};
    font-weight: 600;
}}
QPushButton#accent:hover {{ background: {p["acc_h"]}; }}
QPushButton#accent:disabled {{ background: {p["dis_bg"]}; color: {p["dis_fg"]}; border-color: {p["dis_b"]}; }}
QLineEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox, QDateTimeEdit {{
    background: {p["inp"]};
    color: {p["fg"]};
    border: 1px solid {p["sep"]};
    border-radius: 8px;
    padding: 6px 10px;
    selection-background-color: {p["pri"]};
    selection-color: #ffffff;
}}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
    border: 1.5px solid {p["pri"]};
}}
QTableWidget, QListWidget {{
    background: {p["card"]};
    alternate-background-color: {p["alt"]};
    color: {p["fg"]};
    border: 1px solid {p["sep"]};
    border-radius: 10px;
    outline: 0;
    selection-background-color: {p["sel_bg"]};
    selection-color: {p["fg"]};
}}
QHeaderView::section {{
    background: {p["hdr"]};
    color: {p["muted"]};
    padding: 8px 10px;
    border: 0;
    border-bottom: 1px solid {p["sep"]};
    font-size: 12px;
    font-weight: 600;
}}
QTableWidget::item {{ padding: 6px 8px; border-bottom: 1px solid {p["row_sep"]}; }}
QTableWidget::item:selected {{ background: {p["sel_bg"]}; color: {p["fg"]}; }}
QProgressBar {{
    background: {p["pill"]};
    border: 0;
    border-radius: 3px;
    min-height: 6px;
    max-height: 6px;
    text-align: center;
}}
QProgressBar::chunk {{ background: {p["pri"]}; border-radius: 3px; }}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border: 1.5px solid {p["chk_b"]};
    border-radius: 5px;
    background: {p["inp"]};
}}
QCheckBox::indicator:checked {{
    background: {p["pri"]};
    border-color: {p["pri"]};
}}
QLabel#thumbBox {{
    background: {p["side"]};
    border: 1px solid {p["sep"]};
    border-radius: 8px;
    color: {p["muted"]};
    font-size: 12px;
}}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {p["scr"]}; border-radius: 4px; min-height: 28px; }}
QScrollBar::handle:vertical:hover {{ background: {p["scr_h"]}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
"""


_PALETTE_KEYS = (
    "bg side card sep row_sep fg muted pill nav_h "
    "btn btn_b btn_h btn_p inp inp_h alt hdr sel_bg "
    "dis_fg dis_bg dis_b pri pri_h pri_p pri_d pri_dfg "
    "acc acc_fg acc_b acc_h chk_b scr scr_h "
    "b_q_bg b_q_fg b_r_bg b_r_fg b_ok_bg b_ok_fg b_err_bg b_err_fg"
).split()


def _palette(vals):
    return _build_style(dict(zip(_PALETTE_KEYS, vals.split())))


STYLE = _palette(
    "#1C1C1E #232326 #28282B #38383A #2F2F32 #F5F5F7 #98989D #323236 #2F2F33 "
    "#323236 #444448 #3D3D42 #2A2A2E #1F1F22 #545458 #2C2C2F #232326 #152A44 "
    "#636366 #262629 #323236 #0A84FF #2997FF #0071E3 #1E334D #7088A8 "
    "#163526 #32D74B #22543B #1D4531 #5A5A5E #48484A #636366 "
    "#3A2B14 #FFD60A #152A44 #64D2FF #163526 #30D158 #3D1A1C #FF6961"
)

LIGHT_STYLE = _palette(
    "#F5F5F7 #ECECEF #FFFFFF #DCDCE0 #EFEFF2 #1D1D1F #6E6E73 #E5E5EA #E1E1E6 "
    "#FFFFFF #D2D2D7 #F2F2F7 #E5E5EA #FFFFFF #AEAEB2 #FAFAFC #F5F5F7 #E8F2FF "
    "#AEAEB2 #F2F2F7 #E5E5EA #007AFF #0071EB #0062CC #B5D6FF #FFFFFF "
    "#E9F8EE #1B7A37 #B7E4C7 #DCF3E4 #C7C7CC #C7C7CC #AEAEB2 "
    "#FFF4E5 #B25000 #E8F2FF #0066CC #E9F8EE #1B7A37 #FFECEE #C91C22"
)


def _format_duration(seconds):
    if not seconds:
        return "—"
    total = int(round(seconds))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


class _NavStack(QStackedWidget):
    """QStackedWidget with QTabWidget-compatible helpers for sidebar navigation."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._nav_buttons: list[QPushButton] = []
        self._base_titles: list[str] = []
        self.currentChanged.connect(self._sync_nav)

    def bind_nav(self, button: QPushButton, base_title: str):
        idx = len(self._nav_buttons)
        self._nav_buttons.append(button)
        self._base_titles.append(base_title)
        button.clicked.connect(lambda _=False, i=idx: self.setCurrentIndex(i))
        self._sync_nav(self.currentIndex())

    def addTab(self, widget, label):
        return self.addWidget(widget)

    def setTabText(self, index: int, text: str):
        if 0 <= index < len(self._nav_buttons):
            self._nav_buttons[index].setText(text)

    def _sync_nav(self, index: int):
        for i, btn in enumerate(self._nav_buttons):
            active = "true" if i == index else "false"
            if btn.property("active") != active:
                btn.setProperty("active", active)
                btn.style().unpolish(btn)
                btn.style().polish(btn)


class MainWindow(QMainWindow):
    def __init__(self, db_path=None):
        super().__init__()
        self.setWindowTitle(f"VideoShadows {__version__}")
        self.setWindowIcon(QIcon(str(Path(__file__).parent / "assets/videoshadows.png")))
        self.setFont(QFont(".AppleSystemUIFont", 13))
        self.setMinimumSize(880, 620)
        self._store_closed = self.closing = False
        self.store = Store(db_path)
        self.store.recover()
        self.worker = self._thumbnail_reply = self._tools_cache = self._jobs_fp = self._db_fp = self.editing_job = (
            self.last_report
        ) = None
        self.action_buttons, self.candidates, self.checked_rows = {}, [], set()
        self._thumb_cache, self.last_removed, self.failed_urls = OrderedDict(), [], []
        self.network = QNetworkAccessManager(self)
        QImageReader.setAllocationLimit(32)
        self._build()
        self._load_options(self.store.setting("options", Options().public_dict()))
        if self.store.setting("profiles") is None:
            self.store.set_setting("profiles", default_profiles())
        self._refresh_profiles()
        self.refresh_jobs()
        self.theme.setCurrentText(self.store.setting("theme", "System"))
        self.apply_theme()
        self.tool_path.setText(self.store.setting("tool_path", ""))
        self.set_tool_path()
        self.scheduler = QTimer(self, interval=5000)
        self.scheduler.timeout.connect(self.scheduler_tick)
        self.scheduler.start()
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        shortcuts = [
            ("Ctrl+L", self.focus_urls),
            ("Ctrl+Return", self.inspect),
            ("Ctrl+R", self.run_queue),
            ("Ctrl+F", self.focus_search),
            ("Escape", self.stop),
            *((f"Ctrl+{i + 1}", lambda idx=i: self.tabs.setCurrentIndex(idx)) for i in range(4)),
        ]
        for seq, cb in shortcuts:
            QShortcut(QKeySequence(seq), self).activated.connect(cb)
        self.status.setText("Ready")
        self.setAcceptDrops(True)
        size = self.store.setting("window_size", [1120, 740])
        area = self.screen().availableGeometry()
        self.resize(min(size[0], area.width() - 40), min(size[1], area.height() - 60))

    def _combo(self, items):
        box = QComboBox()
        box.addItems(items)
        return box

    def _spin(self, lo, hi, *, dbl=False, suffix="", special=""):
        box = QDoubleSpinBox() if dbl else QSpinBox()
        box.setRange(lo, hi)
        if suffix:
            box.setSuffix(suffix)
        if special:
            box.setSpecialValueText(special)
        return box

    def _line(self, placeholder="", max_len=0):
        edit = QLineEdit()
        if placeholder:
            edit.setPlaceholderText(placeholder)
        if max_len:
            edit.setMaxLength(max_len)
        return edit

    def _hbox(self, *widgets, stretch=False, spacing=8):
        row = QHBoxLayout()
        row.setSpacing(spacing)
        for w in widgets:
            row.addWidget(w)
        if stretch:
            row.addStretch()
        return row

    def _label(self, text="", *, muted=False, wrap=False, plain=False, obj=""):
        lbl = QLabel(text)
        if muted or obj:
            lbl.setObjectName("muted" if muted else obj)
        if wrap:
            lbl.setWordWrap(True)
        if plain:
            lbl.setTextFormat(Qt.TextFormat.PlainText)
        return lbl

    def _scroll(self, widget, min_w=0, no_hbar=False):
        area = QScrollArea(widgetResizable=True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        if min_w:
            area.setMinimumWidth(min_w)
        if no_hbar:
            area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setWidget(widget)
        return area

    def _form_group(self, title, rows):
        group = QGroupBox(title)
        form = QFormLayout(group)
        form.setVerticalSpacing(10)
        form.setHorizontalSpacing(14)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        for row in rows:
            if isinstance(row, tuple) and len(row) == 3:
                attr, lbl, w = row
                setattr(self, attr, w)
                form.addRow(lbl, w) if lbl else form.addRow(w)
            elif isinstance(row, tuple):
                form.addRow(*row)
            else:
                form.addRow(row)
        return group

    def _buttons(self, *items, stretch=False, spacing=8):
        return self._hbox(
            *(self.button(*x) if isinstance(x, tuple) else x for x in items), stretch=stretch, spacing=spacing
        )

    def _exec_dialog(self, dialog):
        res = dialog.exec()
        dialog.deleteLater()
        return res

    def _abort_thumb(self):
        if self._thumbnail_reply:
            reply, self._thumbnail_reply = self._thumbnail_reply, None
            reply.abort()

    def button(self, text, action, primary=False, accent=False):
        button = QPushButton(text)
        button.clicked.connect(action)
        self.action_buttons.setdefault(getattr(action, "__name__", text), []).append(button)
        if primary or accent:
            button.setObjectName("primary" if primary else "accent")
        return button

    def _search_table(self, placeholder, headers):
        search = self._line(placeholder)
        search.setClearButtonEnabled(True)
        search.textChanged.connect(self.refresh_jobs)
        summary = self._label(muted=True, wrap=True)
        table = StableTable(len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.selectionModel().selectionChanged.connect(self.update_actions)
        return search, summary, table

    def _build(self):
        shell = QWidget()
        root = QHBoxLayout(shell)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Left macOS Sidebar
        sidebar = QFrame(objectName="sidebar")
        sidebar.setFixedWidth(212)
        sb = QVBoxLayout(sidebar)
        sb.setContentsMargins(14, 18, 14, 14)
        sb.setSpacing(6)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(8)
        brand_row.addWidget(self._label("VideoShadows", obj="brandTitle"))
        brand_row.addWidget(self._label(__version__.rsplit(".", 1)[0], obj="versionPill"))
        brand_row.addStretch()
        sb.addLayout(brand_row)
        sb.addSpacing(12)

        self.tabs = _NavStack()
        for label in ("Add Sources", "Queue", "Library", "Settings"):
            nav_btn = QPushButton(label, objectName="navBtn")
            nav_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self.tabs.bind_nav(nav_btn, label)
            sb.addWidget(nav_btn)

        sb.addStretch()

        self.readiness = QPushButton("Checking tools…", objectName="statusPill")
        self.readiness.setCursor(Qt.CursorShape.PointingHandCursor)
        self.readiness.setToolTip("Click to run full media tool & browser diagnostics")
        self.readiness.clicked.connect(self.show_diagnostics)
        self.action_buttons.setdefault("show_diagnostics", []).append(self.readiness)
        sb.addWidget(self.readiness)

        help_btn = QPushButton("Documentation && Help", objectName="linkBtn")
        help_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        help_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("https://github.com/ShadowfetchStudio/videoshadows#readme"))
        )
        sb.addWidget(help_btn)
        root.addWidget(sidebar)

        # Right Main Content + Slim Footer
        main_pane = QWidget(objectName="mainPane")
        main_layout = QVBoxLayout(main_pane)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # --- Page 0: Add Sources ---
        discover = QWidget()
        d = QVBoxLayout(discover)
        d.setContentsMargins(24, 20, 24, 16)
        d.setSpacing(12)

        add_hdr = QHBoxLayout()
        add_hdr.setSpacing(10)
        add_hdr.addWidget(self._label("Add Sources", obj="pageTitle"))
        add_hdr.addStretch()
        self.quick_profile = QComboBox(
            accessibleName="Quick output profile", placeholderText="Preset…", minimumWidth=150
        )
        self.quick_profile.activated.connect(self.apply_quick_profile)
        add_hdr.addWidget(self.quick_profile)
        add_hdr.addWidget(self.button("Folder…", self.browse_destination))
        add_hdr.addWidget(self.button("Options", lambda: self.tabs.setCurrentIndex(3)))
        d.addLayout(add_hdr)

        self.output_summary = self._label(muted=True)
        d.addWidget(self.output_summary)

        self.urls = QPlainTextEdit(
            placeholderText="Paste or drop video, playlist, channel, or gallery URLs — one per line",
            maximumHeight=78,
        )
        d.addWidget(self.urls)

        self.inspect_btn = self.button("Inspect URLs", self.inspect, True)
        self.quick_dl_btn = self.button("Quick Download", self.quick_download, accent=True)
        self.quick_dl_btn.setToolTip("Inspect, queue, and download immediately using the active preset")
        self.retry_urls_btn = self.button("Review Failed", self.retry_inspection)
        self.checked_count = self._label(muted=True)
        toolbar = self._buttons(
            self.inspect_btn,
            self.quick_dl_btn,
            ("Paste", self.paste_urls),
            ("Import…", self.import_urls),
            ("Clear", self.urls.clear),
            self.retry_urls_btn,
            stretch=True,
        )
        for w in (
            self.checked_count,
            self.button("All", lambda: self.select_all(True)),
            self.button("None", lambda: self.select_all(False)),
        ):
            toolbar.addWidget(w)
        d.addLayout(toolbar)

        self.preview = QTableWidget(0, 5)
        self.preview.setHorizontalHeaderLabels(["Save", "Title / Source", "Duration", "Formats", "Creator"])
        self.preview.verticalHeader().setVisible(False)
        self.preview.setShowGrid(False)
        self.preview.setAlternatingRowColors(True)
        self.preview.verticalHeader().setDefaultSectionSize(34)
        self.preview.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for col, width in ((0, 52), (2, 76), (3, 150), (4, 130)):
            self.preview.setColumnWidth(col, width)
        self.preview.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.preview.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.preview.itemSelectionChanged.connect(self.preview_selected)
        self.preview.itemChanged.connect(self.preview_item_changed)
        d.addWidget(self.preview, 1)

        preview_card = QFrame(objectName="previewCard")
        detail = QHBoxLayout(preview_card)
        detail.setContentsMargins(12, 10, 12, 10)
        detail.setSpacing(14)
        self.thumb = self._label("Preview", obj="thumbBox")
        self.thumb.setFixedSize(144, 81)
        self.thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.details = self._label(
            "Paste links above to inspect and choose formats, or use Quick Download for one-step capture.",
            wrap=True,
            plain=True,
        )
        detail.addWidget(self.thumb)
        detail.addWidget(self.details, 1)
        action_col = QVBoxLayout(spacing=6)
        self.download_btn = self.button("Download Selected", self.download_selected, True)
        self.queue_btn = self.button("Queue for Later", self.queue_selected)
        action_col.addWidget(self.download_btn)
        action_col.addWidget(self.queue_btn)
        action_col.addStretch()
        detail.addLayout(action_col)
        d.addWidget(preview_card)
        self.urls.textChanged.connect(self.update_actions)
        self.tabs.addTab(discover, "Add Sources")

        # --- Page 1: Queue ---
        queue = QWidget()
        q = QVBoxLayout(queue)
        q.setContentsMargins(24, 20, 24, 16)
        q.setSpacing(12)
        self.search, self.queue_summary, self.jobs = self._search_table(
            "Search queue…",
            ["Title", "Status", "Tries", "Output / error", "ID", "Priority", "Scheduled"],
        )
        self.jobs.set_empty_state(
            "Your queue is clear",
            "Add URLs from Add Sources to inspect and queue downloads.",
        )
        self.status_filter = self._combo(
            ["All active", "queued", "running", "failed", "cancelled", "completed", "Removed"]
        )
        self.status_filter.currentTextChanged.connect(self.refresh_jobs)
        q_hdr = QHBoxLayout()
        q_hdr.setSpacing(10)
        q_hdr.addWidget(self._label("Queue", obj="pageTitle"))
        q_hdr.addStretch()
        self.search.setMinimumWidth(220)
        q_hdr.addWidget(self.search)
        q_hdr.addWidget(self.status_filter)
        q.addLayout(q_hdr)
        q.addWidget(self.queue_summary)
        q.addWidget(self.jobs, 1)

        self.run_btn = self.button("Run Queue", self.run_queue, True)
        q.addLayout(
            self._buttons(
                self.run_btn,
                ("Run Selected", self.run_selected),
                ("Retry", self.retry_selected),
                ("Edit…", self.edit_selected),
                ("Schedule…", self.organize_selected),
                ("Remove", self.remove_selected),
                ("Undo", self.undo_remove),
                stretch=True,
            )
        )
        self.auto_run = QCheckBox("Auto-run due jobs while open")
        q.addLayout(
            self._buttons(
                self.auto_run,
                ("Restore Selected", self.restore_selected),
                ("Clean Partials…", self.clean_partials),
                stretch=True,
            )
        )
        self.tabs.addTab(queue, "Queue")

        # --- Page 2: Library ---
        library = QWidget()
        lib = QVBoxLayout(library)
        lib.setContentsMargins(24, 20, 24, 16)
        lib.setSpacing(12)
        self.library_search, self.library_summary, self.library = self._search_table(
            "Search library…", ["Title", "Project", "Tags", "Folder", "ID"]
        )
        self.library.set_empty_state(
            "No saved media yet",
            "Completed downloads appear here with their checksums, metadata, and transcripts.",
        )
        self.library.doubleClicked.connect(lambda *_: self.play_selected())
        lib_hdr = QHBoxLayout()
        lib_hdr.setSpacing(10)
        lib_hdr.addWidget(self._label("Library", obj="pageTitle"))
        lib_hdr.addStretch()
        self.library_search.setMinimumWidth(220)
        lib_hdr.addWidget(self.library_search)
        lib_hdr.addWidget(self.button("Search Transcripts…", self.search_transcripts))
        lib.addLayout(lib_hdr)
        lib.addWidget(self.library_summary)
        lib.addWidget(self.library, 1)
        lib.addLayout(
            self._buttons(
                ("Preview && Clip", self.play_selected, True),
                ("Open in Finder", self.open_output),
                ("Copy Path", self.copy_selected_path),
                ("Copy JSON", self.copy_selected_json),
                ("Verify", self.verify_selected),
                stretch=True,
            )
        )
        lib.addLayout(
            self._buttons(
                ("Export JSON / CSV…", self.export_manifest),
                ("Export Collection…", self.export_collection),
                ("Relink Moved…", self.relink_selected),
                stretch=True,
            )
        )
        self.tabs.addTab(library, "Library")

        # --- Page 3: Settings ---
        settings_page = QWidget()
        settings_outer = QVBoxLayout(settings_page)
        settings_outer.setContentsMargins(24, 20, 24, 16)
        settings_outer.setSpacing(12)

        set_hdr = QHBoxLayout()
        set_hdr.setSpacing(8)
        set_hdr.addWidget(self._label("Settings", obj="pageTitle"))
        set_hdr.addStretch()
        self.profile = QComboBox(accessibleName="Output profile", placeholderText="Saved profiles", minimumWidth=160)
        set_hdr.addWidget(self.profile)
        for label, fn in (("Load", self.load_profile), ("Save", self.save_profile), ("Delete", self.delete_profile)):
            set_hdr.addWidget(self.button(label, fn))
        settings_outer.addLayout(set_hdr)

        self.edit_banner = QFrame(objectName="editBanner", visible=False)
        eb = QHBoxLayout(self.edit_banner)
        eb.setContentsMargins(12, 8, 12, 8)
        eb.addWidget(self._label("Editing settings for the selected queued job.", wrap=True), 1)
        self.apply_edit_btn = self.button("Apply Changes", self.apply_job_edit, True)
        self.apply_edit_btn.setVisible(False)
        self.cancel_edit_btn = self.button("Cancel", self.cancel_job_edit)
        self.cancel_edit_btn.setVisible(False)
        eb.addWidget(self.apply_edit_btn)
        eb.addWidget(self.cancel_edit_btn)
        settings_outer.addWidget(self.edit_banner)

        settings_cols = QHBoxLayout()
        settings_cols.setSpacing(16)
        right = QWidget()
        r = QVBoxLayout(right)
        r.setContentsMargins(0, 0, 8, 0)
        r.setSpacing(12)
        self.destination = QLineEdit()
        self.audio = QCheckBox("Audio only")
        self.audio.toggled.connect(lambda c: (self.quality.setEnabled(not c), self.container.setEnabled(not c)))
        self.metadata = QCheckBox("Embed metadata")
        self.metadata.setChecked(True)
        r.addWidget(
            self._form_group(
                "Output",
                [
                    ("Destination folder", self._hbox(self.destination, self.button("…", self.browse_destination))),
                    (
                        "quality",
                        "Max resolution",
                        self._combo(["best", "2160", "1440", "1080", "720", "480", "360", "worst"]),
                    ),
                    ("container", "Container", self._combo(["native", "mp4", "webm"])),
                    self.audio,
                    ("audio_format", "Audio format", self._combo(["mp3", "m4a", "flac", "wav", "opus"])),
                    ("audio_bitrate", "Lossy bitrate (kbps)", self._combo(["64", "96", "128", "192", "256", "320"])),
                    ("project", "Project", self._line(max_len=120)),
                    ("tags", "Tags", self._line("research, interview, reference", max_len=500)),
                    ("editing", "", QCheckBox("Editing-compatible H.264 / AAC")),
                    self._label(
                        "Transcodes video to H.264/AAC for NLE compatibility. Every job gets its own folder and SHA-256 manifest.",
                        muted=True,
                        wrap=True,
                    ),
                    ("subtitles", "Subtitle languages", self._line("en,es or all")),
                    ("auto_subs", "", QCheckBox("Include automatic captions")),
                    ("thumbnail", "", QCheckBox("Save thumbnail")),
                    self.metadata,
                    ("segment", "", QCheckBox("Download a time range")),
                    ("start_time", "Start", self._spin(0, 864000, dbl=True, suffix=" s")),
                    ("end_time", "End", self._spin(0, 864000, dbl=True, suffix=" s")),
                    ("accurate", "", QCheckBox("Accurate range (re-encode; full source transfer)")),
                    ("rights", "Rights notes", QLineEdit()),
                ],
            )
        )
        r.addWidget(
            self._form_group(
                "Limits && Safety",
                [
                    ("pages", "Page budget", self._spin(1, 10000)),
                    ("items", "Item budget", self._spin(1, 100000)),
                    ("size", "Maximum job size", self._spin(0.01, 10000, dbl=True, suffix=" GiB")),
                    ("reserve", "Free-space reserve", self._spin(0, 10000, dbl=True, suffix=" GiB")),
                    ("retries", "Transfer retries", self._spin(0, 10)),
                    ("delay", "Success cooldown", self._spin(5, 3600, dbl=True, suffix=" s")),
                    ("bandwidth", "Bandwidth limit", self._spin(0, 1000000, suffix=" KiB/s", special="Unlimited")),
                ],
            )
        )
        self.cookie_file = QLineEdit()
        r.addWidget(
            self._form_group(
                "Session Authentication",
                [
                    (
                        "cookie_browser",
                        "Browser cookies",
                        self._combo(["", "chrome", "chromium", "firefox", "edge", "brave", "safari"]),
                    ),
                    ("Cookie file", self._hbox(self.cookie_file, self.button("…", self.browse_cookies))),
                    self._label(
                        "Session-only. Cookies are never saved in profiles or exported manifests.",
                        muted=True,
                        wrap=True,
                    ),
                ],
            )
        )
        r.addStretch()
        settings_cols.addWidget(self._scroll(right, min_w=380, no_hbar=True), 2)

        setup_widget = QWidget()
        setup = QVBoxLayout(setup_widget)
        setup.setContentsMargins(0, 0, 4, 0)
        setup.setSpacing(12)
        self.tool_path = self._line("Optional folder containing ffmpeg / ffprobe")
        self.tool_path.setAccessibleName("Media tools folder")
        self.tool_path.editingFinished.connect(self.apply_tools_path)
        self.theme = self._combo(["System", "Dark", "Light"])
        self.theme.currentTextChanged.connect(self.apply_theme)
        self.notifications = QCheckBox("Notify when queue finishes")
        self.notifications.setChecked(self.store.setting("notifications", True))

        setup.addWidget(
            self._form_group(
                "Appearance",
                [
                    ("Theme", self.theme),
                    self.notifications,
                ],
            )
        )
        setup.addWidget(
            self._form_group(
                "System && Maintenance",
                [
                    ("Tools folder", self._hbox(self.tool_path, self.button("…", self.choose_tools))),
                    self.button("Check Dependencies", self.show_diagnostics, True),
                    self.button("Export Support Report", self.export_support),
                    self.button("Back Up Queue && Profiles", self.backup_queue),
                    self.button("Recovery / Import Bundles", self.recovery_center),
                    self.button("Background Queue…", self.background_settings),
                    self.button("Watched Sources…", self.watched_sources),
                    self.button(
                        "Check Releases",
                        lambda: QDesktopServices.openUrl(
                            QUrl("https://github.com/ShadowfetchStudio/videoshadows/releases/latest")
                        ),
                    ),
                ],
            )
        )
        setup.addStretch()
        settings_cols.addWidget(self._scroll(setup_widget, min_w=240, no_hbar=True), 1)
        settings_outer.addLayout(settings_cols, 1)
        self.tabs.addTab(settings_page, "Settings")
        self.tabs.currentChanged.connect(self.update_context)
        main_layout.addWidget(self.tabs, 1)

        # Slim Apple-style Bottom Status Strip + Expandable Activity Log
        self.log = QPlainTextEdit(readOnly=True, maximumBlockCount=1200, visible=False)
        self.log.setMaximumHeight(120)
        main_layout.addWidget(self.log)

        strip = QFrame(objectName="statusStrip")
        st = QHBoxLayout(strip)
        st.setContentsMargins(20, 8, 20, 8)
        st.setSpacing(12)
        self.status = self._label("Ready", muted=True, plain=True)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(180)
        self.stop_btn = self.button("Stop", self.stop)
        self.stop_btn.setEnabled(False)
        self.log_toggle = QCheckBox("Log")
        self.log_toggle.toggled.connect(self.log.setVisible)
        st.addWidget(self.status, 1)
        st.addWidget(self.progress)
        st.addWidget(self.stop_btn)
        st.addWidget(self.log_toggle)
        main_layout.addWidget(strip)

        root.addWidget(main_pane, 1)
        self.setCentralWidget(shell)

    _OPT_SPECS = [
        tuple(p.split(":"))
        for p in (
            "destination:destination:t project:project:t tags:tags:t subtitles:subtitles:t rights:rights_notes:t "
            "quality:quality:c container:container:c audio_format:audio_format:c "
            "audio:audio_only:b accurate:accurate_range:b auto_subs:automatic_subtitles:b "
            "thumbnail:thumbnail:b metadata:embed_metadata:b editing:editing_compatible:b "
            "pages:max_pages:v items:max_items:v retries:retries:v delay:cooldown:v"
        ).split()
    ]
    _OPT_GET = {"t": "text", "c": "currentText", "b": "isChecked", "v": "value"}
    _OPT_SET = {"t": "setText", "c": "setCurrentText", "b": "setChecked", "v": "setValue"}

    def options(self):
        kw = {opt: getattr(getattr(self, attr), self._OPT_GET[k])() for attr, opt, k in self._OPT_SPECS}
        kw.update(
            audio_bitrate=int(self.audio_bitrate.currentText()),
            rate_limit=self.bandwidth.value() * 1024,
            segment_start=self.start_time.value() if self.segment.isChecked() else None,
            segment_end=self.end_time.value() if self.segment.isChecked() else None,
            max_bytes=int(self.size.value() * 1024**3),
            min_free_bytes=int(self.reserve.value() * 1024**3),
            cookie_file=self.cookie_file.text(),
            cookie_browser=self.cookie_browser.currentText(),
        )
        return Options(**kw).validate()

    def _load_options(self, data):
        o = Options(**{k: v for k, v in data.items() if k in Options.__dataclass_fields__})
        for attr, opt, k in self._OPT_SPECS:
            getattr(getattr(self, attr), self._OPT_SET[k])(getattr(o, opt))
        self.quality.setEnabled(not o.audio_only)
        self.container.setEnabled(not o.audio_only)
        self.audio_bitrate.setCurrentText(str(o.audio_bitrate))
        self.bandwidth.setValue(o.rate_limit // 1024)
        self.segment.setChecked(o.segment_start is not None)
        self.start_time.setValue(o.segment_start or 0)
        self.end_time.setValue(o.segment_end or 0)
        self.size.setValue(o.max_bytes / 1024**3)
        self.reserve.setValue(o.min_free_bytes / 1024**3)
        self.update_context()

    def _error(self, exc):
        self.log.appendPlainText(redact(exc))
        QMessageBox.warning(self, "VideoShadows", redact(exc))

    def browse_destination(self):
        if path := QFileDialog.getExistingDirectory(self, "Save media to", self.destination.text()):
            self.destination.setText(path)
            self.update_context()

    def paste_urls(self):
        text = QApplication.clipboard().text()[: 1024 * 1024].strip()
        if not text:
            return self.status.setText("Clipboard does not contain any text.")
        existing = self.urls.toPlainText().strip()
        self.urls.setPlainText((existing + "\n" + text) if existing else text)
        self.focus_urls()
        self.status.setText("Pasted URLs from clipboard.")

    def _apply_profile(self, box, announce=False):
        name = box.currentText()
        data = self.store.setting("profiles", {}).get(name)
        if data:
            self._load_options(data)
            if announce:
                self.status.setText(f"Applied preset: {name}")

    def apply_quick_profile(self):
        self._apply_profile(self.quick_profile, announce=True)

    def _prepare_urls(self):
        urls = [line.strip() for line in self.urls.toPlainText().splitlines() if line.strip()]
        if not urls:
            raise ValueError("Paste at least one URL.")
        options = self.options()
        self.store.set_setting("options", options.public_dict())
        self.failed_urls = []
        return urls, options

    def quick_download(self):
        if self.worker is not None:
            return
        try:
            urls, options = self._prepare_urls()
            self.tabs.setCurrentIndex(1)
            self.status.setText("Running Quick Download…")
            self.start_task(
                {
                    "action": "quick_download",
                    "db": str(self.store.path),
                    "urls": urls,
                    "options": options.public_dict(),
                    "auth": {"cookie_file": options.cookie_file, "cookie_browser": options.cookie_browser},
                }
            )
        except Exception as exc:
            self._error(exc)

    def copy_selected_path(self):
        ids = set(self.selected_ids())
        paths = [j["output"] for j in self.rows if j["id"] in ids and j["output"]]
        if not paths:
            return self.status.setText("Select a completed item to copy its output folder path.")
        QApplication.clipboard().setText("\n".join(paths))
        self.status.setText(f"Copied {len(paths)} output path(s) to clipboard.")

    def copy_selected_json(self):
        ids = set(self.selected_ids())
        items = [
            public_data(
                {
                    "job_id": j["id"],
                    "title": j["candidate"].get("title", ""),
                    "output": j["output"],
                    "manifest": str(Path(j["output"]) / "manifest.json") if j["output"] else "",
                    "project": j["options"].get("project", ""),
                    "tags": j["options"].get("tags", ""),
                }
            )
            for j in self.rows
            if j["id"] in ids and j["status"] == "completed"
        ]
        if not items:
            return self.status.setText("Select completed items to copy their workflow JSON.")
        QApplication.clipboard().setText(
            json.dumps(items[0] if len(items) == 1 else items, indent=2, ensure_ascii=False)
        )
        self.status.setText(f"Copied workflow JSON for {len(items)} item(s) to clipboard.")

    def browse_cookies(self):
        if path := QFileDialog.getOpenFileName(self, "Choose a Netscape-format cookie file")[0]:
            self.cookie_file.setText(path)
            self.cookie_browser.setCurrentIndex(0)

    def import_urls(self):
        if path := QFileDialog.getOpenFileName(self, "Import URLs", filter="Text files (*.txt);;All files (*)")[0]:
            try:
                if Path(path).stat().st_size > 1024 * 1024:
                    raise ValueError("URL file is too large (maximum 1 MiB).")
                self.urls.setPlainText(Path(path).read_text(encoding="utf-8"))
            except Exception as exc:
                self._error(exc)

    def start_task(self, request):
        if self.worker is not None:
            return
        self.progress.setRange(0, 0)
        self.stop_btn.setEnabled(True)
        self.run_btn.setEnabled(False)
        self.inspect_btn.setEnabled(False)
        self.worker = TaskWorker(request, self)
        self.worker.event.connect(self.on_event)
        self.worker.finished.connect(self.task_finished)
        self.worker.start()
        self.update_actions()

    def inspect(self):
        if self.worker is not None:
            return
        try:
            urls, options = self._prepare_urls()
            self.candidates = []
            self.checked_rows.clear()
            self.preview.setRowCount(0)
            self._abort_thumb()
            self.thumb.setText("Preview")
            self.details.setText("Select a result to preview it.")
            self.status.setText("Inspecting sources…")
            self.start_task({"action": "inspect", "urls": urls, "options": asdict(options)})
        except Exception as exc:
            self._error(exc)

    def add_candidate(self, data):
        candidate = Candidate(**data)
        self.candidates.append(candidate)
        row = self.preview.rowCount()
        with QSignalBlocker(self.preview):
            self.preview.insertRow(row)
            check = QTableWidgetItem()
            check.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
            check.setCheckState(Qt.CheckState.Checked)
            self.preview.setItem(row, 0, check)
            self.checked_rows.add(row)
            fmts = sorted(
                {
                    (int(f["height"]) if str(f.get("height") or "").isdigit() else 0, f.get("ext") or "")
                    for f in candidate.formats
                },
                key=lambda x: (-x[0], x[1]),
            )
            fmt_text = (
                ", ".join(f"{f'{h}p' if h else 'audio'} {ext}".strip() for h, ext in fmts) or "Resolved at download"
            )
            for col, val in enumerate(
                (
                    candidate.title or redact(candidate.url),
                    _format_duration(candidate.duration),
                    fmt_text,
                    candidate.creator,
                ),
                1,
            ):
                self.preview.setItem(row, col, QTableWidgetItem(val))
        if row == 0:
            self.preview.setCurrentCell(0, 1)
        self.update_actions()

    def preview_item_changed(self, item):
        if item.column() != 0:
            return
        if item.checkState() == Qt.CheckState.Checked:
            self.checked_rows.add(item.row())
        else:
            self.checked_rows.discard(item.row())
        self.update_actions()

    def select_all(self, selected):
        self.checked_rows = set(range(self.preview.rowCount())) if selected else set()
        with QSignalBlocker(self.preview):
            for row in range(self.preview.rowCount()):
                self.preview.item(row, 0).setCheckState(Qt.CheckState.Checked if selected else Qt.CheckState.Unchecked)
        self.update_actions()

    def preview_selected(self):
        row = self.preview.currentRow()
        if not 0 <= row < len(self.candidates):
            return
        candidate = self.candidates[row]
        self.details.setText(f"{candidate.title}\n{redact(candidate.url)}")
        self.thumb.clear()
        self.thumb.setText("No preview")
        self._abort_thumb()
        if not candidate.thumbnail.startswith(("https://", "http://")):
            return
        if (cached := self._thumb_cache.get(candidate.thumbnail)) is not None:
            self._thumb_cache.move_to_end(candidate.thumbnail)
            return self.thumb.setPixmap(cached)
        req = QNetworkRequest(QUrl(candidate.thumbnail))
        req.setAttribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute, QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy
        )
        req.setTransferTimeout(8000)
        reply = self.network.get(req)
        self._thumbnail_reply = reply
        reply.downloadProgress.connect(lambda d, t: reply.abort() if max(d, t) > 2 * 1024**2 else None)

        def loaded():
            active = self._thumbnail_reply is reply
            if active:
                self._thumbnail_reply = None
            if active and self.preview.currentRow() == row:
                data, pixmap = reply.readAll(), QPixmap()
                if len(data) <= 2 * 1024**2 and pixmap.loadFromData(data):
                    scaled = pixmap.scaled(
                        144, 81, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
                    )
                    self._thumb_cache[candidate.thumbnail] = scaled
                    if len(self._thumb_cache) > 64:
                        self._thumb_cache.popitem(last=False)
                    self.thumb.setPixmap(scaled)
            reply.deleteLater()

        reply.finished.connect(loaded)

    def queue_selected(self):
        self._submit_checked(download=False)

    def download_selected(self):
        self._submit_checked(download=True)

    def _submit_checked(self, download):
        if self.worker is not None:
            return
        try:
            options = self.options()
            checked_ids, added, checked = set(), 0, 0
            for row, candidate in enumerate(self.candidates):
                if self.preview.item(row, 0).checkState() == Qt.CheckState.Checked:
                    job_id, new = self.store.add(candidate, options)
                    checked_ids.add(job_id)
                    added += new
                    checked += 1
            if not checked_ids:
                return
            self.store.set_setting("options", options.public_dict())
            self.search.clear()
            self.status_filter.setCurrentText("All active")
            self.refresh_jobs()
            self.tabs.setCurrentIndex(1)
            if download:
                now = time.time()
                due = [
                    j["id"]
                    for j in self.rows
                    if j["id"] in checked_ids and j["status"] == "queued" and j["not_before"] <= now
                ]
                if due:
                    self.run_queue(due)
                else:
                    self.status.setText(
                        "No selected download is due. Check Queue for scheduled or failed jobs and Library for saved media."
                    )
            else:
                self.status.setText(f"Queued {added}. Already in queue or history: {checked - added}.")
        except Exception as exc:
            self.refresh_jobs()
            self._error(exc)

    def run_queue(self, ids=None):
        try:
            options = Options(
                cookie_file=self.cookie_file.text(), cookie_browser=self.cookie_browser.currentText()
            ).validate()
            self.start_task(
                {
                    "action": "run",
                    "ids": ids if isinstance(ids, list) else None,
                    "db": str(self.store.path),
                    "auth": {"cookie_file": options.cookie_file, "cookie_browser": options.cookie_browser},
                }
            )
        except Exception as exc:
            self._error(exc)

    def selected_ids(self):
        table = self.library if self.tabs.currentIndex() == 2 else self.jobs
        return [
            table.item(row, 4).text()
            for row in sorted({i.row() for i in table.selectedIndexes()})
            if table.item(row, 4)
        ]

    def refresh_jobs(self):
        if not hasattr(self, "library"):
            return
        choice = self.status_filter.currentText()
        db_fp = self.store.jobs_fingerprint()
        fp = (db_fp, choice, self.search.text(), self.library_search.text())
        if fp == self._jobs_fp and hasattr(self, "rows") and choice != "Removed":
            return self.update_actions()
        self._jobs_fp = fp
        if db_fp != self._db_fp or not hasattr(self, "rows"):
            self._db_fp = db_fp
            self.rows = self.store.rows()
        query = self.search.text().casefold()

        def matches(j, text):
            if not text:
                return True
            fields = (
                j["candidate"]["title"],
                j["candidate"]["url"],
                j["options"].get("project", ""),
                j["options"].get("tags", ""),
                j["error"],
            )
            return text in " ".join(str(v) for v in fields).casefold()

        source = self.store.rows(include_removed=True) if choice == "Removed" else self.rows
        visible = [
            j
            for j in source
            if matches(j, query)
            and (
                j["removed"]
                if choice == "Removed"
                else j["status"] == choice
                if choice != "All active"
                else j["status"] != "completed"
            )
        ]
        self.jobs.replace_rows(
            [
                [
                    j["candidate"]["title"] or redact(j["candidate"]["url"]),
                    j["status"],
                    str(j["attempts"]),
                    j["error"] or j["output"],
                    j["id"],
                    str(j["priority"]),
                    time.strftime("%b %d %H:%M", time.localtime(j["not_before"])) if j["not_before"] else "Now",
                ]
                for j in visible
            ]
        )
        counts = {
            s: sum(r["status"] == s for r in self.rows)
            for s in ("queued", "running", "failed", "cancelled", "completed")
        }
        self.queue_summary.setText(
            " · ".join(f"{n} {s}" for s, n in counts.items() if n or s in ("queued", "completed"))
            if self.rows
            else "No active or completed jobs yet."
        )
        lib_query = self.library_search.text().casefold()
        saved = [j for j in self.rows if j["status"] == "completed" and matches(j, lib_query)]
        self.library.replace_rows(
            [
                [
                    j["candidate"]["title"] or "Untitled",
                    j["options"].get("project", ""),
                    j["options"].get("tags", ""),
                    j["output"],
                    j["id"],
                ]
                for j in saved
            ]
        )
        active_q = sum(counts[s] for s in ("queued", "running", "failed", "cancelled"))
        self.tabs.setTabText(1, f"Queue  ({active_q})" if active_q else "Queue")
        self.tabs.setTabText(2, f"Library  ({counts['completed']})" if counts["completed"] else "Library")
        self.update_actions()
        self.library_summary.setText(
            f"{len(saved)} saved item(s) · {len(self.library.selectionModel().selectedRows())} selected · Double-click to preview, clip, or transcribe"
            if saved
            else "Completed media bundles appear here with provenance manifests and SHA-256 checksums."
        )

    def _store_action(self, method, ids):
        getattr(self.store, method)(ids)
        self.refresh_jobs()

    def retry_selected(self):
        self._store_action("retry", self.selected_ids())

    def remove_selected(self):
        self.last_removed = self.selected_ids()
        self._store_action("remove", self.last_removed)

    def open_output(self):
        ids = set(self.selected_ids())
        for job in self.rows:
            if job["id"] in ids and job["output"] and Path(job["output"]).is_dir():
                QDesktopServices.openUrl(QUrl.fromLocalFile(job["output"]))
                return
        self.status.setText("Select a completed job with an existing output folder.")

    def export_manifest(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export library manifest", "videoshadows-library.json", "JSON (*.json);;CSV (*.csv)"
        )
        if not path:
            return
        try:
            count = export_library(self.store.rows(), path)
            self.status.setText(f"Exported {count} completed items.")
        except Exception as exc:
            self._error(exc)

    def on_event(self, event):
        kind = event["type"]
        if kind == "candidate":
            self.add_candidate(event["candidate"])
        elif kind == "discovery_error":
            self.failed_urls.append(event["url"])
            self.log.appendPlainText(f"Skipped {event['url']}: {event['message']}")
        elif kind in ("diagnostics", "verification", "relink"):
            if kind == "diagnostics":
                self.last_report = event["report"]
                msg = json.dumps(self.last_report, indent=2)
            elif kind == "verification":
                msg = f"{event['job_id']}: {'Verified' if event['ok'] else '; '.join(event['errors'])}"
            else:
                msg = f"{event['job_id']}: " + ("Relinked to " + event["output"] if event["ok"] else event["error"])
            self.log.appendPlainText(msg)
            self.log_toggle.setChecked(True)
        elif kind == "log":
            self.log.appendPlainText(event.get("message", ""))
        elif kind == "progress":
            percent, speed, eta = event.get("percent"), event.get("speed"), event.get("eta")
            self.progress.setRange(0, 100 if percent is not None else 0)
            if percent is not None:
                self.progress.setValue(int(percent))
            phase = event.get("phase", "Downloading")
            self.status.setText(
                f"{phase} · {speed / 1024**2:.1f} MiB/s · ETA {eta:.0f}s" if speed and eta is not None else phase
            )
        elif kind == "phase":
            self.status.setText(event.get("phase", "Working").capitalize())
        elif kind in ("job", "queued"):
            self.refresh_jobs()
        elif kind in ("result", "error"):
            action = self.worker.request.get("action") if self.worker else ""
            if kind == "result" and action == "quick_download" and "completed" not in event:
                return
            status = event.get("status", "failed")
            self.progress.setRange(0, 100)
            self.progress.setValue(100 if status == "completed" else 0)
            summary = (
                f"{status.capitalize()}: {event.get('count', event.get('completed', 0))} item(s) completed/discovered"
            )
            if event.get("failed"):
                summary += f"; {event['failed']} failed"
            if action == "doctor" and self.last_report:
                missing = [k for k in ("ffmpeg", "ffprobe") if not self.last_report["tools"].get(k)]
                summary = (
                    "Missing: " + ", ".join(missing) + ". Choose a tools folder in Settings."
                    if missing
                    else "Media tools found. Browser "
                    + ("ready." if self.last_report.get("chromium") else "unavailable; see Help for installation.")
                )
            self.status.setText(event.get("message") or summary)
            self.log.appendPlainText(self.status.text())
            self.refresh_jobs()

    def task_finished(self):
        finished = self.worker
        self.worker = None
        if finished:
            if finished.request.get("action") == "run" and self.notifications.isChecked() and self.tray.isVisible():
                self.tray.showMessage("VideoShadows", self.status.text(), QSystemTrayIcon.MessageIcon.Information, 5000)
            finished.deleteLater()
        self.run_btn.setEnabled(True)
        self.inspect_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.refresh_jobs()
        if self.closing:
            QTimer.singleShot(0, self.close)

    def show_diagnostics(self):
        self._tools_cache = None
        self.status.setText("Checking tools and browser in the background…")
        self.start_task({"action": "doctor"})

    def focus_urls(self):
        self.tabs.setCurrentIndex(0)
        self.urls.setFocus()

    def focus_search(self):
        if self.tabs.currentIndex() == 2:
            self.library_search.setFocus()
        else:
            self.tabs.setCurrentIndex(1)
            self.search.setFocus()

    def update_context(self, *_):
        if not hasattr(self, "output_summary"):
            return
        if self._tools_cache is None:
            missing = [t for t in ("ffmpeg", "ffprobe") if not shutil.which(t)]
            rt = "Deno" if shutil.which("deno") else "Node" if shutil.which("node") else "No JS runtime"
            dot = "●" if not missing else "▲"
            self._tools_cache = f"{dot}  Tools ready · {rt}" if not missing else f"{dot}  Missing: {', '.join(missing)}"
        if hasattr(self, "readiness"):
            self.readiness.setText(self._tools_cache)
        self.update_actions()
        dest, home = self.destination.text(), str(Path.home())
        short_dest = "~" + dest[len(home) :] if dest.startswith(home) else dest
        fmt = (
            f"{self.audio_format.currentText().upper()} {self.audio_bitrate.currentText()}k"
            if self.audio.isChecked()
            else f"{self.quality.currentText()} · {self.container.currentText()}"
        )
        self.output_summary.setText(f"Saving to {short_dest}  ·  {fmt}")
        self.output_summary.setToolTip(f"Save to: {dest} ({fmt})")

    def update_actions(self, *_):
        if not hasattr(self, "library") or not hasattr(self, "rows"):
            return
        self.library_summary.setText(
            f"{self.library.rowCount()} saved item(s) · {len(self.library.selectionModel().selectedRows())} selected · Double-click to preview, clip, or transcribe"
            if self.library.rowCount()
            else "Completed media bundles appear here with provenance manifests and SHA-256 checksums."
        )
        busy, ids, checked = self.worker is not None, set(self.selected_ids()), len(self.checked_rows)
        selected = [r for r in self.rows if r["id"] in ids]
        has_done = any(r["status"] == "completed" for r in selected)
        has_out = any(r["output"] for r in selected)
        has_urls = bool(self.urls.toPlainText().strip())
        self.checked_count.setText(f"{checked} of {self.preview.rowCount()} selected")
        self.retry_urls_btn.setVisible(bool(self.failed_urls))
        policies = {
            "run_queue": not busy and any(r["status"] == "queued" for r in self.rows),
            "run_selected": not busy and any(r["status"] == "queued" for r in selected),
            "retry_selected": any(r["status"] in ("failed", "cancelled") for r in selected),
            "edit_selected": len(selected) == 1 and selected[0]["status"] in ("queued", "failed", "cancelled"),
            "remove_selected": any(r["status"] != "running" for r in selected),
            "restore_selected": bool(ids) and self.status_filter.currentText() == "Removed",
            "undo_remove": bool(self.last_removed),
            "play_selected": has_done,
            "open_output": has_out,
            "copy_selected_path": has_out,
            "copy_selected_json": has_done,
            "verify_selected": not busy and has_done,
            "show_diagnostics": not busy,
            "relink_selected": not busy and has_done,
            "queue_selected": not busy and checked > 0,
            "download_selected": not busy and checked > 0,
            "inspect": not busy and has_urls,
            "quick_download": not busy and has_urls,
            "retry_inspection": not busy and bool(self.failed_urls),
            "organize_selected": any(r["status"] != "running" for r in selected),
        }
        for action, enabled in policies.items():
            for button in self.action_buttons.get(action, []):
                button.setEnabled(enabled)

    def _effective_dark(self, theme: str) -> bool:
        if theme == "Dark":
            return True
        if theme == "Light":
            return False
        hints = QApplication.styleHints()
        scheme = hints.colorScheme() if hasattr(hints, "colorScheme") else Qt.ColorScheme.Unknown
        if scheme == Qt.ColorScheme.Light:
            return False
        if scheme == Qt.ColorScheme.Dark:
            return True
        return QApplication.palette().color(QPalette.ColorRole.Window).lightness() < 128

    def apply_theme(self, *_):
        theme = self.theme.currentText()
        dark = self._effective_dark(theme)
        self.setStyleSheet(STYLE if dark else LIGHT_STYLE)
        p, r = self.style().standardPalette(), QPalette.ColorRole
        colors = (
            (
                (r.Window, "#1C1C1E"),
                (r.WindowText, "#F5F5F7"),
                (r.Base, "#28282B"),
                (r.Text, "#F5F5F7"),
                (r.ButtonText, "#F5F5F7"),
            )
            if dark
            else (
                (r.Window, "#F5F5F7"),
                (r.WindowText, "#1D1D1F"),
                (r.Base, "#FFFFFF"),
                (r.Text, "#1D1D1F"),
                (r.ButtonText, "#1D1D1F"),
            )
        )
        for role, c in colors:
            p.setColor(role, QColor(c))
        self.setPalette(p)
        self.store.set_setting("theme", theme)

    def watched_sources(self):
        from .models import normalize_url

        dialog = QDialog(self)
        dialog.setWindowTitle("Watched sources — requires enabled background queue")
        form = QFormLayout(dialog)
        watches = self.store.setting("watched_sources", [])
        sources = self._combo([w["url"] for w in watches])
        url = self._line("Public playlist, channel or page URL")
        interval = self._spin(15, 10080)
        interval.setValue(60)
        for row in (
            ("Configured sources", sources),
            ("New source", url),
            ("Check every (minutes)", interval),
            (
                self._label(
                    "New media will be queued and downloaded using the current output settings. Up to 100 items per check; credentials are not saved. Existing items are deduplicated.",
                    wrap=True,
                ),
            ),
        ):
            form.addRow(*row)

        def add():
            try:
                normalized = normalize_url(url.text())
                if len(watches) >= 25 or any(w["url"] == normalized for w in watches):
                    raise ValueError("Source already exists or the 25-source limit has been reached.")
                watches.append(
                    {"url": normalized, "minutes": interval.value(), "options": self.options().public_dict()}
                )
                self.store.set_setting("watched_sources", watches)
                sources.addItem(normalized)
                url.clear()
            except Exception as exc:
                self._error(exc)

        def remove():
            if (i := sources.currentIndex()) >= 0:
                watches.pop(i)
                sources.removeItem(i)
                self.store.set_setting("watched_sources", watches)

        for lbl, fn in (
            ("Add source with current output settings", add),
            ("Remove selected watch", remove),
            ("Close", dialog.accept),
        ):
            form.addRow(self.button(lbl, fn))
        self._exec_dialog(dialog)

    def background_settings(self):
        from . import background

        choice, ok = QInputDialog.getItem(
            self,
            "Background queue",
            "Runs due jobs every minute while logged in, even with the window closed. Requires the app in Applications. Session cookies are unavailable.",
            ["Enable", "Disable"]
            + (["Disable old VideoBot background queue"] if background.legacy_agent_active() else []),
            0,
            False,
        )
        if ok:
            try:
                if choice.startswith("Disable old"):
                    background.disable_legacy_agent()
                    return self.status.setText("VideoBot's background queue disabled. Its settings file was kept.")
                background.install(self.store.path) if choice == "Enable" else background.disable()
                self.status.setText("Background queue " + choice.lower() + "d.")
            except Exception as exc:
                self._error(exc)

    def export_collection(self):
        if not (ids := self.selected_ids()):
            return self.status.setText("Select completed items in Library first.")
        if destination := QFileDialog.getSaveFileName(self, "New portable collection folder")[0]:
            self.start_task(
                {"action": "export_collection", "db": str(self.store.path), "ids": ids, "destination": destination}
            )

    def recovery_center(self):
        if self.worker and self.worker.isRunning():
            self.status.setText("Stop the current task before opening recovery.")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Recovery center")
        layout = QVBoxLayout(dialog)
        layout.addWidget(
            self._label(
                "Import verified bundles, including clips retained after interruption. Existing records and media are preserved. To reconnect an existing item, use Library → Relink moved media.",
                wrap=True,
            )
        )

        def import_files():
            folder = QFileDialog.getExistingDirectory(dialog, "Bundle or collection folder")
            if folder:
                dialog.accept()
                self.start_task({"action": "import_bundles", "db": str(self.store.path), "root": folder})

        def restore():
            from .maintenance import restore_backup

            source, _ = QFileDialog.getOpenFileName(
                dialog, "Choose queue backup", "", "SQLite (*.sqlite3 *.db);;All files (*)"
            )
            target = (
                QFileDialog.getSaveFileName(dialog, "Restore to a NEW database", "", "SQLite (*.sqlite3)")[0]
                if source
                else ""
            )
            if not target:
                return
            try:
                restore_backup(source, target)
                restored = MainWindow(target)
                restored.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
                self._restored_windows = getattr(self, "_restored_windows", []) + [restored]
                restored.show()
                dialog.accept()
            except Exception as exc:
                self._error(exc)

        for lbl, fn in (
            ("Import verified bundles…", import_files),
            ("Restore backup into a new window…", restore),
            ("Close", dialog.reject),
        ):
            layout.addWidget(self.button(lbl, fn))
        self._exec_dialog(dialog)

    def apply_tools_path(self):
        folder = self.tool_path.text().strip()
        if folder and not Path(folder).expanduser().is_dir():
            self.status.setText("Tools folder does not exist. Choose an existing folder.")
            return
        self.tool_path.setText(str(Path(folder).expanduser()) if folder else "")
        self.set_tool_path()
        self.status.setText("Tools folder saved. Check dependencies to verify FFmpeg and ffprobe.")

    def choose_tools(self):
        path = QFileDialog.getExistingDirectory(self, "Folder containing FFmpeg and ffprobe")
        if path:
            self.tool_path.setText(path)
            self.set_tool_path()
            self.show_diagnostics()

    def set_tool_path(self):
        self._tools_cache = None
        original = getattr(self, "original_path", os.environ.get("PATH", ""))
        self.original_path = original
        folder = self.tool_path.text().strip()
        os.environ["PATH"] = folder + os.pathsep + original if folder and Path(folder).is_dir() else original
        self.store.set_setting("tool_path", folder)
        self.update_context()

    def run_selected(self):
        if ids := self.selected_ids():
            self.run_queue(ids)
        else:
            self.status.setText("Select one or more queued items first.")

    def scheduler_tick(self):
        if self._store_closed or self.closing or (self.worker and self.worker.isRunning()):
            return
        self.refresh_jobs()
        if self.auto_run.isChecked() and any(
            j["status"] == "queued" and j["not_before"] <= time.time() for j in self.rows
        ):
            self.run_queue()

    def stop(self):
        self.auto_run.setChecked(False)
        if self.worker:
            self.worker.stop()
            self.stop_btn.setEnabled(False)
            self.status.setText("Stopping safely… unfinished jobs can be retried.")

    def _set_edit_mode(self, job_id=None):
        self.editing_job = job_id
        editing = job_id is not None
        self.edit_banner.setVisible(editing)
        for btn in (self.apply_edit_btn, self.cancel_edit_btn):
            btn.setVisible(editing)
        self.tabs.setCurrentIndex(3 if editing else 1)

    def edit_selected(self):
        ids = self.selected_ids()
        job = next((r for r in self.rows if r["id"] in ids), None)
        if len(ids) != 1 or not job or job["status"] not in ("queued", "failed", "cancelled"):
            self.status.setText("Select one queued, failed or cancelled job to edit.")
            return
        try:
            self.before_edit = self.options().public_dict()
        except ValueError:
            self.before_edit = self.store.setting("options", Options().public_dict())
        self._load_options(job["options"])
        self._set_edit_mode(job["id"])
        self.status.setText("Editing " + (job["candidate"]["title"] or job["id"]) + ". Apply changes when ready.")

    def cancel_job_edit(self):
        self._load_options(self.before_edit)
        self._set_edit_mode(None)
        self.status.setText("Job edit cancelled; queued settings were preserved.")

    def apply_job_edit(self):
        try:
            self.store.edit(self.editing_job, self.options())
            self._set_edit_mode(None)
            self.refresh_jobs()
            self.status.setText("Job settings updated. Retry failed/cancelled items when ready.")
        except Exception as exc:
            self._error(exc)

    def organize_selected(self):
        ids = self.selected_ids()
        if not ids:
            self.status.setText("Select jobs to prioritize or schedule.")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Priority and schedule")
        form = QFormLayout(dialog)
        jobs = [j for j in self.rows if j["id"] in ids]
        priority = self._spin(-100, 100)
        priority.setValue(jobs[0]["priority"])
        change_priority, change_schedule = QCheckBox("Change priority"), QCheckBox("Change earliest start")
        date = QDateTimeEdit(
            QDateTime.fromSecsSinceEpoch(int(jobs[0]["not_before"]))
            if jobs[0]["not_before"]
            else QDateTime.currentDateTime()
        )
        date.setCalendarPopup(True)
        date.setDisplayFormat("yyyy-MM-dd HH:mm")
        priority.valueChanged.connect(lambda: change_priority.setChecked(True))
        date.dateTimeChanged.connect(lambda: change_schedule.setChecked(True))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        for row in (
            (change_priority,),
            ("Priority (higher runs first)", priority),
            (change_schedule,),
            ("Earliest start (local time)", date),
            (QLabel("Enable automatic run in Queue to start due jobs while VideoShadows is open."),),
            (buttons,),
        ):
            form.addRow(*row)
        if self._exec_dialog(dialog):
            self.store.organize(
                ids,
                priority.value() if change_priority.isChecked() else None,
                date.dateTime().toSecsSinceEpoch() if change_schedule.isChecked() else None,
            )
            self.refresh_jobs()

    def undo_remove(self):
        ids, self.last_removed = self.last_removed, []
        self._store_action("restore", ids)

    def restore_selected(self):
        self._store_action("restore", self.selected_ids())

    def play_selected(self):
        try:
            job = next((r for r in self.rows if r["id"] in self.selected_ids() and r["status"] == "completed"), None)
            if job:
                from .player import MediaDialog

                self._exec_dialog(MediaDialog(self, job))
            else:
                self.status.setText("Select a completed item with an existing media file.")
        except Exception as exc:
            self._error(exc)

    def relink_selected(self):
        ids = [j["id"] for j in self.rows if j["id"] in self.selected_ids() and j["status"] == "completed"]
        if ids and (folder := QFileDialog.getExistingDirectory(self, "Choose moved bundle or its new parent folder")):
            self.start_task({"action": "relink", "db": str(self.store.path), "ids": ids, "root": folder})

    def search_transcripts(self):
        from .player import TranscriptSearch

        self._exec_dialog(TranscriptSearch(self))

    def verify_selected(self):
        if jobs := [r for r in self.rows if r["id"] in self.selected_ids() and r["status"] == "completed"]:
            self.start_task({"action": "verify", "jobs": jobs})
        else:
            self.status.setText("Select completed items to verify.")

    def clean_partials(self):
        from .maintenance import staging

        try:
            ids = self.selected_ids()
            inventory = staging(self.store, ids)
            if not inventory:
                return self.status.setText("No retained partial files for the selected jobs.")
            details = "\n".join(f"{r['path']} ({r['bytes'] / 1024**2:.1f} MiB)" for r in inventory)
            prompt = details + "\n\nCompleted media is retained. These jobs will download again from the beginning."
            if (
                QMessageBox.question(self, "Remove selected partial downloads?", prompt)
                == QMessageBox.StandardButton.Yes
            ):
                staging(self.store, ids, delete=True)
                self.status.setText("Removed selected idle jobs' partial downloads.")
        except Exception as exc:
            self._error(exc)

    def backup_queue(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Back up queue (contains private source links)", "videoshadows-backup.sqlite3", "Database (*.sqlite3)"
        )
        if path:
            try:
                self.store.backup(path)
                self.status.setText("Backed up queue and profiles. Media files are separate.")
            except Exception as exc:
                self._error(exc)

    def export_support(self):
        if not self.last_report:
            return self.status.setText("Run Check dependencies first, then export the report.")
        path, _ = QFileDialog.getSaveFileName(
            self, "Export redacted diagnostics", "videoshadows-support.json", "JSON (*.json)"
        )
        if path:
            try:
                payload = public_data({"diagnostics": self.last_report, "activity": self.log.toPlainText()})
                Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")
            except Exception as exc:
                self._error(exc)

    def retry_inspection(self):
        if not self.failed_urls:
            self.status.setText("No failed URLs from the last inspection.")
            return
        self.urls.setPlainText("\n".join(self.failed_urls))
        self.status.setText("Failed links copied. Re-enter any signed query credentials before inspecting again.")

    def delete_profile(self):
        profiles = self.store.setting("profiles", {})
        profiles.pop(self.profile.currentText(), None)
        self.store.set_setting("profiles", profiles)
        self._refresh_profiles()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() or event.mimeData().hasText():
            event.acceptProposedAction()

    def dropEvent(self, event):
        data = event.mimeData()
        text = (
            "\n".join(u.toString() for u in data.urls() if u.scheme() in ("http", "https"))
            if data.hasUrls()
            else data.text()
        )
        if text.strip():
            self.urls.appendPlainText(text[: 1024 * 1024])
            self.focus_urls()
            event.acceptProposedAction()

    def _refresh_profiles(self):
        names = sorted(self.store.setting("profiles", {}))
        for box in (self.profile, getattr(self, "quick_profile", None)):
            if box is not None:
                with QSignalBlocker(box):
                    box.clear()
                    box.addItems(names)
                    box.setCurrentIndex(-1)

    def load_profile(self):
        self._apply_profile(self.profile)

    def save_profile(self):
        try:
            options = self.options()
            name, ok = QInputDialog.getText(self, "Save profile", "Profile name")
            if ok and name.strip():
                profiles = self.store.setting("profiles", {})
                profiles[name.strip()] = options.public_dict()
                self.store.set_setting("profiles", profiles)
                self._refresh_profiles()
        except Exception as exc:
            self._error(exc)

    def closeEvent(self, event):
        if self._store_closed:
            return event.accept()
        if self.worker and self.worker.isRunning():
            self.closing = True
            self.stop()
            return event.ignore()
        self._abort_thumb()
        try:
            self.store.set_setting("options", self.options().public_dict())
        except ValueError:
            pass
        self.store.set_setting("window_size", [self.width(), self.height()])
        self.store.set_setting("notifications", self.notifications.isChecked())
        self.store.close()
        self._store_closed = True
        event.accept()


def adopt_videobot_library(interactive=True):
    """First launch: copy (never move) a VideoBot library into VideoShadows. False means do not start."""
    from . import background
    from .migration import migrate_on_launch

    result = migrate_on_launch()
    if not result.ok:
        # Starting anyway would create an empty library and the copy would never be attempted again.
        if interactive:
            QMessageBox.warning(None, "VideoShadows", result.message)
        else:
            print(result.message, file=sys.stderr)
        return False
    if interactive and result.status == "migrated":
        QMessageBox.information(
            None, "Welcome to VideoShadows", "VideoShadows was previously called VideoBot.\n\n" + result.message
        )
    if interactive and background.legacy_agent_active():
        answer = QMessageBox.question(
            None,
            "VideoBot background queue",
            "VideoBot's background queue is still enabled and keeps running the old VideoBot library. "
            "Running it beside VideoShadows could download the same items twice.\n\n"
            "Disable VideoBot's background queue now? Its settings file is kept, and you can enable "
            "VideoShadows' own background queue in Settings.",
        )
        if answer == QMessageBox.StandardButton.Yes:
            try:
                background.disable_legacy_agent()
            except Exception as exc:
                QMessageBox.warning(None, "VideoShadows", redact(exc))
    return True


def main():
    configure_tool_path()
    if len(sys.argv) > 2 and sys.argv[1] == "--worker-task":
        from .cli import main as cli_main

        return cli_main(["_task", sys.argv[2]])
    if len(sys.argv) == 3 and sys.argv[1] == "--background-queue":
        from .background import run

        run(sys.argv[2])
        return 0
    smoke_image = sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == "--smoke-ui" else None
    app = QApplication(sys.argv[:1] if smoke_image else sys.argv)
    app.setFont(QFont(".AppleSystemUIFont", 13))
    app.setApplicationName("VideoShadows")
    app.setOrganizationName("ShadowfetchStudio")
    if not adopt_videobot_library(interactive=not smoke_image):
        return 1
    window = MainWindow()
    window.show()
    if smoke_image:
        smoke_job = os.environ.get("VIDEOSHADOWS_SMOKE_JOB")
        if smoke_job:
            from .player import MediaDialog

            preview = MediaDialog(window, next(j for j in window.store.rows() if j["id"] == smoke_job))
            preview.show()
            preview.player.play()
            QTimer.singleShot(
                2000,
                lambda: (
                    ok := preview.player.duration() > 0 and preview.player.position() > 0,
                    preview.grab().save(smoke_image),
                    preview.close(),
                    window.close(),
                    app.exit(0 if ok else 1),
                ),
            )
        else:
            QTimer.singleShot(300, lambda: (window.grab().save(smoke_image), window.close()))
    result = app.exec()
    delete(window)
    return result


if __name__ == "__main__":
    sys.exit(main())
