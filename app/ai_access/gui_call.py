# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Run a function on the Qt GUI thread from another thread and wait for its
result (§149: every AI request runs on the GUI thread, so it sees one
consistent state of the project and may touch the canvas).

The GuiCaller lives on the GUI thread; `submit` emits a signal from the
caller's thread, which Qt delivers through the GUI thread's event loop
(a queued connection). The result, or the exception, comes back in a
concurrent.futures.Future.
"""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import Future
from typing import Any

from PySide6.QtCore import QObject, Qt, QThread, Signal, Slot


class GuiCaller(QObject):
    _call = Signal(object, object)          # (function, future)

    def __init__(self) -> None:
        super().__init__()
        self._call.connect(self._run, Qt.ConnectionType.QueuedConnection)

    def submit(self, fn: Callable[[], Any]) -> Future:
        """Run fn on the GUI thread; called from any thread."""
        fut: Future = Future()
        if QThread.currentThread() is self.thread():
            self._run(fn, fut)               # already on the GUI thread (tests)
        else:
            self._call.emit(fn, fut)
        return fut

    @Slot(object, object)
    def _run(self, fn: Callable[[], Any], fut: Future) -> None:
        if not fut.set_running_or_notify_cancel():
            return                           # the request gave up waiting
        try:
            fut.set_result(fn())
        except BaseException as exc:         # noqa: BLE001 — handed back to the request
            fut.set_exception(exc)
