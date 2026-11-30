"""GUI smoke tests on a synthetic workspace (offscreen; skipped when PySide6 is not installed)."""
import json
import os
import sys
import tempfile
import time
import unittest

sys.path[:0] = [os.path.join(os.path.dirname(__file__), "..", "src"), os.path.dirname(__file__)]
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication, QMessageBox
except ImportError:  # pragma: no cover
    QApplication = None

import gui_demo  # noqa: E402
from xsptune import i18n  # noqa: E402


@unittest.skipIf(QApplication is None, "PySide6 not installed (pip install 'xsptune[gui]')")
class Gui(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.env = {k: os.environ.get(k) for k in ("XSPTUNE_HOME", "XSPTUNE_LANG", "XSPTUNE_SETS")}
        os.environ["XSPTUNE_LANG"] = "en"
        i18n.reload()
        self.tmp = tempfile.mkdtemp()
        os.environ["XSPTUNE_SETS"] = os.path.join(self.tmp, "inbox")      # never the user's real sets folder
        from xsptune.gui import app
        self.mod = app

    def tearDown(self):
        for k, v in self.env.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v
        i18n.reload()

    def settle(self, win, seconds=20):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.01)
            if not win.queue.busy() and all(not getattr(p, "timer", None) or not p.timer.isActive() for p in win.pages):
                break
        for _ in range(5):
            self.app.processEvents()

    def window(self):
        win = self.mod.MainWindow(poll=False)
        win.set_mode("normal")
        self.settle(win)
        return win

    def test_first_run_asks_for_a_backup(self):
        os.environ["XSPTUNE_HOME"] = self.tmp
        win = self.window()
        self.assertIsNone(win.dev)
        self.assertFalse(win.nav.item(1).flags() & self.mod.Qt.ItemIsEnabled)
        self.assertIn("first backup", win.pages[0].backup_btn.text())
        win.close()

    def test_edit_review_discard(self):
        dev = gui_demo.make_workspace(self.tmp)
        win = self.window()
        self.assertFalse(win.pending_bar.isVisibleTo(win))
        tones, eq, name = win.pages[1], win.pages[2], win.pages[3]

        tones.all_slider.setValue(-8)                 # -12 dB: only chosen, nothing staged yet
        self.settle(win)
        self.assertFalse(dev.has_pending())
        self.assertTrue(tones.all_apply.isEnabled())
        tones.all_apply.click()
        self.settle(win)
        self.assertFalse(tones.all_apply.isEnabled())
        self.assertTrue(dev.has_pending())
        self.assertEqual({t["db_vs_original"] for t in win.state["tones"] if t["editable"]}, {-12.0})

        name.edit.setText("Kitchen")
        name._save()
        self.settle(win)
        self.assertEqual(win.state["name"], "Kitchen")

        _band, slider, _label = eq.band_widgets[0]
        slider.setValue(slider.value() + 4)           # +2 dB, staged after the debounce
        self.settle(win)
        kinds = sorted({c["kind"] for c in win.plan.changes})
        self.assertEqual(kinds, ["eq", "name", "tone"])
        self.assertIn("3 changes", win.pending_label.text())

        QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
        win.discard()
        self.settle(win)
        self.assertFalse(dev.has_pending())
        self.assertIsNone(win.plan)
        win.close()

    def test_discard_one_change(self):
        dev = gui_demo.make_workspace(self.tmp)
        win = self.window()
        win.edit(__import__("xsptune.edits", fromlist=["x"]).set_tones, -12.0)
        win.pages[3].edit.setText("Kitchen")
        win.pages[3]._save()
        self.settle(win)
        home = win.pages[0]
        self.assertEqual(home.change_rows.count(), 2)                # name, tones: one row each
        name_row = home.change_rows.itemAt(0).widget()
        name_row.findChildren(self.mod.QPushButton)[0].click()      # discard only the name
        self.settle(win)
        self.assertEqual(sorted({c["kind"] for c in win.plan.changes}), ["tone"])
        self.assertNotEqual(win.state["name"], "Kitchen")
        home.change_rows.itemAt(0).widget().findChildren(self.mod.QPushButton)[0].click()
        self.settle(win)
        self.assertFalse(dev.has_pending())                          # nothing left: back to the speaker's state
        win.close()

    def test_set_in_sets_folder_is_offered_and_imported(self):
        import fixtures
        from pathlib import Path
        from xsptune import tonesets
        gui_demo.make_workspace(self.tmp)
        folder = Path(os.environ["XSPTUNE_SETS"], "garden")
        folder.mkdir(parents=True)
        (folder / "set.json").write_text('{"format": 1, "name": "Garden"}')
        (folder / "du.mp3").write_bytes(fixtures.mp3(frames=tonesets.FRAMES["du"], gain=140))
        win = self.window()
        page = win.pages[1]
        win.nav.setCurrentRow(1)
        win.show()
        self.settle(win)
        page.scan_inbox()
        self.assertTrue(page.inbox.isVisibleTo(win))
        page.import_path(folder)
        self.settle(win)
        self.assertEqual(page.all_sound.currentData(), "user-garden")
        self.assertFalse(page.inbox.isVisibleTo(win))
        self.assertIn("Garden", page.notice.text())
        win.close()

    def test_ai_instructions_point_to_the_sets_folder(self):
        from xsptune.gui import aiset
        text = aiset.instructions(True, "calm chimes", "", "Garden")
        self.assertIn("sets guide", text)
        self.assertIn(os.environ["XSPTUNE_SETS"], text)
        self.assertIn("calm chimes", text)

    def test_style_follows_light_and_dark(self):
        from PySide6.QtGui import QColor, QPalette
        old = QPalette(self.app.palette())
        try:
            for window, text in (("#ffffff", "#000000"), ("#1f1f1f", "#ffffff")):
                pal = QPalette(old)
                for role, c in ((QPalette.Window, window), (QPalette.Base, window), (QPalette.WindowText, text)):
                    pal.setColor(role, QColor(c))
                self.app.setPalette(pal)
                sheet = self.mod.style_sheet(self.app)
                card = sheet.split('QFrame[card="true"] { background: ')[1][:7]
                page = sheet.split("QWidget#pageBody { background: ")[1][:7]
                self.assertNotEqual(card, page)                 # cards always stand out from the page
            # on macOS the window colour is the current native look's, not the palette's (see MAC_WINDOW)
            self.assertIn("#1e1e1e" if sys.platform == "darwin" else "#1f1f1f", sheet)
        finally:
            self.app.setPalette(old)

    def test_macos_compatibility_palette_looks_current(self):
        """uv's Python (older SDK) gets AppKit's compatibility palette; the app must look the same."""
        from unittest import mock

        from PySide6.QtGui import QColor, QPalette
        old = QPalette(self.app.palette())
        sheets = []
        try:
            with mock.patch.object(self.mod.sys, "platform", "darwin"):
                for window, button in (("#ffffff", "#ffffff"), ("#ececec", "#ececec")):
                    pal = QPalette(old)
                    for role, c in ((QPalette.Window, window), (QPalette.Button, button),
                                    (QPalette.Base, "#ffffff"), (QPalette.WindowText, "#000000")):
                        pal.setColor(role, QColor(c))
                    self.app.setPalette(pal)
                    sheets.append(self.mod.style_sheet(self.app))
        finally:
            self.app.setPalette(old)
        self.assertEqual(sheets[0], sheets[1])
        self.assertIn("QPushButton { background: #ebebeb", sheets[0])

    def test_band_labels_are_short(self):
        from xsptune.gui.pages import band_hz
        self.assertEqual([band_hz(f) for f in (25, 113, 1082, 2299, 10378, 22000)],
                         ["25", "113", "1.1k", "2.3k", "10k", "22k"])

    def test_invalid_name_cannot_be_prepared(self):
        gui_demo.make_workspace(self.tmp)
        win = self.window()
        page = win.pages[3]
        page.edit.setText("x" * 32)
        self.assertFalse(page.save.isEnabled())
        page.edit.setText("ñ" * 15)                   # 30 bytes
        self.assertTrue(page.save.isEnabled())
        win.close()

    def test_language_switch_rebuilds_window(self):
        gui_demo.make_workspace(self.tmp)
        os.environ.pop("XSPTUNE_LANG")
        win = self.window()
        win.change_language("es")
        new = self.app.main_window
        self.settle(new)
        self.assertEqual(new.nav.item(1).text(), "Avisos")
        self.assertEqual(i18n.saved_language(), "es")
        new.change_language("ar")
        self.assertEqual(self.app.layoutDirection(), self.mod.Qt.RightToLeft)
        self.app.main_window.change_language(None)
        self.assertEqual(self.app.layoutDirection(), self.mod.Qt.LeftToRight)
        self.app.main_window.close()


