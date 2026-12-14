"""Choose the Database Connector group of an application (Round 23).

One editable drop-down (type to filter) over the groups read from script_groups.json next to the Connector
exe. The dialog only reads that file; Browse... saves the exe path in app.db right away. It never writes the
application -> group mapping: the Test Progress screen does that after OK.
"""

from __future__ import annotations

import logging
import sqlite3

from PySide6.QtCore import QModelIndex, QSortFilterProxyModel, Qt
from PySide6.QtGui import QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QHBoxLayout, QStyledItemDelegate,
                               QStyleOptionViewItem, QVBoxLayout, QWidget)

from ..config import ConnectorConfig
from ..services.connector_groups import (ConnectorGroup, GroupListStatus, name_matches, preselect_index,
                                         read_groups)
from ..services.connector_handoff import connector_exe_path
from ..storage.app_db import CONNECTOR_PATH_KEY, AppDb
from .dialogs import error
from .i18n import t
from .widgets import button, label

log = logging.getLogger(__name__)

SECONDARY_ROLE = Qt.UserRole + 1          # "<n> scripts · profile <p>" under the group name

_STATUS_MESSAGE = {
    GroupListStatus.NO_PATH: "conn.pick_missing",
    GroupListStatus.PATH_NOT_FOUND: "conn.pick_missing",
    GroupListStatus.NO_FILE: "conn.pick_missing",
    GroupListStatus.UNREADABLE: "conn.pick_unreadable",
    GroupListStatus.EMPTY: "conn.pick_empty",
}


def first_line(application: str | None) -> str:
    """The application name as shown to the user (first line of the cell, trimmed)."""
    lines = str(application or "").strip().splitlines()
    return lines[0].strip() if lines else ""


