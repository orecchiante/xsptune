"""Help page: answers to common problems, grouped by topic.

Each question opens and closes its answer (keyboard: Tab, then Space). Answers show only what applies to
this system and carry the action they talk about (Requirements, data folder, Home, copy a command) as a
button. The answers follow docs/safety.md and docs/platforms.md and never promise more than XSPtune does:
it does not write program code, so it cannot repair a speaker whose firmware no longer starts.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass

from PySide6.QtCore import QEvent, QPointF, QSize, Qt
from PySide6.QtGui import QFontDatabase, QGuiApplication, QIcon, QPainter, QPixmap, QPolygonF
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..i18n import _
from .pages import Card, Page, muted_color, paragraph

UNINSTALL = "uv tool uninstall xsptune"


@dataclass
class Entry:
    question: str
    answer: str
    action: str | None = None          # "requirements", "folder", "home" or "copy"
    command: str | None = None         # shown in monospace with a Copy button (action "copy")


def _password() -> str:
    if sys.platform == "darwin":
        return _("A Terminal window asks for the password you use to log in to your Mac. Nothing appears while "
                 "you type; that is normal. XSPtune never sees it: only its small USB helper gets administrator "
                 "rights. You can cancel in XSPtune until the password is accepted; a wrong or cancelled "
                 "password does nothing.")
    if sys.platform == "win32":
        return _("On Windows XSPtune needs no password: the WinUSB driver gives it access to the speaker.")
    return _("The system asks for your password in its own window (polkit). XSPtune never sees it: only its "
             "small USB helper gets administrator rights. A wrong or cancelled password does nothing.")


def _unsigned() -> str | None:
    if sys.platform == "darwin":
        return _("XSPtune's launcher is not signed (that needs a paid Apple account). Open it once, then go to "
                 "System Settings → Privacy & Security and choose Open Anyway.")
    if sys.platform == "win32":
        return _("XSPtune's launcher is not signed (that needs a paid Microsoft account). When Windows warns "
                 "you, choose More info → Run anyway.")
    return None


def sections() -> list[tuple[str, list[Entry]]]:
    install = [Entry(_("How do I uninstall XSPtune?"),
                     _("Run this command in a terminal and delete the XSPtune launcher. Your backups stay in the "
                       "data folder; delete it too if you no longer need them."), "copy", UNINSTALL)]
    unsigned = _unsigned()
    if unsigned:
        install.insert(0, Entry(_("The system says XSPtune cannot be opened"), unsigned))
    return [
        (_("Connecting the speaker"), [
            Entry(_("XSPtune says the speaker is not connected"),
                  _("Use a USB data cable: many cables only charge. Connect it directly to the computer, not "
                    "through a hub, and turn the speaker on (hold the power button until it lights up). If a "
                    "backup or write ended a moment ago, the speaker may still be in maintenance mode: unplug "
                    "the cable, wait about 10 seconds and turn it on again.")),
            Entry(_("Backup or write says libusb, a driver or a permission is missing"),
                  _("Something XSPtune needs from your system is not installed. Requirements shows what is "
                    "missing and installs it from the official source, in a window where you can follow every "
                    "step."), "requirements"),
        ]),
        (_("Backup and write"), [
            Entry(_("The speaker does not turn on after a backup or write"),
                  _("While the cable is connected after a backup or write, the speaker stays in maintenance mode "
                    "and plays nothing. Unplug the cable, wait about 10 seconds and hold the power button until "
                    "it lights up; if the battery is low, charge it first. XSPtune never changes the speaker's "
                    "program code. If it still does not start but XSPtune detects it, write again, or restore "
                    "factory settings and write.")),
            Entry(_("A write stopped halfway"),
                  _("Keep the cable connected and write again: XSPtune checks every sector and resumes where it "
                    "stopped. Then make a new backup.")),
            Entry(_("The backup was not accepted"),
                  _("XSPtune keeps a backup only when two full reads match and every check passes. Otherwise it "
                    "saves it apart, marked as rejected, and changes nothing. Keep the cable still, connect the "
                    "speaker directly to the computer and make a new backup.")),
            Entry(_("Where do I type my password?"), _password()),
        ]),
        (_("Sounds, name and equalizer"), [
            Entry(_("My phone still shows the old name"),
                  _("Phones and computers remember the name from the first pairing. Remove the speaker from their "
                    "Bluetooth list and pair it again.")),
            Entry(_("I want the original sounds, name or equalizer back"),
                  _("On Home, choose Restore factory settings and then write. They return to their values in your "
                    "first backup, which XSPtune keeps as your factory reference."), "home"),
            Entry(_("Why can't I change the tone volume or the auto-off time?"),
                  _("This speaker's firmware ignores those settings, so XSPtune does not offer them.")),
        ]),
        (_("Installation"), install),
        (_("Your data"), [
            Entry(_("Where are my backups?"),
                  _("In XSPtune's data folder. They contain your Bluetooth pairings: keep them private and never "
                    "share them, not even when reporting a problem."), "folder"),
            Entry(_("How do I report a problem?"),
                  _("Open an issue on XSPtune's GitHub page. Say what you did, your system and XSPtune's version "
                    "(Help → About XSPtune). Do not attach backups.")),
        ]),
    ]


def disclosure_icon(widget, open_: bool, size: int = 9) -> QIcon:
    """A macOS-style disclosure triangle in the secondary text colour (Apple HIG, Disclosure controls): it
    points inward from the leading edge when closed (right, or left in right-to-left languages) and down
    when open."""
    ratio = 3
    pix = QPixmap(size * ratio, size * ratio)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(ratio, ratio)
    p.setPen(Qt.NoPen)
    p.setBrush(muted_color(widget))
    if open_:
        points = [(1, 2.5), (size - 1, 2.5), (size / 2, size - 1.5)]
    elif widget.layoutDirection() == Qt.RightToLeft:
        points = [(size - 2.5, 1), (size - 2.5, size - 1), (1.5, size / 2)]
    else:
        points = [(2.5, 1), (2.5, size - 1), (size - 1.5, size / 2)]
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in points]))
    p.end()
    pix.setDevicePixelRatio(ratio)
    return QIcon(pix)


class Question(QWidget):
    """A question that opens and closes its answer."""

    def __init__(self, page: "HelpPage", entry: Entry):
        super().__init__()
        self.entry = entry
        self.toggle = QPushButton(entry.question, checkable=True)
        self.toggle.setProperty("faq", True)
        self.toggle.setIconSize(QSize(9, 9))
        self.toggle.setAccessibleName(entry.question)
        self.toggle.toggled.connect(self._show)
        self.answer = QWidget()
        box = QVBoxLayout(self.answer)
        box.setContentsMargins(24, 0, 0, 6)              # aligned with the question text, after the triangle
        box.setSpacing(6)
        box.addWidget(paragraph(entry.answer, muted=False))
        self.button = None
        if entry.command:
            code = QLabel(entry.command)
            mono = QFontDatabase.systemFont(QFontDatabase.FixedFont)
            mono.setPointSizeF(self.font().pointSizeF())                # body size, like the answer
            code.setFont(mono)
            code.setTextInteractionFlags(Qt.TextSelectableByMouse)
            box.addWidget(code)
        if entry.action:
            label, slot = {
                "requirements": (_("Requirements…"), lambda: page.win.show_requirements()),
                "folder": (_("Open data folder"), lambda: page.win.open_data_folder()),
                "home": (_("Go to Home"), lambda: page.win.go_to(0)),
                "copy": (_("Copy command"), lambda: page.copy(entry.command)),
            }[entry.action]
            self.button = QPushButton(label)
            self.button.clicked.connect(slot)
            row = QHBoxLayout()
            row.addWidget(self.button)
            row.addStretch(1)
            box.addLayout(row)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        lay.addWidget(self.toggle)
        lay.addWidget(self.answer)
        self._show(False)

    def _show(self, on: bool) -> None:
        self.toggle.setIcon(disclosure_icon(self.toggle, on))
        self.answer.setVisible(on)

    def changeEvent(self, event) -> None:                   # light/dark switch, language direction
        super().changeEvent(event)
        if event.type() in (QEvent.PaletteChange, QEvent.LayoutDirectionChange):
            self._show(self.toggle.isChecked())


class HelpPage(Page):
    def __init__(self, win):
        super().__init__(win, _("Help"), _("Answers to common problems. Choose a question to see its answer."))
        self.questions: list[Question] = []
        for title, entries in sections():
            card = Card(title)
            card.box.setSpacing(2)
            for entry in entries:
                q = Question(self, entry)
                self.questions.append(q)
                card.box.addWidget(q)
            self.body.addWidget(card)
        self.finish()

    def copy(self, text: str) -> None:
        QGuiApplication.clipboard().setText(text)

    def refresh(self, state) -> None:
        pass
