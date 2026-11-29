"""Run a backup or a write from the GUI, asking for administrator rights only for the USB helper.

The operation itself (``operations.backup`` / ``operations.apply``) runs inside the GUI process, in a
worker thread, with the user's account: the workspace, the backups and the log never belong to root.
Where raw USB needs root, only :mod:`xsptune.usbhelper` is started with administrator rights:

* macOS: a Terminal window runs ``sudo`` (the password goes straight to the system; XSPtune never sees
  it). ``osascript … with administrator privileges`` is not used: its helper runs outside the user's
  session, where macOS refuses to let libusb capture the device (``LIBUSB_ERROR_OTHER``). The Terminal
  script records sudo's exit code in XSPtune's private folder, so a refused or abandoned password ends
  the wait. XSPtune comes back to the front once the helper connects and again at the end; the Terminal
  window counts down a few seconds after sudo returns and then closes itself;
* Linux: ``pkexec`` (polkit), unless ``XSPTUNE_NO_SUDO`` is set (udev rule installed);
* Windows, Linux with the udev rule, or already root: the loader is opened directly.

Cancelling is possible only until the helper connects (see :class:`xsptune.privileged.HelperLink`): a
password typed afterwards runs nothing. Once connected, the operation runs to its end and the result
shown is the operation's real result; a write that stopped half-way is reported as such, never as a
cancellation without changes.
"""
from __future__ import annotations

import subprocess
import sys
import traceback

from PySide6.QtCore import QObject, QProcess, Signal

from .. import loaderblob, operations, privileged
from ..i18n import _
from ..workspace import Device, home
from . import tasks


def needs_elevation() -> bool:
    return privileged.needs_helper()