@unittest.skipIf(QApplication is None, "PySide6 not installed")
@unittest.skipIf(sys.platform == "win32", "the USB helper is used on macOS and Linux only")
class RequirementsWindow(unittest.TestCase):
    def test_rows_and_buttons(self):
        from PySide6.QtWidgets import QPushButton
        from xsptune.gui.requirements import RequirementsDialog
        from xsptune.requirements import Requirement
        QApplication.instance() or QApplication([])
        reqs = [Requirement("libusb", "libusb", False, True, "d", "brew install libusb", "https://libusb.info"),
                Requirement("clt", "tools", True, True, "d", "xcode-select --install", "https://x"),
                Requirement("winusb", "driver", None, True, "d", None, "https://zadig.akeo.ie")]
        dlg = RequirementsDialog(None, reqs)
        labels = [b.text() for b in dlg.body.findChildren(QPushButton)]
        self.assertEqual(labels.count("Install…"), 1)            # only for what is missing
        self.assertEqual(labels.count("Official page"), 3)
        dlg.refresh()                                            # e.g. after a light/dark switch
        self.assertEqual(dlg.grid.rowCount() >= 3, True)
        dlg.deleteLater()

    def test_help_menu_opens_it(self):
        """Through the real menu action: QAction.triggered passes a bool that must not reach the dialog."""
        from unittest import mock

        from xsptune import requirements
        from xsptune.gui import app as gui_app
        from xsptune.gui.requirements import RequirementsDialog
        QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(os.environ, {"XSPTUNE_HOME": tmp, "XSPTUNE_LANG": "en"}):
            i18n.reload()
            w = gui_app.MainWindow(poll=False)
            opened = []
            with mock.patch.object(RequirementsDialog, "exec", lambda self: opened.append(list(self.reqs))), \
                    mock.patch.object(requirements, "check", lambda: [requirements.Requirement("k", "l", True, True)]):
                action = next(a for m in w.menuBar().actions() for a in m.menu().actions()
                              if a.text() == "Requirements…")
                action.trigger()
            self.assertEqual(len(opened), 1)
            self.assertEqual(opened[0][0].key, "k")
            w.close()


