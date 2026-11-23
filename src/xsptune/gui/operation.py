"""Backup and write, shown inside the main window instead of separate dialogs.

The page has three moments: review (what will be written, with "Write to speaker"), progress (a list
of steps, each pending, running, done or failed, plus a progress bar) and result (what happened and
what to do next). While it runs, the window locks navigation so the operation cannot be left halfway.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QPlainTextEdit, QProgressBar, QPushButton, QVBoxLayout,
                               QWidget)

from ..i18n import _
from .colors import accent, status_for
from .pages import Card, Page, change_lines, heading, paragraph

# "running" is animated (see Step.tick); "action" is a step the user does (restart the speaker)
ICONS = {"pending": "○", "done": "✓", "failed": "✕", "skipped": "–", "action": "→"}
SPINNER = "◐◓◑◒"


class Step(QWidget):
    def __init__(self, text: str):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 2, 0, 2)
        self.icon = QLabel()
        self.icon.setFixedWidth(22)
        self.icon.setAlignment(Qt.AlignCenter)
        self.text = QLabel(text)
        self.text.setWordWrap(True)
        row.addWidget(self.icon)
        row.addWidget(self.text, 1)
        self.frame = 0
        self.set("pending")

    def set(self, state: str) -> None:
        self.state = state
        self.icon.setText(SPINNER[self.frame % 4] if state == "running" else ICONS[state])
        font = self.text.font()
        font.setBold(state in ("running", "action"))
        self.text.setFont(font)
        self.text.setProperty("muted", state in ("pending", "skipped"))
        self.text.style().unpolish(self.text)
        self.text.style().polish(self.text)
        self.paint_icon()

    def paint_icon(self) -> None:
        kind = {"done": "ok", "failed": "danger"}.get(self.state)
        color = status_for(self, kind).name() if kind else \
            accent(self.palette()).name() if self.state in ("running", "action") else ""
        self.icon.setStyleSheet(f"color: {color}; font-weight: 700" if color else "")

    def tick(self) -> None:
        if self.state == "running":
            self.frame += 1
            self.icon.setText(SPINNER[self.frame % 4])


class OperationPage(Page):
    def __init__(self, win):
        super().__init__(win, "", "")
        self.title = self.body.itemAt(0).widget()

        # review
        self.review = Card()
        self.changes = QLabel()
        self.changes.setWordWrap(True)
        self.sectors = paragraph()
        self.review.box.addWidget(self.changes)
        self.review.box.addWidget(self.sectors)
        self.review.box.addWidget(paragraph(_(
            "The speaker switches to maintenance mode, you authorize the write, and each sector is written and "
            "read back to verify it. Keep the cable connected until it finishes.")))
        row = QHBoxLayout()
        self.go = QPushButton(_("Write to speaker"))
        self.go.setProperty("primary", True)
        self.back_btn = QPushButton(_("Cancel"))
        row.addStretch(1)
        row.addWidget(self.back_btn)
        row.addWidget(self.go)
        self.review.box.addLayout(row)
        self.body.addWidget(self.review)

        # progress
        self.progress = Card()
        self.steps_box = QVBoxLayout()
        self.progress.box.addLayout(self.steps_box)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.detail = paragraph()
        self.progress.box.addWidget(self.bar)
        self.progress.box.addWidget(self.detail)
        row = QHBoxLayout()
        row.addStretch(1)
        self.cancel = QPushButton(_("Cancel"))
        row.addWidget(self.cancel)
        self.progress.box.addLayout(row)
        self.body.addWidget(self.progress)

        # result: a coloured mark and a heading say at a glance whether it worked
        self.result = Card()
        top = QHBoxLayout()
        top.setSpacing(10)
        self.result_icon = heading("", 1.6)
        self.result_icon.setWordWrap(False)
        self.result_title = heading("", 1.15)
        top.addWidget(self.result_icon, 0, Qt.AlignTop)
        top.addWidget(self.result_title, 1)
        self.result.box.addLayout(top)
        self.result_text = QLabel()
        self.result_text.setWordWrap(True)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(160)
        self.log.hide()
        self.more = QPushButton(_("Show details"))
        self.more.setFlat(True)
        self.more.clicked.connect(lambda: (self.log.show(), self.more.hide()))
        row = QHBoxLayout()
        row.addWidget(self.more)
        row.addStretch(1)
        self.done = QPushButton(_("Done"))
        self.done.setProperty("primary", True)
        row.addWidget(self.done)
        self.result.box.addWidget(self.result_text)
        self.result.box.addWidget(self.log)
        self.result.box.addLayout(row)
        self.body.addWidget(self.result)
        self.finish()
        self.steps: list[Step] = []
        self.ok: bool | None = None
        self.spin = QTimer(self, interval=250)
        self.spin.timeout.connect(lambda: [s.tick() for s in self.steps])

    # ------------------------------------------------------------------------------- moments
    def show_review(self, plan) -> None:
        self.title.setText(_("Write to the speaker"))
        self.changes.setText("\n".join("•  " + t for t in change_lines(plan.changes)))
        n = len(plan.sectors)
        self.sectors.setText(_("1 memory sector of 4 KiB will be written.") if n == 1 else
                             _("{n} memory sectors of 4 KiB will be written.").format(n=n))
        self.review.show()
        self.progress.hide()
        self.result.hide()

    def start(self, kind: str, authorize_text: str) -> None:
        self.title.setText(_("Backup") if kind == "backup" else _("Writing to the speaker"))
        while self.steps_box.count():
            w = self.steps_box.takeAt(0).widget()
            w.setParent(None)
            w.deleteLater()
        work = _("Read the whole memory (about a minute)") if kind == "backup" else _("Write and verify each sector")
        self.steps = [Step(t) for t in (_("Switch the speaker to maintenance mode"), authorize_text, work,
                                        _("Restart the speaker"))]
        for s in self.steps:
            self.steps_box.addWidget(s)
        self.bar.setRange(0, 0)
        self.bar.show()
        self.detail.setText("")
        self.detail.show()
        self.cancel.hide()
        try:
            self.cancel.clicked.disconnect()     # one run's cancel must never reach a later run
        except (RuntimeError, TypeError):
            pass
        self.review.hide()
        self.progress.show()
        self.result.hide()
        self.spin.start()
        self.step(0)

    def step(self, index: int, detail: str = "") -> None:
        for i, s in enumerate(self.steps):
            if i < index and s.state != "skipped":
                s.set("done")
            elif i == index:
                s.set("running")
        self.detail.setText(detail)

    def skip(self, index: int) -> None:
        self.steps[index].set("skipped")

    def set_progress(self, done: int, total: int, detail: str) -> None:
        self.bar.setRange(0, total)
        self.bar.setValue(done)
        self.detail.setText(detail)

    def show_result(self, ok: bool, text: str, log: str = "") -> None:
        self.spin.stop()
        for s in self.steps:
            if s.state == "running":
                s.set("done" if ok else "failed")
        if ok and self.steps:
            self.steps[-1].set("action")     # restarting the speaker is the user's next action
        self.bar.hide()
        self.cancel.hide()
        self.detail.setText("")              # no progress text left over from the run
        self.detail.hide()
        self.ok = ok
        self.result_title.setText(_("Done") if ok else _("Not completed"))
        self.paint_result()
        self.result_text.setText(text)
        self.log.setPlainText(log)
        self.log.hide()
        self.more.setVisible(bool(log))
        self.result.show()

    def paint_result(self) -> None:
        if self.ok is None:
            return
        color = status_for(self, "ok" if self.ok else "danger").name()
        self.result_icon.setText("✓" if self.ok else "✕")
        self.result_icon.setStyleSheet(f"color: {color}")

    def restyle(self) -> None:
        """Icon colours are set per widget: the window calls this when the system switches light/dark."""
        for s in self.steps:
            s.paint_icon()
        self.paint_result()
