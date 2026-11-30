"""Main window and entry point of the graphical interface."""
from __future__ import annotations

import os
import sys

from PySide6.QtCore import QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QActionGroup, QDesktopServices, QIcon, QKeySequence
from PySide6.QtWidgets import (QApplication, QFileDialog, QFrame, QHBoxLayout, QLabel, QListWidget, QMainWindow,
                               QMessageBox, QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from .. import __version__, edits, i18n, operations
from ..i18n import _
from ..workspace import Device, home
from . import tasks
from .colors import accent, status_color
from .pages import EqPage, HomePage, NamePage, TonesPage, change_lines
from .player import TonePlayer
from .operation import OperationPage
from .runner import DeviceRun, needs_elevation

STYLE = """
QScrollArea#page, QWidget#pageBody { background: %(page)s; }
QFrame[card="true"] { background: %(card)s; border: 1px solid %(border)s; border-radius: 10px; }
QLabel[muted="true"] { color: %(muted)s; }
QLabel[warning="true"] { color: %(warning)s; }
QLabel[error="true"] { color: %(danger)s; }
QPushButton[primary="true"] { background: %(accent)s; color: #ffffff; border: none; border-radius: 6px;
                              margin: 5px 6px; padding: 3px 14px; min-height: 16px; font-weight: 600; }
QPushButton[primary="true"]:pressed { background: %(accent_pressed)s; }
QPushButton[primary="true"]:disabled { background: %(disabled)s; color: %(muted)s; }
QPushButton[segment] { background: %(input)s; border: 1px solid %(border)s; border-radius: 0; margin: 0; padding: 3px 14px;
                       min-height: 16px; }
QPushButton[segment="first"] { border-top-left-radius: 6px; border-bottom-left-radius: 6px; }
QPushButton[segment="last"] { border-top-right-radius: 6px; border-bottom-right-radius: 6px; border-left: none; }
QPushButton[segment]:checked { background: %(accent)s; color: #ffffff; border-color: %(accent)s; }
QLineEdit { background: %(input)s; border: 1px solid %(border)s; border-radius: 6px; padding: 4px 8px;
            selection-background-color: palette(highlight); }
QLineEdit:focus { border: 2px solid %(accent)s; padding: 3px 7px; }
QLineEdit[error="true"], QLineEdit[error="true"]:focus { border: 2px solid %(danger)s; padding: 3px 7px; }
QTableWidget#tones { background: transparent; border: none; }
QTableWidget#tones QHeaderView, QTableWidget#tones QTableCornerButton::section { background: transparent; border: none; }
QTableWidget#tones QHeaderView::section { background: transparent; border: none; color: %(muted)s;
                                          border-bottom: 1px solid %(border)s; padding: 4px 6px; }
QToolButton#play { border: none; padding: 2px; }
QPushButton[faq="true"], QPushButton[faq="true"]:checked, QPushButton[faq="true"]:pressed {
    background: transparent; border: none; border-radius: 5px; margin: 0; padding: 5px 6px; text-align: left;
    font-weight: 600; }
QPushButton[faq="true"]:hover { color: %(accent)s; }
QPushButton[faq="true"]:focus { color: %(accent)s; background: %(input)s; }
QListWidget#nav { border: none; background: transparent; padding-top: 12px; outline: none; }
QListWidget#nav::item { padding: 5px 10px; margin: 1px 10px; border-radius: 6px; }
QListWidget#nav::item:selected:active { background: %(accent)s; color: #ffffff; }
QListWidget#nav::item:selected:!active { background: %(inactive)s; color: palette(window-text); }
QListWidget#nav:disabled::item:selected { background: transparent; }
QFrame#pendingBar { border: none; border-top: 1px solid %(border)s; background: %(bar)s; }
"""


# macOS: AppKit draws apps whose Python was built with an older SDK (e.g. uv's Python) in its compatibility
# look (grey windows, white bordered buttons). These rules give every build the current macOS look.
MAC_STYLE = """
QMainWindow, QDialog { background: %(window)s; }
QPushButton { background: %(button)s; border: none; border-radius: 6px; margin: 5px 6px; padding: 3px 14px;
              min-height: 16px; }
QPushButton:pressed { background: %(button_pressed)s; }
QPushButton:disabled { background: %(button_disabled)s; color: %(button_disabled_text)s; }
QPushButton:default { background: %(accent)s; color: #ffffff; }
QPushButton:default:pressed { background: %(accent_pressed)s; }
QComboBox { background: %(button)s; border: none; border-radius: 6px; margin: 4px 3px; padding: 3px 24px 3px 10px;
            min-height: 18px; combobox-popup: 1; }
QComboBox:disabled { background: %(button_disabled)s; color: %(button_disabled_text)s; }
QComboBox::drop-down { border: none; width: 22px; subcontrol-origin: padding; subcontrol-position: right center; }
QComboBox::down-arrow { image: url("%(chevrons)s"); width: 9px; height: 14px; }
QMenu { background: %(menu)s; }
QRadioButton { spacing: 7px; }
QRadioButton::indicator { width: 16px; height: 16px; }
QRadioButton::indicator:unchecked { image: url("%(radio_off)s"); }
QRadioButton::indicator:checked { image: url("%(radio_on)s"); }
QRadioButton::indicator:unchecked:focus { image: url("%(radio_off_focus)s"); }
QRadioButton::indicator:checked:focus { image: url("%(radio_on_focus)s"); }
"""
MAC_WINDOW = {False: (255, 255, 255), True: (30, 30, 30)}             # current macOS look, light / dark
# (fill, pressed, disabled fill, disabled text), measured from the native look
MAC_BUTTON = {False: ("#ebebeb", "#d6d6d6", "#f5f5f5", "#b8b8b8"), True: ("#393939", "#4a4a4a", "#313131", "#646464")}


def _rgb(c):
    return (c.red(), c.green(), c.blue())


def _mix(a, b, t: float) -> str:
    return "#%02x%02x%02x" % tuple(round((1 - t) * x + t * y) for x, y in zip(a, b))


def style_sheet(app) -> str:
    """Colours derived from the current system palette (recomputed when the system switches light/dark).

    * page and cards: cards stand out from the page in both modes (macOS gives window and base almost
      the same white in light mode, so the page is shaded slightly there; in dark mode cards are lifted);
    * secondary text mixes text and background (about 5:1 contrast, WCAG AA).
    """
    pal = app.palette()
    text, window, base = _rgb(pal.windowText().color()), _rgb(pal.window().color()), _rgb(pal.base().color())
    dark = sum(window) < 3 * 128
    if sys.platform == "darwin":
        window = MAC_WINDOW[dark]
    if dark:
        page, card = _mix(window, window, 0), _mix(window, (255, 255, 255), 0.05)
        border = _mix(window, (255, 255, 255), 0.14)
    else:
        page, card = _mix(window, (0, 0, 0), 0.045), _mix(base, base, 0)
        border = _mix(window, (0, 0, 0), 0.16)
    muted = _mix(text, window, 0.38)
    inp = _mix(window, (0, 0, 0), 0.18) if dark else _mix(window, (0, 0, 0), 0.035)   # never the card's colour
    disabled = _mix(window, (255, 255, 255), 0.10) if dark else _mix(window, (0, 0, 0), 0.07)
    # the bar of prepared changes: a lifted surface in dark mode, the card colour in light mode
    bar = _mix(window, (255, 255, 255), 0.07) if dark else card
    inactive = _mix(window, (255, 255, 255), 0.16) if dark else _mix(window, (0, 0, 0), 0.12)
    acc = _rgb(accent(pal))
    extra = ""
    if sys.platform == "darwin":
        button, pressed, off, off_text = MAC_BUTTON[dark]
        from importlib import resources
        chevrons = resources.files("xsptune.gui").joinpath("resources", f"chevrons-{'dark' if dark else 'light'}.svg")
        from .colors import radio_images
        extra = MAC_STYLE % {**radio_images(accent(pal).name(), dark),
                             "window": _mix(window, window, 0), "button": button, "button_pressed": pressed,
                             "chevrons": str(chevrons).replace('"', ""), "menu": "#282828" if dark else "#ffffff",
                             "button_disabled": off, "button_disabled_text": off_text, "accent": accent(pal).name(),
                             "accent_pressed": _mix(acc, (0, 0, 0), 0.18)}
    return extra + STYLE % {"muted": muted, "page": page, "card": card, "border": border, "input": inp, "disabled": disabled,
                    "bar": bar, "inactive": inactive, "accent": accent(pal).name(),
                    "accent_pressed": _mix(acc, (0, 0, 0), 0.18), "warning": status_color("warning", dark), "danger": status_color("danger", dark)}


def watch_color_scheme(app) -> None:
    """Re-apply the style sheet when macOS/Windows/Linux switch between light and dark at run time."""
    def refresh(*_args):
        sheet = style_sheet(app)
        if sheet != app.styleSheet():
            app.setStyleSheet(sheet)       # re-polishes every widget with the new colours
            win = getattr(app, "main_window", None)
            if win is not None and win.state is not None:
                win._publish_now(None)     # rebuild items drawn with palette colours (play icons, file names)
            if win is not None:
                win.operation.restyle()
                win.update_nav_icons()
            for w in app.topLevelWidgets():
                w.update()
    hints = app.styleHints()
    if hasattr(hints, "colorSchemeChanged"):          # Qt 6.5+
        hints.colorSchemeChanged.connect(lambda *_a: QTimer.singleShot(0, refresh))
    if hasattr(app, "paletteChanged"):                # older Qt, and palette changes made by the user
        app.paletteChanged.connect(lambda *_a: QTimer.singleShot(0, refresh))
    app._xsptune_refresh_style = refresh              # used by tests


def NOT_FOUND() -> str:  # noqa: N802 - reads like a constant at call sites
    return _("Speaker not found. Connect it to this computer with a USB data cable and turn it on "
             "(hold the power button until it lights up), then try again.")


def speaker_mode() -> str:
    """"normal", "maintenance" or "none". Safe to call from a worker thread; never needs root."""
    from ..transport.uboot import loader_present
    try:
        from ..transport import serial_cfg
        if serial_cfg.find_ports():
            return "normal"
    except Exception:  # noqa: BLE001 - pyserial missing or port enumeration failed
        pass
    try:
        return "maintenance" if loader_present() else "none"
    except Exception:  # noqa: BLE001
        return "none"


class MainWindow(QMainWindow):
    def __init__(self, poll: bool = True):
        super().__init__()
        self.setWindowTitle("XSPtune")
        self.resize(980, 700)
        self.setMinimumSize(QSize(760, 560))
        self.dev: Device | None = None
        self.state: dict | None = None
        self.plan = None
        self.mode = "none"
        self.busy = False
        self.device_run = None
        self.queue = tasks.Queue(self)
        self.queue.idle.connect(self._publish)
        self.latest = None
        self.player = TonePlayer(self)

        from .help import HelpPage
        self.pages = [HomePage(self), TonesPage(self), EqPage(self), NamePage(self), HelpPage(self)]
        self.operation = OperationPage(self)            # not in the navigation: shown for backup/write
        self.operation.back_btn.clicked.connect(self.leave_operation)
        self.operation.done.clicked.connect(self.leave_operation)
        self.operation.go.clicked.connect(lambda: self.run_device("apply"))
        self.nav = QListWidget(objectName="nav")
        self.nav.addItems([_("Home"), _("Tones"), _("Equalizer"), _("Name"), _("Help")])
        self.nav.setIconSize(QSize(16, 16))
        self.update_nav_icons()
        self.nav.setFixedWidth(190)
        self.stack = QStackedWidget()
        for p in self.pages:
            self.stack.addWidget(p)
        self.stack.addWidget(self.operation)
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.nav.currentRowChanged.connect(lambda row: self.show_btn.setVisible(row != 0))

        self.pending_bar = QFrame(objectName="pendingBar")
        bar = QHBoxLayout(self.pending_bar)
        bar.setContentsMargins(20, 4, 20, 4)
        self.pending_label = QLabel()
        self.show_btn = QPushButton(_("See changes"))      # the list on Home, where each can be discarded
        self.show_btn.clicked.connect(self.show_changes)
        self.discard_btn = QPushButton(_("Discard all"))
        self.discard_btn.clicked.connect(self.discard)
        self.write_btn = QPushButton(_("Review and write…"))
        self.write_btn.setDefault(True)
        self.write_btn.setProperty("primary", True)
        self.write_btn.clicked.connect(self.review)
        bar.addWidget(self.pending_label, 1)
        for b in (self.show_btn, self.discard_btn, self.write_btn):
            # lay out by the widget's own rect: macOS otherwise subtracts the focus-ring margins only until
            # the style sheet is re-applied (light/dark switch), and the bar grew by 12 px after a switch
            b.setAttribute(Qt.WA_LayoutUsesWidgetRect)
            bar.addWidget(b)
        self.pending_bar.hide()

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        right.addWidget(self.stack, 1)
        right.addWidget(self.pending_bar)
        central = QWidget()
        row = QHBoxLayout(central)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        side = QWidget()
        side.setFixedWidth(self.nav.width())
        column = QVBoxLayout(side)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(self.nav, 1)
        self.version_label = QLabel(f"XSPtune {__version__}")        # discreet, and selectable for bug reports
        self.version_label.setProperty("muted", True)
        small = self.version_label.font()
        small.setPointSizeF(small.pointSizeF() * 0.85)
        self.version_label.setFont(small)
        self.version_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.version_label.setContentsMargins(20, 0, 12, 12)
        column.addWidget(self.version_label)
        row.addWidget(side)
        line = QFrame()
        line.setFrameShape(QFrame.VLine)
        line.setFrameShadow(QFrame.Plain)
        line.setStyleSheet("color: palette(mid)")
        row.addWidget(line)
        row.addLayout(right, 1)
        self.setCentralWidget(central)

        self._menus()
        self.nav.setCurrentRow(0)
        self.load_workspace()
        self.set_mode("none")
        if poll:
            self.timer = QTimer(self, interval=2500)
            self.timer.timeout.connect(self.poll)
            self.timer.start()
            QTimer.singleShot(0, self.poll)

    # ------------------------------------------------------------------------------------ menus
    def _menus(self) -> None:
        m = self.menuBar().addMenu(_("&File"))
        a = m.addAction(_("Open data folder"))
        a.triggered.connect(self.open_data_folder)
        self.adopt_action = m.addAction(_("Use an older backup as factory reference…"))
        self.adopt_action.triggered.connect(self.adopt_original)
        m.addSeparator()
        a = m.addAction(_("Quit"))
        a.setShortcut(QKeySequence.Quit)
        a.triggered.connect(self.close)

        m = self.menuBar().addMenu(_("&View"))
        for i, page in enumerate((_("Home"), _("Tones"), _("Equalizer"), _("Name"))):
            a = m.addAction(page)
            a.setShortcut(QKeySequence(f"Ctrl+{i + 1}"))         # ⌘1…⌘4 on macOS
            a.triggered.connect(lambda _c=False, row=i: self.go_to(row))
        m.addSeparator()
        self.review_action = m.addAction(_("Review and write…"))
        self.review_action.setShortcut(QKeySequence("Ctrl+Return"))
        self.review_action.triggered.connect(lambda: self.write_btn.isVisible() and self.write_btn.isEnabled()
                                             and self.review())

        m = self.menuBar().addMenu(_("&Language"))
        group = QActionGroup(self)
        saved = i18n.saved_language()
        auto = m.addAction(_("System language"))
        auto.setCheckable(True)
        auto.setChecked(saved is None)
        auto.triggered.connect(lambda: self.change_language(None))
        group.addAction(auto)
        m.addSeparator()
        for code in i18n.available():
            a = QAction(i18n.name(code), self, checkable=True)
            a.setChecked(saved == code)
            a.triggered.connect(lambda _c=False, c=code: self.change_language(c))
            group.addAction(a)
            m.addAction(a)

        m = self.menuBar().addMenu(_("&Help"))
        a = m.addAction(_("XSPtune Help"))                          # first item of the Help menu (Apple HIG)
        a.setShortcut(QKeySequence.HelpContents)                    # ⌘? on macOS, F1 elsewhere
        a.triggered.connect(lambda: self.go_to(len(self.pages) - 1))
        a = m.addAction(_("Requirements…"))
        a.triggered.connect(lambda: self.show_requirements())   # triggered(bool) must not reach reqs
        from .. import uninstall
        if uninstall.installed_by_launcher():                   # installed by the launcher (uv tool)
            m.addSeparator()
            a = m.addAction(_("Uninstall XSPtune…"))
            a.triggered.connect(lambda: self.uninstall())
        a = m.addAction(_("About XSPtune"))
        a.triggered.connect(self.about)

    def go_to(self, row: int) -> None:
        item = self.nav.item(row)
        if self.nav.isEnabled() and item is not None and item.flags() & Qt.ItemIsEnabled:
            self.nav.setCurrentRow(row)

    # ------------------------------------------------------------------------------------ state
    def load_workspace(self) -> None:
        try:
            self.dev = Device.select(os.environ.get("XSPTUNE_DEVICE"))
        except RuntimeError:
            self.dev = None
        for i in (1, 2, 3):
            item = self.nav.item(i)
            item.setFlags(item.flags() & ~Qt.ItemIsEnabled if self.dev is None else item.flags() | Qt.ItemIsEnabled)
            item.setToolTip(_("Available after the first backup.") if self.dev is None else "")
        self.adopt_action.setEnabled(self.dev is not None)
        if self.dev is None:
            self.state = self.plan = None
            self._publish_now(None)
        else:
            self.refresh()

    def _snapshot(self):
        state = edits.state(self.dev)
        plan = operations.plan(self.dev) if self.dev.has_pending() else None
        return state, plan

    def refresh(self) -> None:
        dev = self.dev
        self.queue.submit(lambda: self._snapshot() if dev is self.dev else None, self._store, self.error)

    def edit(self, fn, *args) -> None:
        """Run an ``edits`` function on the workspace in the background, then refresh every page."""
        dev = self.dev
        if dev is None:
            return

        def job():
            fn(dev, *args)
            return self._snapshot()
        self.queue.submit(job, self._store, self.error)
        self._show_preparing()

    def _show_preparing(self) -> None:
        """Immediate feedback: the change appears at the bottom at once, then its summary when it is staged."""
        self.pending_bar.show()
        self.pending_label.setText(_("Preparing the change…"))
        self.write_btn.setEnabled(False)
        self.discard_btn.setEnabled(False)
        self.show_btn.setEnabled(False)

    def _store(self, snapshot) -> None:
        if snapshot is not None:
            self.latest = snapshot

    def _publish(self) -> None:
        if self.latest is not None:
            self._publish_now(self.latest)

    def _publish_now(self, snapshot) -> None:
        if snapshot:
            self.state, self.plan = snapshot
        for p in self.pages:
            p.refresh(self.state)
        QTimer.singleShot(0, self._fit_width)
        count = len(change_lines(self.plan.changes)) if self.plan else 0
        self.pending_bar.setVisible(count > 0)
        self.write_btn.setEnabled(True)
        self.discard_btn.setEnabled(True)
        self.show_btn.setEnabled(True)
        self.show_btn.setVisible(self.nav.currentRow() != 0)
        self.pending_label.setText(_("1 change prepared · not yet on the speaker") if count == 1 else
                                   _("{n} changes prepared · not yet on the speaker").format(n=count))

    def _fit_width(self) -> None:
        """Pages never scroll sideways: the window is at least as wide as the widest page needs (for
        example an equalizer with ten bands), and grows if it is narrower."""
        need = self.nav.width() + 1 + max(p.widget().minimumSizeHint().width() + p.verticalScrollBar().sizeHint().width()
                                          for p in (*self.pages, self.operation))
        self.setMinimumWidth(max(760, need))
        if self.width() < need:
            self.resize(need, self.height())

    def error(self, exc) -> None:
        self.refresh()
        QMessageBox.warning(self, "XSPtune", str(exc))

    # ------------------------------------------------------------------------------------ speaker
    def poll(self) -> None:
        if self.busy or getattr(self, "_polling", False):
            return
        self._polling = True

        def done(mode):
            self._polling = False
            if not self.busy:
                self.set_mode(mode)
        tasks.run_async(speaker_mode, done, lambda _e: done("none"))

    def set_mode(self, mode: str) -> None:
        self.mode = mode
        self.pages[0].set_speaker(mode)

    # ------------------------------------------------------------------------------------ actions
    def show_changes(self) -> None:
        self.go_to(0)
        home = self.pages[0]
        QTimer.singleShot(0, lambda: home.ensureWidgetVisible(home.changes, 0, 40))

    def discard(self) -> None:
        if self.dev and QMessageBox.question(self, "XSPtune", _(
                "Discard all the prepared changes? The speaker is not affected.")) == QMessageBox.Yes:
            self.dev.discard()
            self.refresh()

    def review(self) -> None:
        if self.queue.busy():                      # let the last edit land first
            QTimer.singleShot(150, self.review)
            return
        if not self.dev:
            return
        try:
            plan = operations.plan(self.dev)
        except operations.OperationError:
            return
        if plan.problems:
            QMessageBox.critical(self, "XSPtune", _("The prepared changes have invalid checksums and will not be written: {problems}")
                                 .format(problems=", ".join(plan.problems)))
            return
        self.operation.show_review(plan)
        self._enter_operation()

    def _enter_operation(self) -> None:
        """The review and the backup/write views are not sections: the sidebar shows no selection and is
        locked, so the only ways out are the page's own buttons."""
        self.return_to = self.nav.currentRow()
        self.stack.setCurrentWidget(self.operation)
        self.pending_bar.hide()
        self.nav.setEnabled(False)
        self.nav.clearSelection()

    def leave_operation(self) -> None:
        self.busy = False
        self.device_run = None
        self.nav.setEnabled(True)
        self.load_workspace()
        self.stack.setCurrentIndex(max(0, min(self.return_to, len(self.pages) - 1)) if self.dev else 0)
        self.nav.setCurrentRow(self.stack.currentIndex())
        self.poll()

    def run_device(self, kind: str) -> None:
        """Backup or apply, shown in the operation page: switch to maintenance mode (no privileges), then run
        the privileged step. Navigation is locked until it ends."""
        if self.mode == "none":
            QMessageBox.information(self, "XSPtune", NOT_FOUND())
            return
        if self.stack.currentWidget() is not self.operation:
            self._enter_operation()
        terminal = sys.platform == "darwin" and needs_elevation()
        page = self.operation
        page.start(kind, _("Authorize in the Terminal window that opens") if terminal else
                   _("Administrator authorization") if needs_elevation() else _("Connect to the speaker"))
        self.busy = True
        self.nav.setEnabled(False)
        if self.mode == "maintenance":
            page.step(0)

        def failed(exc):
            page.show_result(False, self.explain(exc))
            self.busy = False

        def switched(result):
            # let the system finish attaching the device before the privileged step opens it
            QTimer.singleShot(2500 if result == "switched" else 0, lambda: self._privileged(kind))
        tasks.run_async(operations.enter_maintenance, switched, failed)

    def _privileged(self, kind: str) -> None:
        page = self.operation
        page.step(1)
        run = DeviceRun(kind, self.dev.path.name if self.dev is not None and kind == "apply" else None, self)
        self.device_run = run
        leave = _("Now unplug the cable, wait about 10 seconds and turn the speaker on with its power button.")

        def connected():
            page.cancel.hide()                      # the speaker is open: the operation runs to its end
            page.step(2, _("Connected to the speaker. Keep the cable connected."))

        def progress(ev):
            if ev.get("stage") == "read":
                page.set_progress(ev["done"], ev["total"],
                                  _("Reading the speaker's memory… {pct}%").format(pct=ev["done"] * 100 // ev["total"]))
            elif ev.get("stage") == "sector":
                page.set_progress(ev["index"], ev["total"], _("Writing and verifying sector {i} of {n}…")
                                  .format(i=ev["index"], n=ev["total"]))

        def finished(status, result, log):
            self.busy = False
            self.device_run = None
            if status == "ok" and kind == "backup" and not result.get("accepted", True):
                page.show_result(False, _("The copy was saved in the backups folder, but it was not accepted as the "
                                          "speaker's current state: {problems}").format(
                    problems="; ".join(result.get("problems", []))) + "\n\n" + _(
                    "If a write was interrupted, write again to finish it, then make a new backup.") + "\n\n" + leave, log)
            elif status == "ok" and kind == "backup":
                text = _("Backup saved.")
                if result.get("first"):
                    text += " " + _("It is your factory reference: keep it private, it contains your pairings.")
                page.step(3)
                page.show_result(True, text + "\n\n" + leave, log)
            elif status == "ok":
                page.step(3)
                page.show_result(True, _("All changes were written and verified.") + "\n\n" + leave, log)
            elif status == "cancelled":
                page.show_result(False, _("Cancelled before the speaker was opened. Nothing was read or written.")
                                 + "\n\n" + leave, log)
            elif status == "not_authorized":
                page.show_result(False, _("The authorization did not complete. Nothing was read or written.")
                                 + "\n\n" + leave, log)
            else:
                text = result.get("message") or _("The operation failed.")
                if result.get("wrote"):
                    text += "\n\n" + _("The write did not finish, so part of it may already be on the speaker. "
                                        "Keep the cable connected and write again: XSPtune resumes where it stopped.")
                page.show_result(False, text + "\n\n" + leave, log)

        def cancel():
            if not run.cancel():                    # already connected: keep showing the operation
                page.cancel.hide()
        run.connected.connect(connected)
        run.progress.connect(progress)
        run.finished.connect(finished)
        run.start()
        if run.cancellable():
            page.detail.setText(_("Type your Mac password in the Terminal window. XSPtune never sees it.")
                                if run.waiting_terminal else _("Authorize the access to the speaker."))
            page.cancel.clicked.connect(cancel)
            page.cancel.show()

    def explain(self, exc) -> str:
        code = getattr(exc, "code", None)
        return {
            "not_found": NOT_FOUND(),
            "unsupported_firmware": _("This speaker's firmware is not supported by XSPtune. Nothing was changed."),
            "switch_failed": _("The speaker did not switch to maintenance mode. Unplug it, wait 10 seconds, "
                               "reconnect it and try again."),
        }.get(code, str(exc))

    def preview_tone(self, name: str, db: float, sound: str = "original") -> None:
        if self.dev:
            try:
                self.player.play(edits.tone_preview(self.dev, name, db, sound))
            except (ValueError, KeyError, OSError) as exc:
                QMessageBox.warning(self, "XSPtune", str(exc))

    def open_data_folder(self) -> None:
        path = self.dev.path if self.dev else home()
        path.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def adopt_original(self) -> None:
        if not self.dev:
            return
        name, _f = QFileDialog.getOpenFileName(self, _("Choose an older full backup"), str(self.dev.path / "backups"),
                                               _("Flash backups (*.bin)"))
        if not name:
            return
        answer = QMessageBox.question(self, "XSPtune", _(
            "Use this file as the factory reference? Tone levels will be measured against it from now on. "
            "Do this only if the speaker had been modified before your first backup."))
        if answer != QMessageBox.Yes:
            return
        try:
            with open(name, "rb") as f:
                operations.adopt_original(self.dev, f.read())
        except (OSError, ValueError, operations.OperationError) as exc:
            QMessageBox.warning(self, "XSPtune", _("Not adopted: {reason}").format(reason=exc))
            return
        self.dev.meta["original_adopted_from"] = os.path.basename(name)
        self.dev.save_meta()
        self.refresh()

    def change_language(self, code: str | None) -> None:
        i18n.save_language(code)
        app = QApplication.instance()
        apply_direction(app)
        new = MainWindow()
        new.setGeometry(self.geometry())
        new.nav.setCurrentRow(self.nav.currentRow())
        new.show()
        app.main_window = new
        self.close()

    def about(self) -> None:
        QMessageBox.about(self, _("About XSPtune"), "<h3>XSPtune {v}</h3><p>{a}</p><p>{b}</p><p>{c}</p>".format(
            v=__version__,
            a=_("Customize the prompt tones, Bluetooth name and equalizer of the Xiaomi Sound Pocket (MDZ-37-DB) speaker."),
            b=_("Free software under the MIT License. Not affiliated with Xiaomi or JieLi. "
                "It writes to the speaker's memory: you use it at your own risk."),
            c=_("Your backups contain your Bluetooth pairings: keep them private.")))

    def show_requirements(self, reqs=None) -> None:
        from .requirements import RequirementsDialog
        RequirementsDialog(self, reqs).exec()

    def check_requirements(self) -> None:
        """At start-up: open the Requirements window once if something required is missing."""
        from .. import requirements
        reqs = requirements.check()
        if requirements.missing_required(reqs):
            self.show_requirements(reqs)

    NAV_ICONS = ("nav-home", "nav-tones", "nav-equalizer", "nav-name", "nav-help")

    def update_nav_icons(self) -> None:
        """Sidebar icons in the accent colour (Apple HIG, Sidebars); on the selected item, white on the accent
        background, or the text colour on the grey background of an inactive window."""
        from PySide6.QtGui import QPalette

        from .colors import svg_icon
        pal = self.nav.palette()
        selected = "#ffffff" if self.isActiveWindow() else pal.color(QPalette.WindowText)
        for row, name in enumerate(self.NAV_ICONS):
            self.nav.item(row).setIcon(svg_icon(name, accent(pal), selected))

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == event.Type.ActivationChange and hasattr(self, "nav"):
            self.update_nav_icons()

    def uninstall(self) -> None:
        """Quit and open a visible terminal that removes XSPtune (see :mod:`xsptune.uninstall`)."""
        from .. import requirements, uninstall
        if self.busy:
            QMessageBox.information(self, "XSPtune", _("Wait until the backup or write finishes."))
            return
        box = QMessageBox(QMessageBox.Warning, _("Uninstall XSPtune"),
                          _("XSPtune will close and a terminal window will remove it, showing each step. It asks "
                            "separately whether to delete your backups; by default they are kept."),
                          QMessageBox.Cancel, self)
        go = box.addButton(_("Uninstall"), QMessageBox.DestructiveRole)
        box.setDefaultButton(QMessageBox.Cancel)
        box.exec()
        if box.clickedButton() is not go:
            return
        if requirements.open_terminal(uninstall.script(os.getpid()), "uninstall"):
            QApplication.quit()
        else:
            QMessageBox.warning(self, "XSPtune", _("No terminal window could be opened. Run this command yourself:")
                                + "\n\nuv tool uninstall xsptune")

    def closeEvent(self, event) -> None:
        if self.busy and self.stack.currentWidget() is self.operation:
            event.ignore()
            return
        self.player.cleanup()
        super().closeEvent(event)


def app_icon() -> QIcon:
    from importlib import resources
    return QIcon(str(resources.files("xsptune.gui").joinpath("resources", "xsptune.png")))


def apply_direction(app: QApplication) -> None:
    app.setLayoutDirection(Qt.RightToLeft if i18n.is_rtl() else Qt.LeftToRight)


def main(argv=None) -> int:
    app = QApplication.instance() or QApplication(sys.argv if argv is None else argv)
    app.setApplicationName("XSPtune")
    app.setApplicationDisplayName("XSPtune")
    app.setWindowIcon(app_icon())             # window and, on macOS, the Dock
    app.setStyleSheet(style_sheet(app))
    watch_color_scheme(app)
    apply_direction(app)
    app.main_window = MainWindow()
    app.main_window.show()
    QTimer.singleShot(300, app.main_window.check_requirements)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