class HelpSection(unittest.TestCase):
    def test_help_page_is_always_available(self):
        """Help is the last item of the sidebar, usable before the first backup, with working shortcuts."""
        from unittest import mock

        from xsptune.gui import app as gui_app
        from xsptune.gui.help import HelpPage, sections
        QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(os.environ, {"XSPTUNE_HOME": tmp, "XSPTUNE_LANG": "en"}):
            i18n.reload()
            w = gui_app.MainWindow(poll=False)
            last = w.nav.count() - 1
            self.assertEqual(w.nav.item(last).text(), "Help")
            self.assertTrue(w.nav.item(last).flags() & gui_app.Qt.ItemIsEnabled)   # no backup yet
            page = w.pages[last]
            self.assertIsInstance(page, HelpPage)
            w.go_to(last)
            self.assertIs(w.stack.currentWidget(), page)
            self.assertTrue(all(e.question and e.answer for _t, items in sections() for e in items))
            q = next(q for q in page.questions if q.entry.action == "requirements")
            self.assertTrue(q.answer.isHidden())                           # answers start closed
            q.toggle.click()
            self.assertFalse(q.answer.isHidden())
            with mock.patch.object(w, "show_requirements") as shown:
                q.button.click()
            shown.assert_called_once_with()
            copy = next(q for q in page.questions if q.entry.action == "copy")     # installed from source
            copy.button.click()
            self.assertEqual(QApplication.clipboard().text(), "pip uninstall xsptune")
            from xsptune import uninstall
            with mock.patch.object(uninstall, "installed_by_launcher", lambda: True):
                how = next(e for _t, items in sections() for e in items if e.question == "How do I uninstall XSPtune?")
            self.assertEqual(how.action, "uninstall")
            with mock.patch.object(gui_app.sys, "platform", "darwin"):      # only this system's instructions
                text = " ".join(e.answer for _t, items in sections() for e in items)
            self.assertNotIn("Windows", text.replace("WinUSB", ""))
            # Apple HIG: the app's help is the first item of the Help menu
            help_menu = next(m.menu() for m in w.menuBar().actions() if m.text() == "&Help")
            first = help_menu.actions()[0]
            self.assertEqual(first.text(), "XSPtune Help")
            w.go_to(0)
            first.trigger()
            self.assertIs(w.stack.currentWidget(), page)
            w.close()

    def test_disclosure_triangle_follows_the_reading_direction(self):
        from xsptune.gui.help import disclosure_icon
        QApplication.instance() or QApplication([])
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QPushButton
        b = QPushButton()

        def dark_side(icon):           # which half holds more of the triangle: it points away from its base
            img = icon.pixmap(27, 27).toImage()
            left = sum(img.pixelColor(x, y).alpha() for x in range(0, 9) for y in range(27))
            right = sum(img.pixelColor(x, y).alpha() for x in range(18, 27) for y in range(27))
            return "left" if left > right else "right"
        self.assertEqual(dark_side(disclosure_icon(b, False)), "left")     # base at the leading edge, points right
        b.setLayoutDirection(Qt.RightToLeft)
        self.assertEqual(dark_side(disclosure_icon(b, False)), "right")    # mirrored: points left


