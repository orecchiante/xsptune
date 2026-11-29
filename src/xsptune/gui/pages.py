"""The four pages of the main window: Home, Tones, Equalizer and Name.

Pages never touch files themselves: they ask the window to run an edit (``win.edit``) and redraw
themselves in :meth:`refresh` when the window publishes a new state (see ``edits.state``).
"""
from __future__ import annotations

import copy
import html
import re
import time
from collections import Counter

from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QPoint, QPointF, QRectF, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import (QColor, QDesktopServices, QFont, QGuiApplication, QIcon, QPainter, QPalette, QPixmap,
                           QPolygonF)
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QComboBox, QFrame, QGridLayout, QHBoxLayout,
                               QFileDialog, QHeaderView, QLabel, QLineEdit, QMenu, QMessageBox, QPushButton,
                               QScrollArea, QSizePolicy,
                               QRadioButton, QTableWidget, QTableWidgetItem, QToolButton, QVBoxLayout, QWidget)

from .. import edits, effects, tones, tonesets
from ..i18n import _
from .colors import accent, status_for
from .eqwidget import BandSlider, CurveWidget, LegendWidget

TONE_STEPS = 20                       # 0 … -30 dB in 1.5 dB steps
EDITABLE_BANDS = ("peak", "lowshelf", "highshelf", "lowshelf_q", "highshelf_q")


# ----------------------------------------------------------------------------------- helpers
def heading(text: str, size: float = 1.6) -> QLabel:
    label = QLabel(text)
    font = QFont(label.font())
    font.setPointSizeF(font.pointSizeF() * size)
    font.setWeight(QFont.DemiBold)
    label.setFont(font)
    label.setWordWrap(True)
    return label


def paragraph(text: str = "", muted: bool = True) -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    label.setTextFormat(Qt.PlainText)
    if muted:
        label.setProperty("muted", True)
    return label


class Card(QFrame):
    def __init__(self, title: str = "", parent=None):
        super().__init__(parent)
        self.setProperty("card", True)
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(18, 16, 18, 16)
        self.box.setSpacing(8)
        if title:
            self.box.addWidget(heading(title, 1.15))


class Page(QScrollArea):
    """Scrollable page with a title and an intro line."""

    def __init__(self, win, title: str, intro: str):
        super().__init__()
        self.win = win
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)   # the window grows to fit instead
        self.setObjectName("page")
        inner = QWidget(objectName="pageBody")
        self.body = QVBoxLayout(inner)
        self.body.setContentsMargins(28, 24, 28, 24)
        self.body.setSpacing(14)
        self.body.addWidget(heading(title))
        if intro:
            self.body.addWidget(paragraph(intro))
        self.setWidget(inner)

    def finish(self) -> None:
        self.body.addStretch(1)

    def refresh(self, state: dict | None) -> None:  # pragma: no cover - overridden
        pass


def muted_color(widget) -> QColor:
    """Secondary text colour for item views (same mix as the style sheet's muted labels)."""
    pal = widget.palette()
    t, b = pal.color(QPalette.WindowText), pal.color(QPalette.Base)
    return QColor(*(round(0.62 * x + 0.38 * y) for x, y in ((t.red(), b.red()), (t.green(), b.green()), (t.blue(), b.blue()))))


def play_icon(widget, size: int = 26) -> QIcon:
    """A round play button drawn in the accent colour, crisp on Retina screens."""
    ratio = 3
    pix = QPixmap(size * ratio, size * ratio)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(ratio, ratio)
    p.setPen(Qt.NoPen)
    p.setBrush(accent(widget.palette()))
    p.drawEllipse(QRectF(1, 1, size - 2, size - 2))
    p.setBrush(QColor("#ffffff"))
    c = size / 2
    p.drawPolygon(QPolygonF([QPointF(c - 3.5, c - 6), QPointF(c - 3.5, c + 6), QPointF(c + 6.5, c)]))
    p.end()
    pix.setDevicePixelRatio(ratio)
    return QIcon(pix)


def set_flag(widget, name: str, on: bool) -> None:
    """Set a style-sheet property (``muted``, ``error``, ``warning``…) and re-polish the widget."""
    if bool(widget.property(name)) != on:
        widget.setProperty(name, on)
        widget.style().unpolish(widget)
        widget.style().polish(widget)


def db_text(db: float) -> str:
    return _("{db:+.1f} dB").format(db=db) if db else _("original level")