class _TwoLineDelegate(QStyledItemDelegate):
    """Drop-down rows: group name, and the secondary text on a second line."""

    def initStyleOption(self, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        super().initStyleOption(option, index)
        secondary = index.data(SECONDARY_ROLE)
        if secondary:
            option.text = f"{option.text}\n{secondary}"


class _GroupFilter(QSortFilterProxyModel):
    """Keeps the rows whose group name contains the typed text (connector_groups.name_matches)."""

    def __init__(self, groups: list[ConnectorGroup], parent: QWidget | None = None):
        super().__init__(parent)
        self._groups = groups
        self._text = ""

    def set_text(self, text: str) -> None:
        if hasattr(self, "beginFilterChange"):          # Qt >= 6.10: invalidateFilter() is deprecated
            self.beginFilterChange()
            self._text = text
            self.endFilterChange(QSortFilterProxyModel.Direction.Rows)
        else:                                            # older PySide6 (pyproject allows >= 6.7)
            self._text = text
            self.invalidateFilter()

    def filterAcceptsRow(self, source_row: int, source_parent: QModelIndex) -> bool:
        if not self._text or source_row >= len(self._groups):
            return True
        return name_matches(self._groups[source_row], self._text)


class GroupPickerDialog(QDialog):
    def __init__(self, appdb: AppDb, conn: ConnectorConfig, application: str,
                 current: tuple[str, str] | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.appdb, self.conn, self.application, self.current = appdb, conn, application, current
        self._groups: list[ConnectorGroup] = []
        self.setWindowTitle(t("conn.pick_title"))
        self.setMinimumWidth(460)

        self._model = QStandardItemModel(self)
        self._proxy = _GroupFilter(self._groups, self)
        self._proxy.setSourceModel(self._model)
        self.combo = QComboBox()
        self.combo.setEditable(True)
        self.combo.setInsertPolicy(QComboBox.NoInsert)
        self.combo.setCompleter(None)                    # filtering is done by the proxy, not inline completion
        self.combo.setModel(self._proxy)
        self.combo.setItemDelegate(_TwoLineDelegate(self.combo))
        self.combo.lineEdit().textEdited.connect(self.set_filter)
        self.combo.lineEdit().textChanged.connect(lambda _=None: self._sync())
        self.combo.currentIndexChanged.connect(lambda _=None: self._sync())

        self.detail = label("", "muted")
        self.message = label("", wrap_text=True)
        self.browse_btn = button(t("conn.pick_browse"))
        self.browse_btn.clicked.connect(self._browse)
        self.ok_btn = button(t("ok"), primary=True)
        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn = button(t("cancel"))
        self.cancel_btn.clicked.connect(self.reject)

        lay = QVBoxLayout(self)
        self.title = label(t("conn.pick_label", app=first_line(application)))
        for lab in (self.title, self.detail, self.message):  # names come from shared files: never markup
            lab.setTextFormat(Qt.PlainText)
        lay.addWidget(self.title)
        lay.addWidget(self.combo)
        lay.addWidget(self.detail)
        lay.addWidget(self.message)
        row = QHBoxLayout()
        row.addWidget(self.browse_btn)
        row.addStretch(1)
        row.addWidget(self.ok_btn)
        row.addWidget(self.cancel_btn)
        lay.addLayout(row)
        self.reload()

    # ------------------------------------------------------------------ list
    def reload(self) -> None:
        """Read the groups again from the exe path in use (app.db first, then config.toml)."""
        path = connector_exe_path(self.appdb.get_setting(CONNECTOR_PATH_KEY), self.conn)
        result = read_groups(path)
        self._proxy.set_text("")
        self._model.clear()
        self._groups[:] = list(result.groups)            # the proxy holds the same list object
        for g in self._groups:
            item = QStandardItem(g.group_name)
            secondary = t("conn.pick_secondary", n=g.script_count, profile=g.profile_name)
            item.setData(secondary, SECONDARY_ROLE)
            item.setToolTip(secondary)
            self._model.appendRow(item)
        key = _STATUS_MESSAGE.get(result.status)
        self.message.setText(t(key) if key else "")
        self.message.setVisible(key is not None)
        self.combo.setEnabled(bool(self._groups))
        index = preselect_index(self._groups, self.application, self.current) if self._groups else None
        self.combo.setCurrentIndex(-1 if index is None else index)
        if index is None:
            self.combo.setEditText("")
        self._sync()

    def set_filter(self, text: str) -> None:
        """Show only the groups whose name contains text (case ignored); keep what the user typed."""
        self._proxy.set_text(text)
        if self.combo.lineEdit().text() != text:
            self.combo.setEditText(text)
        self._sync()

    def visible_groups(self) -> list[ConnectorGroup]:
        return [self._groups[self._source_row(r)] for r in range(self._proxy.rowCount())]

    def selected(self) -> ConnectorGroup | None:
        """The group of the current item, only if the edit text is exactly its name (half-typed = none)."""
        row = self.combo.currentIndex()
        if row < 0 or row >= self._proxy.rowCount():
            return None
        g = self._groups[self._source_row(row)]
        return g if self.combo.lineEdit().text() == g.group_name else None

    def _source_row(self, proxy_row: int) -> int:
        return self._proxy.mapToSource(self._proxy.index(proxy_row, 0)).row()

    def _sync(self) -> None:
        g = self.selected()
        self.ok_btn.setEnabled(g is not None)
        self.detail.setText(t("conn.pick_secondary", n=g.script_count, profile=g.profile_name) if g else "")

    # ------------------------------------------------------------------ Browse...
    def _browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, t("conn.pick_browse_title"), "", "DatabaseConnector (*.exe)")
        if not path:
            return
        try:
            self.appdb.set_setting(CONNECTOR_PATH_KEY, path)
        except sqlite3.Error:                            # app.db locked (e.g. the scheduled job)
            log.warning("Could not save the Database Connector path in app.db", exc_info=True)
            error(self, t("conn.db_error"))
            return
        self.reload()