class SidebarIcons(unittest.TestCase):
    def test_every_item_has_an_icon_that_follows_the_selection(self):
        from unittest import mock

        from PySide6.QtGui import QIcon
        from xsptune.gui import app as gui_app
        QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"XSPTUNE_HOME": tmp}):
            w = gui_app.MainWindow(poll=False)
            self.assertEqual(len(w.NAV_ICONS), w.nav.count())
            for row in range(w.nav.count()):
                icon = w.nav.item(row).icon()
                self.assertFalse(icon.isNull())
                normal = icon.pixmap(16, 16, QIcon.Normal).toImage()
                selected = icon.pixmap(16, 16, QIcon.Selected).toImage()
                self.assertNotEqual(normal, selected)                  # white (or text colour) when selected
            w.close()


class Runner(unittest.TestCase):
    """DeviceRun: the operation runs in the GUI process; only the (fake) helper is "privileged"."""

    def setUp(self):
        import socket  # noqa: F401
        import threading
        from unittest import mock

        import fixtures
        from fake_loader import FakeLoader
        from xsptune import loaderblob, operations, privileged, usbhelper
        from xsptune.gui import runner
        self.app = QApplication.instance() or QApplication([])
        self.mock, self.threading, self.runner, self.privileged = mock, threading, runner, privileged
        self.usbhelper, self.operations = usbhelper, operations
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patches = [mock.patch.dict(os.environ, {"XSPTUNE_HOME": self.tmp.name, "XSPTUNE_LANG": "en"}),
                   mock.patch.object(loaderblob, "get", lambda *a: b"L" * 23552)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        i18n.reload()
        self.raw = fixtures.build()
        self.port = FakeLoader(self.raw, fixtures.CHIP_KEY)

    def wait(self, run, seconds=20):
        result = []
        run.finished.connect(lambda status, res, log: result.append((status, res, log)))
        return result

    def spin(self, result, seconds=20):
        end = time.monotonic() + seconds
        while not result and time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertTrue(result, "the run did not finish")
        return result[0]

    def helper_run(self, kind="backup", device=None):
        """A DeviceRun whose helper is a thread serving the fake loader once ``go`` is set."""
        test = self
        link = self.privileged.HelperLink(peer_uid=os.getuid())
        launch = self.mock.Mock(link=link, install=False)
        self.go = self.threading.Event()
        self.helper_error = []

        def start_helper(run):
            def serve():
                test.go.wait(10)
                try:
                    sock = test.usbhelper.connect(str(link.path), os.getuid())
                except test.usbhelper.HelperError as exc:
                    test.helper_error.append(exc)
                    return
                with sock:
                    test.usbhelper.Server(sock, lambda blob: test.port).run()
            self.threading.Thread(target=serve, daemon=True).start()
        for p in (self.mock.patch.object(self.privileged, "needs_helper", lambda: True),
                  self.mock.patch.object(self.privileged, "Launch", lambda *a: launch),
                  self.mock.patch.object(self.runner.DeviceRun, "_start_helper", start_helper)):
            p.start()
            self.addCleanup(p.stop)
        return self.runner.DeviceRun(kind, device)

    def test_backup_without_elevation(self):
        with self.mock.patch.object(self.privileged, "needs_helper", lambda: False), \
                self.mock.patch("xsptune.transport.uboot.Loader", lambda blob, sha: self.port):
            run = self.runner.DeviceRun("backup")
            events = []
            run.progress.connect(events.append)
            result = self.wait(run)
            run.start()
            self.assertFalse(run.cancellable())
            status, res, log = self.spin(result)
        self.assertEqual(status, "ok")
        self.assertTrue(res["first"] and res["accepted"])
        self.assertTrue(any(e["stage"] == "read" for e in events))

    @unittest.skipIf(sys.platform == "win32", "the USB helper is used on macOS and Linux only")
    def test_helper_connects_and_cannot_be_cancelled_afterwards(self):
        run = self.helper_run()
        connected = []
        run.connected.connect(lambda: connected.append(run.cancel()))
        result = self.wait(run)
        run.start()
        self.assertTrue(run.cancellable())
        self.go.set()
        status, res, log = self.spin(result)
        self.assertEqual((status, connected), ("ok", [False]))
        self.assertIn("USB helper connected", log)
        self.assertTrue(self.port.closed)

    @unittest.skipIf(sys.platform == "win32", "the USB helper is used on macOS and Linux only")
    def test_cancel_before_the_password_runs_nothing(self):
        run = self.helper_run()
        result = self.wait(run)
        run.start()
        self.assertTrue(run.cancel())
        status, res, log = self.spin(result)
        self.go.set()                                       # the password is typed after cancelling
        end = time.monotonic() + 10
        while not self.helper_error and time.monotonic() < end:
            time.sleep(0.01)
        self.assertEqual(status, "cancelled")
        self.assertTrue(self.helper_error)
        self.assertEqual(self.port.log, [])

    @unittest.skipIf(sys.platform == "win32", "the USB helper is used on macOS and Linux only")
    def test_authorization_that_fails_is_not_a_cancel(self):
        run = self.helper_run()
        result = self.wait(run)
        run.start()
        run.exit_file = __import__("pathlib").Path(self.tmp.name) / "exit_code"
        run.exit_file.write_text("1")                       # sudo ended without the helper connecting
        status, res, log = self.spin(result)
        self.assertEqual(status, "not_authorized")

    @unittest.skipIf(sys.platform == "win32", "the USB helper is used on macOS and Linux only")
    def test_interrupted_write_is_reported_as_such(self):
        from xsptune import tones
        dev = self.operations.backup(self.port).device
        img = dev.working()
        tones.set_level(img, dev.image("original"), -6)
        dev.stage(img)
        self.port.fail_after_ops = 1                        # the connection dies after the first erase
        run = self.helper_run("apply", dev.path.name)
        result = self.wait(run)
        run.start()
        self.go.set()
        status, res, log = self.spin(result)
        self.assertEqual(status, "error")
        self.assertTrue(res["wrote"])
        self.assertTrue(dev.has_pending())
        from xsptune.workspace import Device
        history = Device(dev.path).meta["history"]
        self.assertEqual(history[-1]["result"], "interrupted")

    def test_terminal_script_reports_a_failed_authorization(self):
        """Run the real Terminal script with a fake sudo and a fake ``open``: the helper is not installed,
        so the privileged command fails, sudo's exit code is recorded and the run ends as not authorized."""
        import subprocess
        import sys
        tmp = __import__("pathlib").Path(self.tmp.name)
        fake_sudo, fake_open = tmp / "sudo", tmp / "open"
        fake_sudo.write_text('#!/bin/sh\nshift 2\nexec "$@"\n')
        fake_open.write_text('#!/bin/sh\nTERM=dumb /bin/bash "$3" > "$3.out" 2>&1 &\n')
        for f in (fake_sudo, fake_open):
            f.chmod(0o755)
        with self.mock.patch.object(self.privileged, "needs_helper", lambda: True), \
                self.mock.patch.object(self.privileged, "find_python", lambda: sys.executable), \
                self.mock.patch.object(self.privileged, "installed", lambda python: True), \
                self.mock.patch.object(self.privileged, "SUDO", str(fake_sudo)), \
                self.mock.patch.object(self.runner.DeviceRun, "OPEN", str(fake_open)), \
                self.mock.patch.object(self.runner.DeviceRun, "CLOSE_AFTER", 1), \
                self.mock.patch.object(self.privileged, "OSASCRIPT", "/usr/bin/true"):
            if sys.platform != "darwin":
                self.skipTest("the Terminal window is used on macOS")
            run = self.runner.DeviceRun("backup")
            result = self.wait(run)
            run.start()
            self.assertTrue(run.waiting_terminal)
            status, res, log = self.spin(result, 60)
        self.assertEqual(status, "not_authorized")
        self.assertEqual(self.port.log, [])


if __name__ == "__main__":
    unittest.main()
