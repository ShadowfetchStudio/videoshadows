"""Paged native controls with job-ID selection, avoiding Qt's virtual AX cell cache."""

from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import QAbstractTableModel, QEvent, QItemSelectionModel, QModelIndex, QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

_STATUS_NAMES = {
    "queued": "Queued",
    "running": "Running",
    "failed": "Failed",
    "cancelled": "Cancelled",
    "completed": "Completed",
}


def _shorten_path(text: str) -> str:
    home = str(Path.home())
    if text.startswith(home):
        return "~" + text[len(home) :]
    return text


class RowsModel(QAbstractTableModel):
    def __init__(self, columns, parent=None):
        super().__init__(parent)
        self.columns, self.values = columns, []

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.values)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else self.columns

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if index.isValid() and role == Qt.ItemDataRole.DisplayRole:
            return self.values[index.row()][index.column()]


class StableTable(QWidget):
    """Reuse at most 100 ordinary checkbox rows; no native virtual table cells."""

    doubleClicked = Signal(QModelIndex)
    PAGE_SIZE = 100

    def __init__(self, columns):
        super().__init__()
        self._model = RowsModel(columns, self)
        self._selection = QItemSelectionModel(self._model, self)
        self._selection.selectionChanged.connect(self._sync_checks)
        self._items, self._slots, self._labels = {}, [], []
        self._page = 0
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.scroll = QScrollArea(objectName="listScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget(objectName="listCanvas")
        self._list = QVBoxLayout(content)
        self._list.setContentsMargins(2, 2, 2, 2)
        self._list.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._list.setSpacing(6)

        self._empty_box = QWidget(objectName="emptyState")
        empty_layout = QVBoxLayout(self._empty_box)
        empty_layout.setContentsMargins(24, 48, 24, 48)
        empty_layout.setSpacing(6)
        empty_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_title = QLabel("Nothing here yet", objectName="emptyTitle")
        self._empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_sub = QLabel("", objectName="muted")
        self._empty_sub.setWordWrap(True)
        self._empty_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(self._empty_title)
        empty_layout.addWidget(self._empty_sub)
        self._list.addWidget(self._empty_box)

        self.scroll.setWidget(content)
        layout.addWidget(self.scroll, 1)

        self.pager = QWidget()
        footer = QHBoxLayout(self.pager)
        footer.setContentsMargins(0, 2, 0, 0)
        self.previous = QPushButton("Previous 100")
        self.previous.clicked.connect(lambda: self._change_page(-1))
        self.next = QPushButton("Next 100")
        self.next.clicked.connect(lambda: self._change_page(1))
        self.page_label = QLabel(objectName="muted")
        self.page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for w, s in ((self.previous, 0), (self.page_label, 1), (self.next, 0)):
            footer.addWidget(w, s)
        layout.addWidget(self.pager)
        self._render()

    def set_empty_state(self, title: str, subtitle: str = ""):
        self._empty_title.setText(title)
        self._empty_sub.setText(subtitle)
        self._empty_sub.setVisible(bool(subtitle))

    def model(self):
        return self._model

    def selectionModel(self):
        return self._selection

    def selectedIndexes(self):
        return self._selection.selectedIndexes()

    def setHorizontalHeaderLabels(self, labels):
        self._labels = labels

    def rowCount(self):
        return len(self._model.values)

    def item(self, row, column):
        if not 0 <= row < self.rowCount():
            return None
        value = self._model.values[row][column]
        key = (self._model.values[row][4], column, value)
        if key not in self._items:
            self._items[key] = SimpleNamespace(text=lambda: value)
        return self._items[key]

    def selectRow(self, row):
        self._selection.select(
            self._model.index(row, 0),
            QItemSelectionModel.SelectionFlag.ClearAndSelect | QItemSelectionModel.SelectionFlag.Rows,
        )

    def replace_rows(self, values):
        selected = {self._model.values[i.row()][4] for i in self._selection.selectedRows()}
        old_ids = [v[4] for v in self._model.values]
        new_ids = [v[4] for v in values]
        # This model stores selection only. Native accessibility sees ordinary
        # checkbox/label widgets, never virtual cells tied to model row indexes.
        with QSignalBlocker(self._selection):
            self._model.beginResetModel()
            self._model.values = values
            self._model.endResetModel()
            for row, value in enumerate(values):
                if value[4] in selected:
                    self._selection.select(
                        self._model.index(row, 0),
                        QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows,
                    )
        if old_ids != new_ids:
            self._page = 0
        incoming = {value[4]: value for value in values}
        self._items = {k: v for k, v in self._items.items() if k[0] in incoming and incoming[k[0]][k[1]] == k[2]}
        self._render()

    def _change_page(self, delta):
        self._page = max(0, min(self._page + delta, max(0, (self.rowCount() - 1) // self.PAGE_SIZE)))
        self._render()
        self.scroll.verticalScrollBar().setValue(0)

    def _toggle(self, slot, checked):
        row = self._page * self.PAGE_SIZE + slot
        if row >= self.rowCount():
            return
        flag = QItemSelectionModel.SelectionFlag.Select if checked else QItemSelectionModel.SelectionFlag.Deselect
        self._selection.select(self._model.index(row, 0), flag | QItemSelectionModel.SelectionFlag.Rows)

    def _sync_checks(self, *_):
        selected = {i.row() for i in self._selection.selectedRows()}
        for slot, (widget, check, _title, _details, _badge) in enumerate(self._slots):
            is_sel = self._page * self.PAGE_SIZE + slot in selected
            with QSignalBlocker(check):
                check.setChecked(is_sel)
            sel_val = "true" if is_sel else "false"
            if widget.property("selected") != sel_val:
                widget.setProperty("selected", sel_val)
                widget.style().unpolish(widget)
                widget.style().polish(widget)
        count = len(selected)
        start = self._page * self.PAGE_SIZE
        self.page_label.setText(
            f"{start + 1 if self.rowCount() else 0}–{min(start + self.PAGE_SIZE, self.rowCount())} of {self.rowCount()} · {count} selected"
        )

    def _format_row(self, value):
        # Queue rows: [Title, Status, Tries, Output/error, ID, Priority, Scheduled]
        # Library rows: [Title, Project, Tags, Folder, ID]
        if len(value) >= 7 and value[1] in _STATUS_NAMES:
            status_key = value[1]
            badge_text, badge_kind = _STATUS_NAMES[status_key], status_key
            parts = []
            if value[3]:
                parts.append(_shorten_path(str(value[3])))
            tries = str(value[2])
            if tries and tries != "0":
                parts.append(f"{tries} {'try' if tries == '1' else 'tries'}")
            if value[5] and str(value[5]) != "0":
                parts.append(f"Priority {value[5]}")
            if value[6] and value[6] != "Now":
                parts.append(f"Scheduled {value[6]}")
            detail = " · ".join(parts) if parts else "Ready to run"
            return badge_text, badge_kind, detail
        badge_text = str(value[1]).strip() if len(value) > 1 and value[1] else ""
        badge_kind = "project" if badge_text else ""
        parts = []
        if len(value) > 2 and value[2]:
            parts.append(str(value[2]))
        if len(value) > 3 and value[3]:
            parts.append(_shorten_path(str(value[3])))
        detail = " · ".join(parts)
        return badge_text, badge_kind, detail

    def _render(self):
        total = self.rowCount()
        self._empty_box.setVisible(total == 0)
        start = self._page * self.PAGE_SIZE
        values = self._model.values[start : start + self.PAGE_SIZE]
        while len(self._slots) < len(values):
            slot = len(self._slots)
            widget = QFrame(objectName="listRow")
            widget.setProperty("selected", "false")
            row = QHBoxLayout(widget)
            row.setContentsMargins(12, 10, 12, 10)
            row.setSpacing(10)
            check = QCheckBox()
            check.setFixedWidth(22)
            check.toggled.connect(lambda checked, n=slot: self._toggle(n, checked))
            text = QVBoxLayout()
            text.setSpacing(3)
            top = QHBoxLayout()
            top.setSpacing(8)
            title = QLabel(objectName="rowTitle")
            badge = QLabel(objectName="statusBadge")
            details = QLabel(objectName="rowSub")
            for label in (title, badge, details):
                label.setTextFormat(Qt.TextFormat.PlainText)
                label.setProperty("slot", slot)
                label.installEventFilter(self)
            title.setWordWrap(True)
            details.setWordWrap(True)
            top.addWidget(title, 1)
            top.addWidget(badge, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            text.addLayout(top)
            text.addWidget(details)
            row.addWidget(check, 0, Qt.AlignmentFlag.AlignTop)
            row.addLayout(text, 1)
            widget.setProperty("slot", slot)
            widget.installEventFilter(self)
            self._list.addWidget(widget)
            self._slots.append((widget, check, title, details, badge))
        for slot, (widget, check, title, details, badge) in enumerate(self._slots):
            widget.setVisible(slot < len(values))
            if slot >= len(values):
                continue
            value = values[slot]
            title.setText(value[0])
            check.setAccessibleName("Select " + value[0])
            badge_text, badge_kind, detail = self._format_row(value)
            badge.setVisible(bool(badge_text))
            if badge_text:
                badge.setText(badge_text)
                if badge.property("kind") != badge_kind:
                    badge.setProperty("kind", badge_kind)
                    badge.style().unpolish(badge)
                    badge.style().polish(badge)
            details.setText(detail[:320] + ("…" if len(detail) > 320 else ""))
            details.setToolTip(detail)
        self.pager.setVisible(total > self.PAGE_SIZE)
        self.previous.setEnabled(self._page > 0)
        self.next.setEnabled(start + self.PAGE_SIZE < total)
        self._sync_checks()

    def eventFilter(self, target, event):
        row = self._page * self.PAGE_SIZE + int(target.property("slot") or 0)
        if row < self.rowCount():
            if event.type() == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton:
                if event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier):
                    self._toggle(row - self._page * self.PAGE_SIZE, not self._selection.isRowSelected(row))
                else:
                    self.selectRow(row)
                return True
            if event.type() == QEvent.Type.MouseButtonDblClick:
                self.selectRow(row)
                self.doubleClicked.emit(self._model.index(row, 0))
                return True
        return super().eventFilter(target, event)
