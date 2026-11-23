"""Run blocking work off the GUI thread.

Workspace edits go through one serial queue (``Queue``) so they are applied in the order the user made
them; ``run_async`` is for independent jobs such as switching the speaker to maintenance mode.
"""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal


class _Signals(QObject):
    done = Signal(object)
    failed = Signal(object)


class _Job(QRunnable):
    def __init__(self, fn: Callable, signals: _Signals):
        super().__init__()
        self.fn, self.signals = fn, signals
        self.setAutoDelete(True)

    def run(self) -> None:
        try:
            result = self.fn()
        except Exception as exc:  # noqa: BLE001 - every failure is reported to the GUI
            self.signals.failed.emit(exc)
        else:
            self.signals.done.emit(result)


_keep: set[_Signals] = set()


def run_async(fn: Callable, on_done: Callable, on_fail: Callable, pool: QThreadPool | None = None) -> None:
    signals = _Signals()
    _keep.add(signals)

    def finish(handler):
        def call(value):
            _keep.discard(signals)
            handler(value)
        return call
    signals.done.connect(finish(on_done))
    signals.failed.connect(finish(on_fail))
    (pool or QThreadPool.globalInstance()).start(_Job(fn, signals))


class Queue(QObject):
    """Serial worker queue. ``idle`` is emitted when the last queued job has finished."""
    idle = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.pending = 0

    def submit(self, fn: Callable, on_done: Callable, on_fail: Callable) -> None:
        self.pending += 1

        def wrap(handler):
            def call(value):
                self.pending -= 1
                handler(value)
                if self.pending == 0:
                    self.idle.emit()
            return call
        run_async(fn, wrap(on_done), wrap(on_fail), self.pool)

    def busy(self) -> bool:
        return self.pending > 0