# ===================================================================================== Home
class HomePage(Page):
    def __init__(self, win):
        super().__init__(win, _("Home"), _("Customize the tones, name and equalizer of your Xiaomi Sound Pocket."))

        self.speaker = Card(_("Speaker"))
        self.speaker_state = QLabel()
        self.speaker_hint = paragraph()
        self.speaker.box.addWidget(self.speaker_state)
        self.speaker.box.addWidget(self.speaker_hint)
        self.body.addWidget(self.speaker)

        self.backup = Card(_("Backup"))
        self.backup_title = self.backup.box.itemAt(0).widget()
        self.backup_text = paragraph(muted=False)
        self.backup.box.addWidget(self.backup_text)
        self.steps = paragraph()                       # first run: how the app works, in three steps
        self.steps.setText("\n".join((
            _("1. Back up the speaker. XSPtune does nothing else until there is a backup."),
            _("2. Adjust tones, equalizer and name. Nothing reaches the speaker yet."),
            _("3. Review your changes and write them to the speaker."))))
        self.backup.box.addWidget(self.steps)
        row = QHBoxLayout()
        self.backup_btn = QPushButton()
        self.backup_btn.clicked.connect(lambda: win.run_device("backup"))
        self.folder_btn = QPushButton(_("Open data folder"))
        self.folder_btn.clicked.connect(win.open_data_folder)
        row.addWidget(self.backup_btn)
        row.addWidget(self.folder_btn)
        row.addStretch(1)
        self.backup.box.addLayout(row)
        self.first_note = paragraph(_("Connect the speaker to make the backup."))
        self.backup.box.addWidget(self.first_note)
        self.body.addWidget(self.backup)

        self.changes = Card(_("Pending changes"))
        self.changes_text = paragraph(muted=False)
        self.changes.box.addWidget(self.changes_text)
        self.change_rows = QVBoxLayout()               # one row per change, each with its own Discard
        self.change_rows.setSpacing(2)
        self.changes.box.addLayout(self.change_rows)
        self.body.addWidget(self.changes)

        self.factory = Card(_("Factory settings"))
        self.factory.box.addWidget(paragraph(_(
            "Puts tones, name and equalizer back as they came from the factory. Like any change, it reaches "
            "the speaker only when you write it.")))
        row = QHBoxLayout()
        self.factory_btn = QPushButton(_("Restore factory settings"))
        self.factory_btn.clicked.connect(lambda: win.edit(edits.reset, list(edits.PARTS)))
        row.addWidget(self.factory_btn)
        row.addStretch(1)
        self.factory.box.addLayout(row)
        self.body.addWidget(self.factory)
        self.finish()

    def set_speaker(self, mode: str) -> None:
        self.mode = mode
        dot = status_for(self, {"normal": "ok", "maintenance": "warning", "none": "neutral"}[mode]).name()
        text = {"normal": _("Connected"), "maintenance": _("Connected in maintenance mode"),
                "none": _("Not connected")}[mode]
        self.speaker_state.setText(f"<span style='color:{dot}; font-size:16pt'>●</span>&nbsp; <b>{text}</b>")
        self.backup_btn.setEnabled(mode != "none")
        self.first_note.setVisible(self.win.dev is None and mode == "none")
        self.backup_btn.setToolTip("" if mode != "none" else _("Connect the speaker first."))
        self.speaker_hint.setText({
            "normal": _("Ready to back up or write changes."),
            "maintenance": _("To use the speaker normally again: unplug the cable, wait about 10 seconds "
                             "and turn it on with its power button."),
            "none": _("Connect the speaker to this computer with a USB data cable and turn it on."),
        }[mode])

    def refresh(self, state):
        if hasattr(self, "mode"):
            self.set_speaker(self.mode)           # status colours follow a light/dark switch
        dev = self.win.dev
        first = dev is None
        self.body.removeWidget(self.backup)            # first run: the backup comes first, above everything
        self.body.insertWidget(2 if first else 3, self.backup)
        self.backup_title.setText(_("Start here: back up your speaker") if first else _("Backup"))
        self.steps.setVisible(first)
        if dev is None:
            self.backup_text.setText(_("Before changing anything, XSPtune saves a full copy of the speaker's "
                                       "memory. It is your way back to the factory state. It takes about a minute."))
            self.backup_btn.setText(_("Make the first backup"))
            self.backup_btn.setProperty("primary", True)
            self.backup_btn.style().polish(self.backup_btn)
            self.first_note.setVisible(self.mode == "none" if hasattr(self, "mode") else False)
            self.folder_btn.hide()
            self.changes.hide()
            self.factory.hide()
            return
        self.changes.show()
        self.factory.show()
        self.first_note.hide()
        self.backup_btn.setProperty("primary", False)
        self.backup_btn.style().polish(self.backup_btn)
        self.folder_btn.show()
        backups = dev.meta.get("backups", [])
        latest = backups[-1]["file"][:-4] if backups else ""
        try:
            latest = time.strftime("%Y-%m-%d %H:%M", time.strptime(latest, "%Y%m%d-%H%M%S"))
        except ValueError:
            pass
        self.backup_text.setText(_("{n} backup(s) saved · latest: {date}").format(n=len(backups), date=latest)
                                 + "\n" + _("The first one is kept as your factory reference."))
        self.backup_btn.setText(_("Make a new backup"))
        plan = self.win.plan
        while self.change_rows.count():
            w = self.change_rows.takeAt(0).widget()
            w.setParent(None)
            w.deleteLater()
        if plan and plan.changes:
            self.changes_text.setText(_("Not yet on the speaker. Discard any of them, or write them all with "
                                        "“Review and write…”."))
            self.changes_text.setProperty("muted", True)
            for text, items in change_groups(plan.changes):
                row = QWidget()
                line = QHBoxLayout(row)
                line.setContentsMargins(0, 0, 0, 0)
                label = QLabel("•  " + text)
                label.setWordWrap(True)
                undo = QPushButton(_("Discard"))
                undo.setAccessibleName(_("Discard: {change}").format(change=text))
                undo.clicked.connect(lambda _c=False, it=items: self.win.edit(edits.revert, it))
                line.addWidget(label, 1)
                line.addWidget(undo)
                self.change_rows.addWidget(row)
        else:
            self.changes_text.setText(_("Nothing pending. Changes you make in Tones, Equalizer or Name appear here."))
            self.changes_text.setProperty("muted", False)
        self.changes_text.style().polish(self.changes_text)


def change_groups(changes: list[dict]) -> list[tuple[str, list[dict]]]:
    """Human-readable lines for a plan, each with the changes it stands for (tones moved by the same
    amount are one line), so a line can be discarded on its own."""
    out, groups = [], {}
    for c in changes:
        if c["kind"] == "tone":
            groups.setdefault((c["from"], c["to"], c.get("sound_from"), c.get("sound_to")), []).append(c)
        else:
            out.append((change_text(c), [c]))
    for items in groups.values():
        out.append((change_text(items[0]) if len(items) == 1 else
                    _("{n} tones: {change}").format(n=len(items), change=tone_change(items[0])), items))
    order = {"name": 0, "tone": 1, "eq": 2}
    return sorted(out, key=lambda g: order.get(g[1][0]["kind"], 3))


def change_lines(changes: list[dict]) -> list[str]:
    return [text for text, _items in change_groups(changes)]


def change_text(c: dict) -> str:
    if c["kind"] == "name":
        return _("Bluetooth name: {old} → {new}").format(old=c["from"], new=c["to"])
    if c["kind"] == "tone":
        return _("Tone “{name}”: {change}").format(name=tone_label(c["name"]), change=tone_change(c))
    return _("Equalizer: {module}").format(module=module_label(c["module"]))


def tone_change(c: dict) -> str:
    """What changes in a tone: its sound, its level or both."""
    level = _("{old} → {new}").format(old=db_text(c["from"]), new=db_text(c["to"]))
    old, new = c.get("sound_from"), c.get("sound_to")
    if old == new:
        return level
    sound = _("sound {old} → {new}").format(old=sound_label(old), new=sound_label(new))
    return sound if c["from"] == c["to"] else _("{sound}, {level}").format(sound=sound, level=level)