class DeviceRun(QObject):
    """One backup or write. Signals: ``progress(dict)`` (operation events), ``connected()`` (the speaker
    is open; from now on the run cannot be cancelled) and ``finished(status, result, log)``.

    ``status``: ``ok``; ``cancelled`` (before the helper connected: nothing was read or written);
    ``not_authorized`` (the password prompt ended without the helper connecting: nothing was done);
    ``error`` (``result["message"]``; ``result["wrote"]`` is True if a sector erase had started).
    """
    progress = Signal(dict)
    connected = Signal()
    finished = Signal(str, dict, str)
    OPEN = "/usr/bin/open"                               # replaced in tests
    CLOSE_AFTER = 5             # seconds the Terminal window stays readable before closing itself

    def __init__(self, kind: str, device: str | None = None, parent=None):
        super().__init__(parent)
        self.kind, self.device = kind, device
        self.state = "idle"                              # idle → waiting → running → done
        self.waiting_terminal = False
        self.launch: privileged.Launch | None = None
        self.proc: subprocess.Popen | None = None
        self.exit_file = None
        self.wrote = False
        self.lines: list[str] = []

    def note(self, text: str) -> None:
        self.lines.append(text)

    # -------------------------------------------------------------------------------------- start
    def start(self) -> None:
        try:
            if privileged.needs_helper():
                self.launch = privileged.Launch()
                if self.launch.install:
                    self.note(_("Installing XSPtune's USB helper in {path}.").format(path=privileged.install_dir()))
                self._start_helper()
        except (privileged.HelperUnavailable, OSError) as exc:
            self._end("error", {"message": str(exc)})
            return
        self.state = "waiting"
        tasks.run_async(self._work, self._done, self._failed)

    def _start_helper(self) -> None:
        launch = self.launch
        if sys.platform == "darwin":
            self.exit_file = launch.link.dir / "exit_code"
            script = launch.link.dir / "xsptune.command"
            script.write_text(launch.terminal_script(
                [_("XSPtune needs administrator rights to communicate with the speaker over USB."),
                 _("Only its small USB helper runs with them; your files stay with your account."),
                 _("Type your Mac password here (nothing is shown while you type). XSPtune never sees it.")],
                _("Password:") + " ", _("Done. You can go back to XSPtune."),
                self.exit_file,
                [_("This window closes in {n} s…").format(n=n) for n in range(self.CLOSE_AFTER, 0, -1)]),
                encoding="utf-8")
            script.chmod(0o700)
            self.waiting_terminal = True
            if QProcess.execute(self.OPEN, ["-a", "Terminal", str(script)]) != 0:
                launch.link.close()
                raise OSError(_("Could not open the Terminal app."))
        else:
            from shutil import which
            pkexec = which("pkexec")
            if not pkexec:
                launch.link.close()
                raise OSError(_("pkexec was not found. Install polkit, or set up the udev rule described in "
                                "docs/platforms.md and start XSPtune with XSPTUNE_NO_SUDO=1."))
            self.proc = subprocess.Popen([pkexec, *launch.root_command], stdin=subprocess.DEVNULL)

    def _alive(self) -> bool:
        if self.exit_file is not None:
            return not self.exit_file.exists()
        return self.proc is None or self.proc.poll() is None

    def cancellable(self) -> bool:
        return self.state == "waiting" and self.launch is not None

    def cancel(self) -> bool:
        """Withdraw the request while the password is still being asked for. Returns False (and changes
        nothing) once the helper has connected: an operation that started is never interrupted."""
        if self.launch is None or self.state != "waiting":
            return False
        return self.launch.link.cancel()

    # -------------------------------------------------------------------------------------- work
    def _work(self) -> tuple[str, dict]:
        blob = loaderblob.get(home())
        if self.launch:
            conn = self.launch.link.accept(timeout=900, alive=self._alive)
            if conn is None:
                return ("cancelled" if self.launch.link.state == "cancelled" else "not_authorized"), {}
            self.note(_("USB helper connected."))
            port = privileged.RemotePort(conn, blob, on_close=self._helper_closed)
        else:
            from ..transport.uboot import Loader
            port = Loader(blob, loaderblob.SHA256)
        self.state = "running"
        self._front()
        self.connected.emit()
        try:
            return "ok", self._operate(port)
        finally:
            port.close()

    def _operate(self, port) -> dict:
        def progress(ev):
            if ev.get("stage") == "erase":
                self.wrote = True
            self.progress.emit(ev)
        if self.kind == "backup":
            r = operations.backup(port, progress)
            self.note(_("Backup saved: {path}").format(path=r.path))
            return {"first": r.first, "problems": r.problems, "accepted": r.accepted, "path": str(r.path)}
        dev = Device.select(self.device)
        r = operations.apply(dev, port, progress, "gui")
        self.note(_("{n} sector(s) written and verified, {m} already up to date.").format(
            n=len(r.written), m=len(r.skipped)))
        return {"written": len(r.written), "skipped": len(r.skipped)}

    def _helper_closed(self) -> None:
        if self.proc is not None:
            try:
                self.proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                pass
        if self.launch:
            self.launch.link.close()

    # -------------------------------------------------------------------------------------- end
    def _done(self, outcome) -> None:
        status, result = outcome
        if status != "ok" and self.launch:
            self.launch.link.close()
        self._end(status, result)

    def _failed(self, exc) -> None:
        if self.launch:
            self.launch.link.close()
        if isinstance(exc, operations.OperationError):
            from ..cli.common import explain
            message = explain(exc)
        else:
            message = str(exc) or type(exc).__name__
        self.note("".join(traceback.format_exception_only(type(exc), exc)).strip())
        self._end("error", {"message": message, "code": getattr(exc, "code", "exception"), "wrote": self.wrote})

    def _front(self) -> None:
        """Bring XSPtune back in front of the Terminal window (macOS), where the progress is shown."""
        if self.waiting_terminal:
            privileged.bring_to_front()

    def _end(self, status: str, result: dict) -> None:
        self.state = "done"
        self._front()
        if self.launch:
            self.lines += self.launch.link.rejected
        self.finished.emit(status, result, "\n".join(self.lines))
