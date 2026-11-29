"""Help page: answers to common problems, grouped by topic, with shortcuts to Requirements and the data folder.

The answers follow docs/safety.md and docs/platforms.md: they never promise more than XSPtune does (it does
not write program code, so it cannot repair a speaker whose firmware no longer starts).
"""
from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QPushButton

from ..i18n import _
from .pages import Card, Page, heading, paragraph


def sections() -> list[tuple[str, list[tuple[str, str]]]]:
    return [
        (_("Connecting the speaker"), [
            (_("XSPtune says the speaker is not connected"),
             _("Use a USB data cable: many cables only charge. Connect it directly to the computer, not through a "
               "hub, and turn the speaker on (hold the power button until it lights up). If a backup or write "
               "ended a moment ago, the speaker may still be in maintenance mode: unplug the cable, wait about "
               "10 seconds and turn it on again.")),
            (_("Backup or write says libusb, a driver or a permission is missing"),
             _("Something XSPtune needs from your system is not installed. Open Requirements: it shows what is "
               "missing and installs it from the official source, in a window where you can follow every step.")),
        ]),
        (_("Backup and write"), [
            (_("The speaker does not turn on after a backup or write"),
             _("While the cable is connected after a backup or write, the speaker stays in maintenance mode and "
               "plays nothing. Unplug the cable, wait about 10 seconds and hold the power button until it lights "
               "up; if the battery is low, charge it first. XSPtune never changes the speaker's program code. If "
               "it still does not start but XSPtune detects it, write again, or restore factory settings and "
               "write.")),
            (_("A write stopped halfway"),
             _("Keep the cable connected and write again: XSPtune checks every sector and resumes where it "
               "stopped. Then make a new backup.")),
            (_("The backup was not accepted"),
             _("XSPtune keeps a backup only when two full reads match and every check passes. Otherwise it saves "
               "it apart, marked as rejected, and changes nothing. Keep the cable still, connect the speaker "
               "directly to the computer and make a new backup.")),
            (_("Where do I type my password?"),
             _("On a Mac, a Terminal window asks for the password you use to log in. Nothing appears while you "
               "type; that is normal. XSPtune never sees it: only its small USB helper gets administrator "
               "rights. You can cancel in XSPtune until the password is accepted; a wrong or cancelled password "
               "does nothing. On Linux the system asks for it in its own window.")),
        ]),
        (_("Sounds, name and equalizer"), [
            (_("My phone still shows the old name"),
             _("Phones and computers remember the name from the first pairing. Remove the speaker from their "
               "Bluetooth list and pair it again.")),
            (_("I want the original sounds, name or equalizer back"),
             _("On Home, choose Restore factory settings and then write. They return to their values in your "
               "first backup, which XSPtune keeps as your factory reference.")),
            (_("Why can't I change the tone volume or the auto-off time?"),
             _("This speaker's firmware ignores those settings, so XSPtune does not offer them.")),
        ]),
        (_("Installation"), [
            (_("The system says XSPtune cannot be opened"),
             _("XSPtune's launcher is not signed (that needs a paid Apple or Microsoft account). On a Mac, open "
               "it once, then go to System Settings → Privacy & Security and choose Open Anyway. On Windows, "
               "choose More info → Run anyway.")),
            (_("How do I uninstall XSPtune?"),
             _("Run `uv tool uninstall xsptune` in a terminal and delete the XSPtune launcher. Your backups stay "
               "in the data folder; delete it too if you no longer need them.")),
        ]),
        (_("Your data"), [
            (_("Where are my backups?"),
             _("In the data folder (button above). They contain your Bluetooth pairings: keep them private and "
               "never share them, not even when reporting a problem.")),
            (_("How do I report a problem?"),
             _("Open an issue on XSPtune's GitHub page. Say what you did, your system and XSPtune's version "
               "(Help → About XSPtune). Do not attach backups.")),
        ]),
    ]


class HelpPage(Page):
    def __init__(self, win):
        super().__init__(win, _("Help"), _("Answers to common problems. Something missing? Check the requirements "
                                           "first; they cause most problems."))
        row = QHBoxLayout()
        self.requirements_btn = QPushButton(_("Requirements…"))
        self.requirements_btn.clicked.connect(lambda: win.show_requirements())
        self.folder_btn = QPushButton(_("Open data folder"))
        self.folder_btn.clicked.connect(win.open_data_folder)
        row.addWidget(self.requirements_btn)
        row.addWidget(self.folder_btn)
        row.addStretch(1)
        self.body.addLayout(row)
        for title, items in sections():
            card = Card(title)
            for question, answer in items:
                card.box.addSpacing(4)
                card.box.addWidget(heading(question, 1.0))
                card.box.addWidget(paragraph(answer))
            self.body.addWidget(card)
        self.finish()

    def refresh(self, state) -> None:
        pass