def module_label(alias: str) -> str:
    return {"main": _("My EQ"), "eq2": _("Factory bass"), "post": _("Factory final stage")}.get(alias, alias)


def module_note(alias: str) -> str:
    """What each equalizer is for, stated from the speaker's data only (no listening judgements).

    See the eq_cfg_hw.bin table in docs/formats.md: main is flat, eq2 boosts the bass, post filters
    the lowest bass and part of the highest treble, and its global gain sets the output level (verified).
    """
    return {
        "main": _("Your equalizer. It comes flat from the factory, so it changes nothing until you adjust it: "
                  "this is the one meant for your own sound."),
        "eq2": _("Part of Xiaomi's tuning: it raises the bass. Lowering its bands reduces that boost."),
        "post": _("Part of Xiaomi's tuning: it filters out the lowest bass and part of the highest treble, and "
                  "its overall level sets the volume of the whole speaker. Small speakers usually filter "
                  "frequencies their driver cannot reproduce: raising them gives little audible bass and can "
                  "cause distortion and use more battery. What you change here affects everything the speaker plays."),
    }.get(alias, "")


def linkify(text: str) -> str:
    """Escape for a rich-text label and make http(s) links clickable."""
    return re.sub(r"(https?://[^\s<]+[^\s<.,;:)])", r'<a href="\1">\1</a>', html.escape(text))


def sound_label(key: str) -> str:
    """Name of a tone sound: the factory one or one of XSPtune's sets."""
    return {"original": _("Factory"), "soft": _("Soft"), "classic": _("Classic"), "crystal": _("Crystal"),
            "minimal": _("Minimal"), "custom": _("Other")}.get(key) or tonesets.title(key) or key


def tone_label(filename: str) -> str:
    """When the speaker plays each tone (names from JieLi's SDK, checked on the Sound Pocket)."""
    stem = filename.rsplit(".", 1)[0]
    return {
        "power_on": _("Turning on"),
        "power_off": _("Turning off"),
        "bt": _("Bluetooth mode"),
        "bt_conn": _("Bluetooth connected"),
        "bt_dconn": _("Bluetooth disconnected"),
        "paired": _("Paired"),
        "tws_conn": _("Stereo pair connected"),
        "tws_dconn": _("Stereo pair disconnected"),
        "tws_pair": _("Stereo pairing"),
        "low_power": _("Low battery"),
        "du": _("Short beep"),
        "vol_max": _("Maximum volume"),
        "ring": _("Incoming call"),
    }.get(stem, stem)


# ===================================================================================== Tones
def play_button(page, tip: str, name: str) -> QToolButton:
    play = QToolButton()
    play.setAutoRaise(True)
    play.setIcon(play_icon(page))
    play.setIconSize(QSize(26, 26))
    play.setObjectName("play")
    play.setToolTip(tip)
    play.setAccessibleName(name)
    return play


def sound_combo(keys: list[str], current: str, accessible: str) -> QComboBox:
    combo = QComboBox()
    combo.setAccessibleName(accessible)
    for key in keys:
        combo.addItem(sound_label(key), key)
    if current not in keys:                     # audio XSPtune does not know (changed by another tool)
        combo.addItem(sound_label(current), current)
    combo.setCurrentIndex(combo.findData(current))
    return combo


