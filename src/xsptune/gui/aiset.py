"""“Create with AI…”: instructions for an AI agent (Codex, Claude Code…) to make a sound set.

The app does not talk to any AI service: it writes instructions the user copies into their agent. They give
the agent the full ``xsptune`` command of this installation and the sets folder, where the finished set
appears in Tones by itself. Everything else (format, limits, recipe) is in ``xsptune sets guide``.
"""
from __future__ import annotations

import shlex
import shutil
import sys

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (QButtonGroup, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QPushButton, QRadioButton, QVBoxLayout)

from .. import tonesets
from ..i18n import _
from .pages import heading, paragraph, set_flag


def xsptune_command() -> str:
    """How an agent runs this installation's command line (same Python, so it works without a PATH entry)."""
    return f"{shlex.quote(sys.executable)} -m xsptune"


def instructions(create: bool, describe: str, files: str, name: str) -> str:
    cmd = xsptune_command()
    folder = str(tonesets.inbox_dir())
    if create:
        task = _("Create new, original sounds for it: {describe}").format(
            describe=describe.strip() or _("(ask me what they should sound like)"))
    else:
        task = _("Use my own sounds from {folder} (choose the best part of each and which tone it suits, "
                 "unless I say otherwise).").format(folder=files.strip() or _("(ask me where they are)"))
    return "\n".join([
        _("I want a sound set for my Xiaomi Sound Pocket speaker, made with XSPtune."),
        task,
        _("Set name: {name}").format(name=name.strip() or _("(suggest one)")),
        "",
        _("First run this command and follow the guide it prints exactly (format, the speaker's limits and "
          "every step):"),
        f"{cmd} sets guide",
        "",
        _("Use this command for every XSPtune step: {cmd}").format(cmd=cmd),
        _("The set must end up in {folder} (the commands write there by default): XSPtune picks it up from "
          "there by itself. If you cannot write there, ask me for permission.").format(folder=folder),
        _("When it is ready, tell me to switch to XSPtune → Tones to listen to it and import it, and ask me "
          "what to change. Do not write anything to the speaker."),
    ])


class AiSetDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Create a sound set with AI"))
        self.setMinimumWidth(620)
        box = QVBoxLayout(self)
        box.setContentsMargins(22, 20, 22, 18)
        box.setSpacing(10)
        box.addWidget(heading(_("Create a sound set with AI"), 1.3))
        box.addWidget(paragraph(_(
            "Copy these instructions into an AI agent that can run commands on this computer, such as Codex or "
            "Claude Code. It makes the set and saves it in your sets folder; the set then appears in Tones, "
            "ready to listen to and import.")))

        self.create = QRadioButton(_("Create new sounds from a description"))
        self.files = QRadioButton(_("Use sounds I already have"))
        group = QButtonGroup(self)
        for b in (self.create, self.files):
            group.addButton(b)
            box.addWidget(b)
        self.create.setChecked(True)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        self.describe_label = QLabel(_("Description"))
        self.describe = QLineEdit()
        self.describe.setPlaceholderText(_("e.g. calm wooden chimes, like a Japanese garden"))
        self.folder_label = QLabel(_("Folder"))
        self.folder = QLineEdit()
        self.folder.setPlaceholderText(_("the folder with your sounds"))
        self.browse = QPushButton(_("Choose…"))
        self.browse.clicked.connect(self._choose)
        self.name = QLineEdit()
        self.name.setPlaceholderText(_("e.g. Garden"))
        self.name.setMaxLength(40)
        grid.addWidget(self.describe_label, 0, 0)
        grid.addWidget(self.describe, 0, 1, 1, 2)
        grid.addWidget(self.folder_label, 1, 0)
        grid.addWidget(self.folder, 1, 1)
        grid.addWidget(self.browse, 1, 2)
        grid.addWidget(QLabel(_("Set name")), 2, 0)
        grid.addWidget(self.name, 2, 1, 1, 2)
        box.addLayout(grid)

        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setMinimumHeight(270)
        self.text.setAccessibleName(_("Instructions for the AI agent"))
        box.addWidget(self.text)

        missing = [t for t in ("lame", "ffmpeg") if not shutil.which(t)]
        self.tools = paragraph(_("The agent needs {tools} to make sets; it will offer to install them "
                                 "(macOS: brew install {tools}).").format(tools=" ".join(missing)) if missing else "",
                               muted=False)
        self.tools.setProperty("warning", True)
        self.tools.setVisible(bool(missing))
        box.addWidget(self.tools)
        self.status = paragraph()
        box.addWidget(self.status)

        row = QHBoxLayout()
        folder = QPushButton(_("Open sets folder"))
        folder.clicked.connect(self.open_folder)
        row.addWidget(folder)
        row.addStretch(1)
        close = QPushButton(_("Close"))
        close.clicked.connect(self.accept)
        self.copy = QPushButton(_("Copy instructions"))
        self.copy.setProperty("primary", True)
        self.copy.setDefault(True)
        self.copy.clicked.connect(self._copy)
        row.addWidget(close)
        row.addWidget(self.copy)
        box.addLayout(row)

        for w in (self.describe, self.folder, self.name):
            w.textChanged.connect(self._update)
        group.buttonToggled.connect(lambda *_a: self._update())
        self._update()

    def _choose(self) -> None:
        path = QFileDialog.getExistingDirectory(self, _("Folder with your sounds"))
        if path:
            self.folder.setText(path)

    def _update(self) -> None:
        create = self.create.isChecked()
        for w in (self.describe_label, self.describe):
            w.setVisible(create)
        for w in (self.folder_label, self.folder, self.browse):
            w.setVisible(not create)
        self.text.setPlainText(instructions(create, self.describe.text(), self.folder.text(), self.name.text()))
        self.status.setText("")

    def _copy(self) -> None:
        QGuiApplication.clipboard().setText(self.text.toPlainText())
        self.status.setText(_("Copied. Paste it into your AI agent; the set will appear in Tones when it is ready."))
        set_flag(self.status, "muted", False)

    @staticmethod
    def open_folder() -> None:
        folder = tonesets.inbox_dir()
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
