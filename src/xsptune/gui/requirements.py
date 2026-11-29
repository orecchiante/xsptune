"""Requirements window: what XSPtune needs from the system, with buttons to install it.

Shown from Help ▸ Requirements, and once at start-up when something required is missing. Installing
opens a visible terminal with the official command (see :mod:`xsptune.requirements`); nothing is
installed silently.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QMessageBox,
                               QPushButton, QScrollArea, QVBoxLayout, QWidget)

from .. import requirements
from ..i18n import _
from .colors import is_dark, status_color


class RequirementsDialog(QDialog):
    def __init__(self, parent=None, reqs: list | None = None):
        super().__init__(parent)
        self.setWindowTitle(_("Requirements"))
        self.resize(640, 520)
        self.reqs = reqs
        intro = QLabel(_("XSPtune does not bundle other programs: what it needs is installed separately, from "
                         "official sources, so it stays up to date. “Install” opens a terminal window that "
                         "shows the official command while it runs."))
        intro.setWordWrap(True)
        self.body = QWidget()
        self.grid = QGridLayout(self.body)
        self.grid.setColumnStretch(1, 1)
        scroll = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
        scroll.setWidget(self.body)
        scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        self.again = buttons.addButton(_("Check again"), QDialogButtonBox.ActionRole)
        self.again.clicked.connect(lambda: self.refresh(recheck=True))
        buttons.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addWidget(intro)
        lay.addWidget(scroll, 1)
        lay.addWidget(buttons)
        self.refresh(recheck=reqs is None)

    def refresh(self, recheck: bool = False) -> None:
        if recheck or self.reqs is None:
            self.reqs = requirements.check()
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        dark = is_dark(self.palette())
        for row, req in enumerate(self.reqs):
            kind, mark = {True: ("ok", "✓"), False: ("danger" if req.required else "warning", "✗"),
                          None: ("neutral", "?")}[req.ok]
            sign = QLabel(mark)
            sign.setStyleSheet(f"color: {status_color(kind, dark)}; font-weight: bold; font-size: 16px;")
            state = {True: _("Installed"), False: _("Missing") if req.required else _("Optional, not installed"),
                     None: _("Check by hand")}[req.ok]
            text = QLabel(f"<b>{req.label}</b> · {state}<br>{req.detail}")
            text.setWordWrap(True)
            actions = QHBoxLayout()
            actions.addStretch(1)                           # buttons keep their natural width, right-aligned
            if req.command and req.ok is not True:
                b = QPushButton(_("Install…"))
                b.clicked.connect(lambda _c=False, r=req: self.install(r))
                actions.addWidget(b)
            if req.url:
                b = QPushButton(_("Official page"))
                b.clicked.connect(lambda _c=False, u=req.url: QDesktopServices.openUrl(QUrl(u)))
                actions.addWidget(b)
            box = QWidget()
            box.setLayout(actions)
            self.grid.addWidget(sign, row, 0)
            self.grid.addWidget(text, row, 1)
            self.grid.addWidget(box, row, 2)
        self.grid.setRowStretch(len(self.reqs), 1)

    def install(self, req) -> None:
        answer = QMessageBox.question(
            self, _("Install {name}").format(name=req.label),
            _("XSPtune will open a terminal window and run this official command:") + f"\n\n{req.command}\n\n"
            + _("It may ask for your password. Continue?"))
        if answer != QMessageBox.Yes:
            return
        if not requirements.run_in_terminal(req.command):
            QMessageBox.warning(self, _("Requirements"),
                                _("No terminal window could be opened. Run this command yourself:")
                                + f"\n\n{req.command}")

    def changeEvent(self, event) -> None:                   # live light/dark switch
        super().changeEvent(event)
        if event.type() == QEvent.PaletteChange and self.reqs is not None:
            self.refresh()