class TonesPage(Page):
    PREVIEW = "power_on.mp3"                  # the tone used to listen to a whole set

    def __init__(self, win):
        super().__init__(win, _("Prompt tones"), _(
            "The short sounds the speaker plays when it turns on, connects or runs low on battery. Choose "
            "the factory sounds or one of XSPtune's sets, and lower their level if you like."))
        # sets that appeared in the sets folder (made by an AI agent or by `xsptune sets design|convert`)
        self.inbox = Card(_("New sound sets"))
        self.inbox_rows = QVBoxLayout()
        self.inbox_rows.setSpacing(4)
        self.inbox.box.addLayout(self.inbox_rows)
        self.inbox.hide()
        self.body.addWidget(self.inbox)
        self.watcher = QFileSystemWatcher(self)
        self.watcher.directoryChanged.connect(lambda _p: self.rescan.start())
        self.rescan = QTimer(self, singleShot=True, interval=700)     # let the tool finish writing
        self.rescan.timeout.connect(self.scan_inbox)
        QGuiApplication.instance().applicationStateChanged.connect(
            lambda state: state == Qt.ApplicationActive and self.rescan.start())
        self.setAcceptDrops(True)

        card = Card(_("All tones"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.addWidget(QLabel(_("Sound")), 0, 0)
        self.all_sound = QComboBox()
        self.all_sound.setSizeAdjustPolicy(QComboBox.AdjustToContents)    # long names of imported sets
        self.all_sound.setAccessibleName(_("Sound preset for all tones"))
        self.all_sound.currentIndexChanged.connect(lambda _i: self._all_touched())
        self.all_play = play_button(self, _("Listen to this set"), _("Listen to this set"))
        self.all_play.clicked.connect(self._all_preview)
        # one secondary control for everything about sets (made with AI, imported, removed)
        self.sets_btn = QPushButton(_("Sets") + "  \u25be")
        self.sets_btn.setAccessibleName(_("Sound sets"))
        self.sets_menu = QMenu(self.sets_btn)
        self.sets_menu.addAction(_("Create with AI…")).triggered.connect(self._create_with_ai)
        self.sets_menu.addAction(_("Import from file…")).triggered.connect(self._import_set)
        self.sets_menu.addAction(_("Open sets folder")).triggered.connect(self._open_sets_folder)
        self.sets_menu.addSeparator()
        self.about_action = self.sets_menu.addAction(_("About this set…"))
        self.about_action.triggered.connect(self._about_set)
        self.remove_action = self.sets_menu.addAction(_("Remove set"))
        self.remove_action.triggered.connect(self._remove_set)
        self.sets_menu.aboutToShow.connect(self._menu_about_to_show)
        self.sets_btn.clicked.connect(lambda: self.sets_menu.popup(self.sets_btn.mapToGlobal(QPoint(
            self.sets_btn.width() - self.sets_menu.sizeHint().width(), self.sets_btn.height()))))
        sound_row = QHBoxLayout()
        sound_row.addWidget(self.all_sound)
        sound_row.addWidget(self.all_play)
        sound_row.addStretch(1)
        sound_row.addWidget(self.sets_btn)
        # who made the chosen set and what it uses (credits required by licences such as CC BY)
        self.set_info = QLabel()
        self.set_info.setWordWrap(True)
        self.set_info.setProperty("muted", True)
        self.set_info.setTextFormat(Qt.RichText)
        self.set_info.linkActivated.connect(lambda url: QDesktopServices.openUrl(QUrl(url)))
        self.set_info.hide()
        self.all_sound.currentIndexChanged.connect(lambda _i: self._show_set_info())
        grid.addLayout(sound_row, 0, 1, 1, 2)
        grid.addWidget(self.set_info, 1, 1, 1, 2)
        grid.addWidget(QLabel(_("Level")), 2, 0)
        self.all_slider = BandSlider(Qt.Horizontal)        # same look as the equalizer's sliders
        self.all_slider.setRange(-TONE_STEPS, 0)
        self.all_slider.setPageStep(2)
        self.all_slider.setAccessibleName(_("Level of all tones"))
        self.all_label = QLabel()
        self.all_label.setMinimumWidth(110)
        self.all_slider.valueChanged.connect(lambda _v: self._update_all())
        self.all_slider.sliderPressed.connect(self._all_touched)
        self.all_slider.actionTriggered.connect(self._all_touched)        # keyboard and clicks on the track
        grid.addWidget(self.all_slider, 2, 1)
        grid.addWidget(self.all_label, 2, 2)
        grid.setColumnStretch(1, 1)
        card.box.addLayout(grid)
        row = QHBoxLayout()
        self.notice = paragraph(muted=False)          # result of the last import
        self.notice.hide()
        card.box.addWidget(self.notice)
        self.mixed = paragraph(_("The tones currently have different sounds or levels; “Apply to all tones” "
                                 "gives all of them the sound and level chosen here."))
        row.addWidget(self.mixed, 1)
        self.all_apply = QPushButton(_("Apply to all tones"))
        self.all_apply.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)   # never stretched when alone
        self.all_apply.clicked.connect(self._all_apply)
        row.addStretch(0)
        row.addWidget(self.all_apply, 0, Qt.AlignBottom)
        card.box.addLayout(row)
        self.current: set[tuple[str, float]] = set()
        self.tone_state: list[dict] = []
        self.select_after: str | None = None          # set to show once an import has been published
        self.body.addWidget(card)

        card = Card(_("Each tone"))
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels([_("When it plays"), _("File"), _("Sound"), _("Level"), ""])
        self.table.verticalHeader().hide()
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.table.setShowGrid(False)
        self.table.setFrameShape(QFrame.NoFrame)
        self.table.setObjectName("tones")
        self.table.verticalHeader().setDefaultSectionSize(36)
        hh = self.table.horizontalHeader()
        hh.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        hh.setSectionResizeMode(1, QHeaderView.Interactive)
        for col in (2, 3, 4):
            hh.setSectionResizeMode(col, QHeaderView.ResizeToContents)
        card.box.addWidget(self.table)
        self.fixed = paragraph(_("Not sure which one it is? Press ▶ to hear it with the chosen sound and level."))
        card.box.addWidget(self.fixed)
        self.body.addWidget(card)
        self.finish()
        self.rows: list[str] = []
        self.touched = False

    # ------------------------------------------------------------------ all tones
    def _chosen(self) -> tuple[str, float]:
        return self.all_sound.currentData(), self.all_slider.value() * tones.STEP_DB

    def _update_all(self) -> None:
        """Choosing a sound or a level changes nothing until “Apply to all tones”. A partial set changes the
        sound of the tones it has; the level applies to every tone."""
        sound, db = self._chosen()
        self.all_label.setText(db_text(db))
        would_change = any((sound if sound in t["sounds"] else t["sound"], db) != (t["sound"], t["db_vs_original"])
                           for t in self.tone_state)
        self.all_apply.setEnabled(sound is not None and would_change)
        # the main action of the page only once the user has chosen something here
        set_flag(self.all_apply, "primary", self.touched and self.all_apply.isEnabled())

    def _all_touched(self, *_args) -> None:
        self.touched = True
        QTimer.singleShot(0, self._update_all)

    def _all_apply(self) -> None:
        sound, db = self._chosen()
        self.all_apply.setEnabled(False)
        self.notice.hide()
        self.win.edit(edits.set_tones, db)                    # level for every tone, keeping its sound
        self.win.edit(edits.set_sound, sound, None, db)       # then the sound, where the set has it

    def _all_preview(self) -> None:
        sound, db = self._chosen()
        have = [t["name"] for t in self.tone_state if sound in t["sounds"]]
        if have:
            self.win.preview_tone(self.PREVIEW if self.PREVIEW in have else have[0], db, sound)

    # ------------------------------------------------------------------ sets
    def _show_set_info(self) -> None:
        key = self.all_sound.currentData() or ""
        about = tonesets.info(key)
        parts = []
        if about.get("author"):
            parts.append(html.escape(_("by {author}").format(author=about["author"])))
        if about.get("credits"):
            parts.append(linkify(_("Credits: {credits}").format(credits=about["credits"])))
        if about.get("readme"):
            parts.append(f'<a href="{QUrl.fromLocalFile(str(about["readme"])).toString()}">{html.escape(_("README"))}</a>')
        self.set_info.setText(" · ".join(parts))
        self.set_info.setVisible(bool(parts))

    def _about_set(self) -> None:
        key = self.all_sound.currentData() or ""
        about = tonesets.info(key)
        if not about:
            return
        box = QMessageBox(QMessageBox.NoIcon, "XSPtune", sound_label(key), parent=self)
        icon = QGuiApplication.instance().windowIcon()
        if not icon.isNull():
            box.setIconPixmap(icon.pixmap(64, 64))           # an information box, not a warning
        lines = [_("By {author}").format(author=about["author"])] if about["author"] else []
        if about["credits"]:
            lines.append(_("Credits: {credits}").format(credits=about["credits"]))
        n = sum(tonesets.sound(key, f"{t}.mp3") is not None for t in tonesets.FRAMES)
        lines.append(_("{n} of {total} tones · imported set").format(n=n, total=len(tonesets.FRAMES)))
        box.setInformativeText("\n\n".join(lines))
        readme = box.addButton(_("Open README"), QMessageBox.ActionRole) if about["readme"] else None
        box.addButton(QMessageBox.Close)
        box.exec()
        if readme is not None and box.clickedButton() is readme:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(about["readme"])))

    def _menu_about_to_show(self) -> None:
        key = self.all_sound.currentData() or ""
        self.about_action.setVisible(tonesets.is_user(key))
        self.about_action.setText(_("About “{name}”…").format(name=sound_label(key)))
        self.remove_action.setEnabled(tonesets.is_user(key))
        self.remove_action.setText(_("Remove “{name}”…").format(name=sound_label(key)) if tonesets.is_user(key)
                                   else _("Remove set"))

    def _create_with_ai(self) -> None:
        from .aiset import AiSetDialog
        AiSetDialog(self).exec()
        self.scan_inbox()

    def _open_sets_folder(self) -> None:
        from .aiset import AiSetDialog
        AiSetDialog.open_folder()

    def _import_set(self) -> None:
        path, _f = QFileDialog.getOpenFileName(self, _("Import a sound set"), str(tonesets.inbox_dir()),
                                               _("Sound sets (set.json *.zip)"))
        if path:
            self.import_path(path)

    def import_path(self, path, replace: bool = False) -> None:
        """Validate and import a set folder, its set.json or a .zip, then show it selected."""
        try:
            key = tonesets.install(path, replace=replace)
        except FileExistsError:
            if QMessageBox.question(self, "XSPtune", _("A set with this name is already imported. Replace it?")) \
                    != QMessageBox.Yes:
                return
            key = tonesets.install(path, replace=True)
        except tonesets.SetError as exc:
            self._show_problems(str(path), exc.problems)
            return
        except OSError as exc:
            QMessageBox.warning(self, "XSPtune", str(exc))
            return
        n = sum(tonesets.sound(key, f"{t}.mp3") is not None for t in tonesets.FRAMES)
        self.notice.setText(_("✓ “{name}” imported ({n} of {total} tones): it is selected above. Listen with ▶, "
                              "then apply it.").format(name=sound_label(key), n=n, total=len(tonesets.FRAMES)))
        self.notice.setStyleSheet(f"color: {status_for(self, 'ok').name()}")
        self.notice.show()
        self.select_after = key
        self.win.refresh()
        self.scan_inbox()

    def _show_problems(self, where: str, problems: list[str]) -> None:
        box = QMessageBox(QMessageBox.Warning, "XSPtune", _("This set cannot be imported."), parent=self)
        text = _("XSPtune rejected the set in {where}:").format(where=where) + "\n" + \
            "\n".join("• " + p for p in problems)
        box.setInformativeText(text + "\n\n" + _("If an AI agent made it, use “Copy” and paste this to the "
                                                 "agent so it can fix it."))
        copy = box.addButton(_("Copy"), QMessageBox.ActionRole)
        box.addButton(QMessageBox.Close)
        box.exec()
        if box.clickedButton() is copy:
            QGuiApplication.clipboard().setText(text)

    def _remove_set(self) -> None:
        key = self.all_sound.currentData()
        if not key or not tonesets.is_user(key):
            return
        if QMessageBox.question(self, "XSPtune", _(
                "Remove the set “{name}” from XSPtune? Tones already written to the speaker keep their sound; "
                "they show as “Other” from now on.").format(name=sound_label(key))) != QMessageBox.Yes:
            return
        tonesets.remove(key)
        self.notice.hide()
        self.win.refresh()
        self.scan_inbox()

    def scan_inbox(self) -> None:
        """Show sets in the sets folder that are new, changed or not valid, and watch the folder."""
        folder = tonesets.inbox_dir()
        watch = [str(folder)] if folder.is_dir() else []
        if folder.is_dir():
            watch += [str(p) for p in folder.iterdir() if p.is_dir()]
        old = set(self.watcher.directories())
        if old - set(watch):
            self.watcher.removePaths(list(old - set(watch)))
        if set(watch) - old:
            self.watcher.addPaths(list(set(watch) - old))
        try:
            found = tonesets.pending_imports()
        except OSError:
            found = []
        while self.inbox_rows.count():
            w = self.inbox_rows.takeAt(0).widget()
            w.setParent(None)
            w.deleteLater()
        for p in found:
            row = QWidget()
            line = QHBoxLayout(row)
            line.setContentsMargins(0, 0, 0, 0)
            what = {"new": _("{name} · new · {n} tones"), "updated": _("{name} · changed since you imported it"),
                    "invalid": _("{name} · cannot be imported")}[p["status"]]
            label = QLabel(what.format(name=p["name"], n=p["tones"]))
            if p.get("credits"):
                label.setToolTip(_("Credits: {credits}").format(credits=p["credits"]))
            line.addWidget(label, 1)
            if p["status"] == "invalid":
                fix = QPushButton(_("See why"))
                fix.clicked.connect(lambda _c=False, e=p: self._show_problems(str(e["path"]), e["problems"]))
                line.addWidget(fix)
            else:
                if self.win.player.available():
                    play = play_button(self, _("Listen to this set"), _("Listen to {name}").format(name=p["name"]))
                    play.clicked.connect(lambda _c=False, e=p: self._preview_inbox(e["path"]))
                    line.addWidget(play)
                go = QPushButton(_("Import") if p["status"] == "new" else _("Update"))
                set_flag(go, "primary", True)
                go.clicked.connect(lambda _c=False, e=p: self.import_path(e["path"], replace=e["status"] == "updated"))
                line.addWidget(go)
            self.inbox_rows.addWidget(row)
        self.inbox.setVisible(bool(found))

    def _preview_inbox(self, folder) -> None:
        """Play one tone of a set that is not imported yet, at the level chosen above."""
        steps = round(self.all_slider.value())                 # slider units are 1.5 dB steps
        for tone in ("power_on", *tonesets.FRAMES):
            path = folder / f"{tone}.mp3"
            if path.is_file():
                try:
                    self.win.player.play(tones.shift_gain(path.read_bytes(), steps))
                except (ValueError, OSError) as exc:
                    QMessageBox.warning(self, "XSPtune", str(exc))
                return

    # drag a set folder, its set.json or a .zip onto the page
    def _dropped(self, event):
        urls = event.mimeData().urls() if event.mimeData().hasUrls() else []
        paths = [u.toLocalFile() for u in urls if u.isLocalFile()]
        ok = [p for p in paths if p.lower().endswith((".zip", "set.json")) or (Path(p) / "set.json").is_file()]
        return ok[0] if len(ok) == 1 else None

    def dragEnterEvent(self, event) -> None:
        if self.win.dev is not None and self._dropped(event):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:
        self.dragEnterEvent(event)

    def dropEvent(self, event) -> None:
        path = self._dropped(event)
        if path:
            event.acceptProposedAction()
            QTimer.singleShot(0, lambda: self.import_path(path))

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.scan_inbox()

    # ------------------------------------------------------------------ state
    def refresh(self, state):
        if not state:
            return
        editable = [t for t in state["tones"] if t["editable"] and t.get("db_vs_original") is not None]
        self.current = {(t["sound"], t["db_vs_original"]) for t in editable}
        # with mixed tones the controls start at what most tones have (ties: the louder level)
        sounds = Counter(t["sound"] for t in editable)
        levels = Counter(t["db_vs_original"] for t in editable)
        common_sound = max(sounds, key=lambda k: (sounds[k], k == "original")) if sounds else "original"
        common = max(levels, key=lambda db: (levels[db], db)) if levels else 0
        self.tone_state = editable
        keys = []                                                    # every sound some tone can use
        for t in editable:
            keys += [k for k in t["sounds"] if k not in keys]
        keys = keys or ["original"]
        self.touched = False
        for w in (self.all_sound, self.all_slider):
            w.blockSignals(True)
        self.all_sound.clear()
        for key in keys:
            n = sum(key in t["sounds"] for t in editable)
            label = sound_label(key) if n == len(editable) else \
                _("{name} ({n} of {total} tones)").format(name=sound_label(key), n=n, total=len(editable))
            self.all_sound.addItem(label, key)
        chosen = self.select_after if self.select_after in keys else common_sound
        self.all_sound.setCurrentIndex(max(0, self.all_sound.findData(chosen)))
        if self.select_after in keys:
            self.touched = True                    # just imported: offer to apply it
        self.select_after = None
        self.all_slider.setValue(round(common / tones.STEP_DB))
        for w in (self.all_sound, self.all_slider):
            w.blockSignals(False)
        self._update_all()
        self._show_set_info()
        self.mixed.setVisible(len(self.current) > 1)
        can_play = self.win.player.available()
        self.all_play.setVisible(can_play)

        self.table.setRowCount(len(editable))
        self.rows = [t["name"] for t in editable]
        for r, t in enumerate(editable):
            label = tone_label(t["name"])
            self.table.setItem(r, 0, QTableWidgetItem(label))
            code = QTableWidgetItem(t["name"].rsplit(".", 1)[0])
            code.setForeground(muted_color(self.table))
            code.setToolTip(t["name"])
            self.table.setItem(r, 1, code)
            sound = sound_combo(t["sounds"], t["sound"], _("Sound preset for {name}").format(name=label))
            sound.setSizeAdjustPolicy(QComboBox.AdjustToContents)
            sound.currentIndexChanged.connect(
                lambda _i, n=t["name"], c=sound: self.win.edit(edits.set_sound, c.currentData(), [n]))
            self.table.setCellWidget(r, 2, sound)
            level = QComboBox()
            level.setAccessibleName(_("Level of {name}").format(name=label))
            for k in range(0, TONE_STEPS + 1):
                level.addItem(db_text(-k * tones.STEP_DB), -k * tones.STEP_DB)
            # above the sound's full level only if written by an older build of a set: show it at 0 dB
            level.setCurrentIndex(max(0, round(-t["db_vs_original"] / tones.STEP_DB)))
            level.currentIndexChanged.connect(
                lambda _i, n=t["name"], c=level: self.win.edit(edits.set_tones, c.currentData(), [n]))
            self.table.setCellWidget(r, 3, level)
            play = play_button(self, _("Listen with this sound and level"), _("Listen to {name}").format(name=label))
            play.setVisible(can_play)
            play.clicked.connect(lambda _c=False, n=t["name"], lv=level, sd=sound:
                                 self.win.preview_tone(n, lv.currentData(), sd.currentData()))
            self.table.setCellWidget(r, 4, play)
        self.table.resizeColumnToContents(1)
        self.table.setColumnWidth(1, self.table.columnWidth(1) + 20)     # breathing room before the sound
        self.table.resizeRowsToContents()
        rows = sum(self.table.rowHeight(r) for r in range(self.table.rowCount()))
        self.table.setFixedHeight(rows + self.table.horizontalHeader().height() + 4)
        self.fixed.setVisible(can_play)


