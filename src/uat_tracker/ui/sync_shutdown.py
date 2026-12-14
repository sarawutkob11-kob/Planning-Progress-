"""B5 (spec "Sync bug fixes", AC-27..AC-35): a sync thread is never destroyed while it still runs.

- Every place that stops a SyncThread hands it to `retire()`: when the thread has not finished after its stop
  wait, its owner keeps it in a `RetiredSyncThreads` list until `finished` (then it is released and
  `deleteLater()`'d). No reference is set to None before that.
- Closing the app while a sync still runs shows a "please wait" window instead of blocking the UI thread; after
  QUIT_FORCE_AFTER_S seconds it offers "Force close" with a warning about a hidden EXCEL.EXE.
"""

from __future__ import annotations

import logging
import os
from typing import Callable

from PySide6.QtCore import QObject, QTimer, Signal, Slot
from PySide6.QtWidgets import QDialog, QHBoxLayout, QVBoxLayout

from .i18n import t
from .widgets import button, label

log = logging.getLogger(__name__)

QUIT_FORCE_AFTER_S = 15          # "Force close" appears after this many seconds (code constant only, per spec)
QUIT_POLL_MS = 200               # how often the "please wait" window checks the threads


def _exit_now() -> None:
    """Force close: end the process without waiting for the sync thread (tests replace this)."""
    os._exit(1)


def is_running(thread) -> bool:
    running = getattr(thread, "isRunning", None)
    return bool(running()) if callable(running) else False


class RetiredSyncThreads(QObject):
    """Threads that were asked to stop but may still run. Kept referenced until they finish (AC-27/AC-28)."""

    released = Signal()          # one retired thread finished and was let go

    def __init__(self) -> None:
        super().__init__()
        self._threads: list = []

    def keep(self, thread) -> None:
        if not is_running(thread) or any(th is thread for th in self._threads):
            return
        self._threads.append(thread)
        thread.finished.connect(self._on_finished)
        if not is_running(thread):                       # finished before the connect: nothing will come
            self._release(thread)

    @Slot()
    def _on_finished(self) -> None:
        self._release(self.sender())

    def _release(self, thread) -> None:
        for i, th in enumerate(self._threads):
            if th is thread:
                del self._threads[i]
                thread.deleteLater()
                self.released.emit()
                return

    def threads(self) -> list:
        """Every thread still kept (also one that finished a moment ago and is about to be released)."""
        return list(self._threads)

    def running(self) -> list:
        return [th for th in self._threads if is_running(th)]


def retire(thread, keeper: RetiredSyncThreads, wait_ms: int | None = None) -> bool:
    """Ask `thread` to stop (waiting up to wait_ms; None = the thread's own default). True = it has finished;
    False = it still runs and `keeper` now holds the reference."""
    if wait_ms is None:
        thread.stop()
    else:
        thread.stop(wait_ms)
    keeper.keep(thread)                                  # only kept while it still runs
    if not any(th is thread for th in keeper.threads()):
        return True                                      # (also: finished during keep(); nothing will follow)
    log.warning("Sync thread still running after stop; kept until it finishes")
    return False


class QuitWaitDialog(QDialog):
    """'Please wait' while the sync finishes (AC-30); 'Force close' after QUIT_FORCE_AFTER_S seconds (AC-31/32)."""

    def __init__(self, pending: Callable[[], list], on_done: Callable[[], None]) -> None:
        super().__init__(None)
        self._pending, self._on_done, self._done = pending, on_done, False
        self.setWindowTitle(t("app"))
        self.setMinimumWidth(420)
        lay = QVBoxLayout(self)
        self.msg = label(t("quit.wait"), wrap_text=True)
        self.warn = label(t("quit.force_warn"), "muted", wrap_text=True)
        self.force_btn = button(t("quit.force"))
        self.force_btn.clicked.connect(self._force)
        lay.addWidget(self.msg)
        lay.addWidget(self.warn)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.force_btn)
        lay.addLayout(row)
        self.warn.hide()
        self.force_btn.hide()
        self.poll = QTimer(self)
        self.poll.setInterval(QUIT_POLL_MS)
        self.poll.timeout.connect(self.check)
        self.poll.start()
        self.force_timer = QTimer(self)
        self.force_timer.setSingleShot(True)
        self.force_timer.setInterval(int(QUIT_FORCE_AFTER_S * 1000))
        self.force_timer.timeout.connect(self.offer_force)
        self.force_timer.start()

    def check(self) -> None:
        if not self._done and not self._pending():
            self._finish()

    def offer_force(self) -> None:
        if not self._done:
            self.warn.show()
            self.force_btn.show()

    def _finish(self) -> None:
        self._done = True
        self.poll.stop()
        self.force_timer.stop()
        self.hide()
        self._on_done()

    def _force(self) -> None:
        log.warning("Force close while the Excel sync is still running (%d thread(s)); a hidden EXCEL.EXE may "
                    "keep the Excel file open", len(self._pending()))
        self._done = True
        _exit_now()

    def reject(self) -> None:                            # Esc: keep waiting
        pass

    def closeEvent(self, e) -> None:                     # noqa: N802 (Qt name) - the window's X: keep waiting
        if not self._done:
            e.ignore()


def quit_when_idle(pending: Callable[[], list], quit_app: Callable[[], None]) -> QuitWaitDialog | None:
    """Quit now when no sync thread runs (AC-29); else show the 'please wait' window (AC-30)."""
    if not pending():
        quit_app()
        return None
    dlg = QuitWaitDialog(pending, quit_app)
    dlg.show()
    return dlg