# ===================================================================================== Equalizer
class EqPage(Page):
    def __init__(self, win):
        super().__init__(win, _("Equalizer"), _(
            "Shape the speaker's sound with your own equalizer. Xiaomi's factory tuning is under Advanced."))
        self.alias: str | None = None
        self.work: dict = {}                         # alias -> editable copy of effects.read_eq()
        self.timer = QTimer(self, singleShot=True, interval=350)
        self.timer.timeout.connect(self._stage)

        top = QHBoxLayout()
        top.setSpacing(0)                            # a segmented control: the two halves touch
        self.tabs = QButtonGroup(self)
        self.tab_main = QPushButton(module_label("main"))
        self.tab_adv = QPushButton(_("Advanced"))
        for b, part in ((self.tab_main, "first"), (self.tab_adv, "last")):
            b.setCheckable(True)
            b.setProperty("segment", part)
            b.setMinimumWidth(130)
            self.tabs.addButton(b)
            top.addWidget(b)
        self.tab_main.clicked.connect(lambda: self.select("main"))
        self.tab_adv.clicked.connect(lambda: self.select(self.last_advanced))
        top.addStretch(1)
        # a plain native button that opens its menu right-aligned under it (inside the window); a
        # QPushButton with setMenu() is drawn square on recent macOS and its menu can leave the window
        self.restore = QPushButton(_("Restore") + "  \u25be")
        self.restore.setAccessibleName(_("Restore"))
        menu = QMenu(self.restore)
        self.restore_menu = menu
        self.restore.clicked.connect(self._show_restore_menu)
        self.restore_this = menu.addAction(_("This equalizer"))
        self.restore_this.triggered.connect(self._reset_module)
        menu.addAction(_("All three equalizers")).triggered.connect(lambda: win.edit(edits.reset, ["eq"]))
        top.addWidget(self.restore)
        self.body.addLayout(top)

        # advanced: Xiaomi's two factory equalizers, behind a warning
        self.advanced = QWidget()
        adv = QVBoxLayout(self.advanced)
        adv.setContentsMargins(0, 0, 0, 0)
        adv.addWidget(paragraph(_("These two equalizers hold Xiaomi's tuning for this speaker. Change them only if "
                                  "you know what you want; “Restore” brings them back.")))
        self.module_row = QHBoxLayout()               # which factory equalizer: radio buttons, not tabs
        self.module_row.setSpacing(18)
        self.modules = QButtonGroup(self)
        self.modules.setExclusive(True)
        self.module_row.addStretch(1)
        adv.addLayout(self.module_row)
        self.body.addWidget(self.advanced)
        self.last_advanced: str | None = None

        self.description = paragraph()
        self.body.addWidget(self.description)
        chart = Card()
        chart.box.setSpacing(4)
        self.curve = CurveWidget()
        chart.box.addWidget(self.curve)
        self.legend = LegendWidget([("solid", _("Selected equalizer")), ("dashed", _("Factory curve for the selected equalizer")),
                                    ("thin", _("All three combined"))])
        chart.box.addWidget(self.legend)
        self.body.addWidget(chart)

        card = Card()
        grid = QGridLayout()
        grid.addWidget(QLabel(_("Overall level")), 0, 0)
        self.global_slider = BandSlider(Qt.Horizontal)     # filled from 0 dB, like the bands
        self.global_slider.setRange(int(effects.GLOBAL_RANGE[0] * 2), int(effects.GLOBAL_RANGE[1] * 2))
        self.global_slider.setAccessibleName(_("Overall level"))
        self.global_slider.valueChanged.connect(self._global_changed)
        self.global_label = QLabel()
        self.global_label.setMinimumWidth(80)
        grid.addWidget(self.global_slider, 0, 1)
        grid.addWidget(self.global_label, 0, 2)
        grid.setColumnStretch(1, 1)
        card.box.addLayout(grid)
        bands = QWidget()
        bands.setLayoutDirection(Qt.LeftToRight)      # same order as the curve above
        self.bands_row = QHBoxLayout(bands)
        self.bands_row.setContentsMargins(0, 0, 0, 0)
        self.bands_row.setSpacing(4)
        card.box.addWidget(bands)
        self.note = paragraph()
        card.box.addWidget(self.note)
        self.boost_hint = paragraph("⚠\u2002" + _("Strong boosts can distort at high volume."), muted=False)
        self.boost_hint.setProperty("warning", True)
        self.boost_hint.hide()
        card.box.addWidget(self.boost_hint)
        self.body.addWidget(card)
        self.finish()
        self.band_widgets: list[tuple[int, BandSlider, QLabel]] = []

    # ----------------------------------------------------------------------- state
    def refresh(self, state):
        if not state:
            return
        if self.timer.isActive() or any(s.isSliderDown() for _b, s, _l in self.band_widgets) \
                or self.global_slider.isSliderDown():
            return                                   # the user is still editing; keep their values
        self.state = state
        self.work = copy.deepcopy(state["eq"])
        aliases = list(self.work)
        factory = [a for a in aliases if a != "main"]
        if [b.property("alias") for b in self.modules.buttons()] != factory:
            for b in self.modules.buttons():
                self.modules.removeButton(b)
                b.setParent(None)
                b.deleteLater()
            for alias in factory:
                b = QRadioButton(module_label(alias))
                b.setProperty("alias", alias)
                b.clicked.connect(lambda _c=False, a=alias: self.select(a))
                self.modules.addButton(b)
                self.module_row.insertWidget(self.module_row.count() - 1, b)
        if self.last_advanced not in factory:
            self.last_advanced = factory[0] if factory else None
        self.tab_main.setVisible("main" in self.work)
        self.tab_adv.setVisible(bool(factory))
        if self.alias not in self.work:
            self.alias = "main" if "main" in self.work else (aliases[0] if aliases else None)
        self.select(self.alias)

    def select(self, alias: str | None) -> None:
        self.alias = alias
        advanced = alias is not None and alias != "main"
        if advanced:
            self.last_advanced = alias
        self.tab_main.setChecked(not advanced)
        self.tab_adv.setChecked(advanced)
        self.advanced.setVisible(advanced)
        for b in self.modules.buttons():
            b.setChecked(b.property("alias") == alias)
        while self.bands_row.count():
            item = self.bands_row.takeAt(0)
            widget = item.widget()
            if widget:
                widget.hide()
                widget.setParent(None)              # remove now, not at the next event-loop pass
                widget.deleteLater()
        self.band_widgets = []
        if alias is None:
            return
        text = module_note(alias)
        self.description.setText(text)
        self.description.setVisible(bool(text))
        eq = self.work[alias]
        self.global_slider.blockSignals(True)
        self.global_slider.setValue(round(eq["global_gain_db"] * 2))
        self.global_slider.blockSignals(False)
        self.global_label.setText(_("{db:+.1f} dB").format(db=eq["global_gain_db"]))
        hidden = 0
        for b in eq["bands"]:
            if not b["enabled"] or b["type"] not in EDITABLE_BANDS:
                hidden += b["enabled"]
                continue
            col = QVBoxLayout()
            col.setContentsMargins(0, 0, 0, 0)
            value = QLabel(_("{db:+.1f} dB").format(db=b["gain_db"]))
            value.setAlignment(Qt.AlignCenter)
            slider = BandSlider()
            slider.setRange(int(effects.BAND_RANGE[0] * 2), int(effects.BAND_RANGE[1] * 2))
            slider.setValue(round(b["gain_db"] * 2))
            slider.setMinimumHeight(120)
            slider.setAccessibleName(_("Band {freq} Hz").format(freq=b["freq_hz"]))
            slider.setToolTip(_("{freq} Hz · {kind}").format(freq=b["freq_hz"], kind=band_kind(b["type"])))
            slider.valueChanged.connect(lambda v, i=b["band"], lab=value: self._band_changed(i, v, lab))
            freq = QLabel(band_hz_unit(b["freq_hz"]))
            freq.setAlignment(Qt.AlignCenter)
            freq.setProperty("muted", True)
            wrapper = QWidget()
            wrapper.setLayout(col)
            col.addWidget(value)
            col.addWidget(slider, 1, Qt.AlignHCenter)
            col.addWidget(freq)
            wrapper.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
            self.bands_row.addWidget(wrapper, 1)
            self.band_widgets.append((b["band"], slider, value))
        self.note.setText(_("{n} more filter(s) in this equalizer are shown in the curve but cannot be edited here.")
                          .format(n=hidden) if hidden else "")
        self.note.setVisible(bool(hidden))
        self._redraw()

    def _redraw(self) -> None:
        if self.alias is None:
            return
        self.curve.set_curves(self.work[self.alias], self.state["eq_original"].get(self.alias), list(self.work.values()))
        boost = max([b["gain_db"] for b in self.work[self.alias]["bands"] if b["enabled"]] + [0]) \
            + self.work[self.alias]["global_gain_db"]
        self.boost_hint.setVisible(boost > 6)

    # ----------------------------------------------------------------------- edits
    def _global_changed(self, v: int) -> None:
        self.work[self.alias]["global_gain_db"] = v / 2
        self.global_label.setText(_("{db:+.1f} dB").format(db=v / 2))
        self._redraw()
        self.timer.start()

    def _band_changed(self, index: int, v: int, label: QLabel) -> None:
        for b in self.work[self.alias]["bands"]:
            if b["band"] == index:
                b["gain_db"] = v / 2
        label.setText(_("{db:+.1f} dB").format(db=v / 2))
        self.curve.highlight = [i for i, _s, _l in self.band_widgets].index(index)
        self._redraw()
        self.timer.start()

    def _stage(self) -> None:
        eq = self.work[self.alias]
        bands = {b["band"]: b["gain_db"] for b in eq["bands"] if b["enabled"] and b["type"] in EDITABLE_BANDS}
        self.win.edit(edits.set_eq, self.alias, eq["global_gain_db"], bands)

    def _show_restore_menu(self) -> None:
        menu, b = self.restore_menu, self.restore
        x = 0 if b.layoutDirection() == Qt.RightToLeft else b.width() - menu.sizeHint().width()
        menu.popup(b.mapToGlobal(QPoint(x, b.height())))

    def _reset_module(self) -> None:
        orig = self.state["eq_original"].get(self.alias)
        if orig:
            bands = {b["band"]: b["gain_db"] for b in orig["bands"]}
            self.win.edit(edits.set_eq, self.alias, orig["global_gain_db"], bands)


def band_hz(f: float) -> str:
    """Short, readable band frequency: 25, 113, 1.1k, 2.3k, 10k, 22k."""
    if f < 1000:
        return f"{f:.0f}"
    return f"{f / 1000:.1f}k".replace(".0k", "k") if f < 10000 else f"{f / 1000:.0f}k"


def band_hz_unit(f: float) -> str:
    """Band frequency with its unit, for the label under each slider: 25 Hz, 1.1 kHz, 22 kHz."""
    short = band_hz(f)
    return _("{n} kHz").format(n=short[:-1]) if short.endswith("k") else _("{n} Hz").format(n=short)


def band_kind(kind: str) -> str:
    return {"peak": _("peak"), "lowshelf": _("low shelf"), "highshelf": _("high shelf"),
            "lowshelf_q": _("low shelf"), "highshelf_q": _("high shelf")}.get(kind, kind)


# ===================================================================================== Name
class NamePage(Page):
    def __init__(self, win):
        super().__init__(win, _("Bluetooth name"), _("The name your phone and computer show when they look for the speaker."))
        card = Card()
        self.edit = QLineEdit()
        self.edit.setAccessibleName(_("Bluetooth name"))
        self.edit.textChanged.connect(self._check)
        self.edit.returnPressed.connect(self._save)
        self.counter = paragraph()
        row = QHBoxLayout()
        self.save = QPushButton(_("Change name"))
        self.save.setProperty("primary", True)
        self.save.clicked.connect(self._save)
        self.restore = QPushButton()
        self.restore.clicked.connect(lambda: win.edit(edits.reset, ["name"]))
        row.addWidget(self.save)
        row.addWidget(self.restore)
        row.addStretch(1)
        card.box.addWidget(self.edit)
        card.box.addWidget(self.counter)
        card.box.addLayout(row)
        card.box.addWidget(paragraph(_("Devices that were already paired may keep showing the old name until "
                                       "you remove the speaker from their Bluetooth list and pair it again.")))
        self.body.addWidget(card)
        self.finish()
        self.current = ""

    def refresh(self, state):
        if not state:
            return
        self.current = state["name"]
        if not self.edit.hasFocus() or not self.edit.isModified():
            self.edit.setText(state["name"])
            self.edit.setModified(False)
        self.restore.setText(_("Restore original name ({name})").format(name=state["original_name"]))
        self.restore.setEnabled(state["name"] != state["original_name"])
        self._check()

    def _check(self) -> None:
        raw = self.edit.text().encode("utf-8")
        ok = 1 <= len(raw) <= 31 and all(c >= 0x20 for c in raw)
        invalid = bool(raw) and not ok
        self.counter.setText(_("{n} of 31 bytes").format(n=len(raw)) if not invalid else
                             _("Too long: {n} of 31 bytes (accents and emoji use more than one byte).").format(n=len(raw)))
        set_flag(self.edit, "error", invalid)          # red border and message, not only grey text
        set_flag(self.counter, "error", invalid)
        set_flag(self.counter, "muted", not invalid)
        self.save.setEnabled(ok and self.edit.text() != self.current)

    def _save(self) -> None:
        if self.save.isEnabled():
            self.edit.setModified(False)
            self.win.edit(edits.set_name, self.edit.text())
