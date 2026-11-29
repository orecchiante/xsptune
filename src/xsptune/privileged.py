"""The unprivileged side of the USB helper (see :mod:`xsptune.usbhelper`): install it, start it and use it.

Flow for ``backup`` and ``apply`` on macOS (and Linux without the udev rule):

1. XSPtune (user account) opens a Unix socket in a new private folder (``HelperLink``).
2. It starts ``sudo`` — in the same terminal for the CLI, in a Terminal window for the GUI — or ``pkexec``
   (Linux GUI). The privileged command is fixed: ``/usr/bin/env -i PATH=… <protected python> -I -S -B
   <install dir>/xsptune/usbhelper.py --connect <socket> --uid <uid>``. The first time, or after an
   update, the same authorisation first installs the helper: a shell script copies the staged files into
   a root-only temporary folder, checks their SHA-256, then moves them into place.
3. The helper connects back; XSPtune checks that the peer runs as root and only then starts the operation.
   Until that moment the request can be cancelled: the socket is removed and a password typed later
   runs nothing. Once the helper is connected the operation runs to its end.
4. The operation itself (``operations.backup`` / ``apply``) runs in XSPtune with a :class:`RemotePort`,
   so every file and the log stay with the user.
"""
from __future__ import annotations

import os
import select
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from . import __version__, usbhelper
from .transport.uboot import LoaderError, Refused, libusb_candidates

INSTALL_DIRS = {"darwin": "/Library/Application Support/XSPtune/usb-helper",
                "linux": "/usr/local/lib/xsptune/usb-helper"}
PYTHONS = {"darwin": ["/Library/Developer/CommandLineTools/usr/bin/python3",
                      "/Applications/Xcode.app/Contents/Developer/usr/bin/python3"],
           "linux": ["/usr/bin/python3"]}
SAFE_PATH = "PATH=/usr/bin:/bin:/usr/sbin:/sbin"
SUDO = "/usr/bin/sudo"
OSASCRIPT = "/usr/bin/osascript"


def bring_to_front(pid: int | None = None) -> None:
    """macOS: bring this app (or ``pid``) back in front of the Terminal window that asked for the password.
    It calls NSRunningApplication through JavaScript for Automation: no Apple Events to other apps, no
    Automation or Accessibility permission. Best effort; does nothing elsewhere or on failure."""
    if sys.platform != "darwin":
        return
    script = ('ObjC.import("AppKit"); var a = $.NSRunningApplication.runningApplicationWithProcessIdentifier('
              f'{int(pid or os.getpid())}); if (a) a.activateWithOptions(2);')
    try:
        proc = subprocess.Popen([OSASCRIPT, "-l", "JavaScript", "-e", script], stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        threading.Thread(target=proc.wait, daemon=True).start()
    except OSError:
        pass


class HelperUnavailable(RuntimeError):
    """The helper cannot be installed or started (message says how to fix it)."""


def _platform() -> str:
    return "linux" if sys.platform.startswith("linux") else sys.platform


def needs_helper() -> bool:
    """True where raw USB access needs root and XSPtune is not root itself (macOS, Linux without udev)."""
    if sys.platform == "win32" or not hasattr(os, "geteuid") or os.geteuid() == 0:
        return False
    if _platform() == "linux" and os.environ.get("XSPTUNE_NO_SUDO"):
        return False                       # udev rule installed: the user can open the loader
    return _platform() in INSTALL_DIRS


def under_sudo() -> bool:
    """XSPtune itself was started with sudo: refused, it would create root-owned files in the workspace."""
    return hasattr(os, "geteuid") and os.geteuid() == 0 and bool(os.environ.get("SUDO_UID"))


def install_dir() -> Path:
    return Path(INSTALL_DIRS[_platform()])


def package_root() -> Path:
    return Path(usbhelper.__file__).resolve().parents[1]      # the folder that contains ``xsptune/``


# ------------------------------------------------------------------------------------ interpreter
def find_python(owner: int = 0, candidates: list[str] | None = None) -> str:
    """A Python ≥ 3.9 whose binary and standard library are root-owned and writable by nobody else."""
    problems = []
    for candidate in candidates if candidates is not None else PYTHONS.get(_platform(), []):
        if not os.path.exists(candidate):
            continue
        real = os.path.realpath(candidate)
        try:
            usbhelper.check_protected(real, owner)
            out = subprocess.run([real, "-I", "-S", "-B", "-c",
                                  "import os,sys;print(os.path.dirname(os.path.realpath(os.__file__)));"
                                  "print('%d %d' % sys.version_info[:2])"],
                                 capture_output=True, text=True, timeout=30, env={}, stdin=subprocess.DEVNULL)
            stdlib, version = out.stdout.splitlines()[:2]
            if tuple(map(int, version.split())) < (3, 9):
                raise usbhelper.HelperError("Python older than 3.9")
            usbhelper.check_protected(stdlib, owner)
            return real
        except (usbhelper.HelperError, OSError, ValueError, subprocess.SubprocessError) as exc:
            problems.append(f"{candidate}: {exc}")
    hint = ("Install Apple's Command Line Tools (run `xcode-select --install`); their Python is protected by "
            "the system." if sys.platform == "darwin" else "Install python3 from your distribution's packages.")
    raise HelperUnavailable("No system-protected Python found for the USB helper. " + hint +
                            (" (" + "; ".join(problems) + ")" if problems else ""))


# ------------------------------------------------------------------------------------ libusb (macOS)
def find_libusb(explicit: str | None = None) -> str:
    """A libusb dylib to copy into the helper; it may only depend on system libraries."""
    for candidate in libusb_candidates(explicit):
        if candidate and os.path.isabs(candidate) and os.path.isfile(candidate):
            real = os.path.realpath(candidate)
            check_dylib_dependencies(real)
            return real
    raise HelperUnavailable("libusb was not found. Install it with `brew install libusb`.")


def check_dylib_dependencies(path: str) -> None:
    try:
        own = subprocess.run(["/usr/bin/otool", "-D", path], capture_output=True, text=True, timeout=30,
                             check=True).stdout.splitlines()[1:]
        deps = subprocess.run(["/usr/bin/otool", "-L", path], capture_output=True, text=True, timeout=30,
                              check=True).stdout.splitlines()[1:]
    except (OSError, subprocess.SubprocessError) as exc:
        raise HelperUnavailable(f"cannot inspect {path} (otool from the Command Line Tools is needed): {exc}")
    own_ids = {line.strip() for line in own}
    for line in deps:
        name = line.strip().split(" (")[0]
        if name in own_ids:
            continue
        if not name.startswith(("/usr/lib/", "/System/Library/")):
            raise HelperUnavailable(f"{path} depends on {name}, outside the system folders; refusing to use it")


# ------------------------------------------------------------------------------------ installation
def stage(dest: Path, python: str, libusb: str | None = None) -> dict:
    """Copy the helper files to ``dest`` (a private folder) and write their manifest. Returns the manifest."""
    src = package_root()
    files = {}
    for rel in usbhelper.HELPER_FILES:
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src / rel, target)
        files[rel] = usbhelper.sha256_file(str(target))
    if sys.platform == "darwin":
        shutil.copyfile(libusb or find_libusb(), dest / usbhelper.LIBUSB_NAME)
        files[usbhelper.LIBUSB_NAME] = usbhelper.sha256_file(str(dest / usbhelper.LIBUSB_NAME))
    manifest = {"protocol": usbhelper.PROTOCOL, "version": __version__, "python": python, "files": files}
    import json
    (dest / usbhelper.MANIFEST).write_text(json.dumps(manifest, indent=1, sort_keys=True), encoding="utf-8")
    manifest["manifest_sha256"] = usbhelper.sha256_file(str(dest / usbhelper.MANIFEST))
    return manifest


def install_script(staging: Path, manifest: dict, target: Path, owner: str = "root", group: str | None = None,
                   guard: Path | None = None) -> str:
    """Shell commands (run as root) that install the staged helper into ``target``.

    The files are copied into a root-only temporary folder next to ``target`` (mode 600, so nothing is
    readable while unverified), checked against the SHA-256 values written into this script, made
    read-only for everyone else and only then moved into place. Nothing is executed from the staging folder.
    ``guard``: if that path (XSPtune's socket) is gone, the request was cancelled and nothing is installed.
    """
    q = shlex.quote
    group = group or ("wheel" if sys.platform == "darwin" else "root")
    sums = dict(manifest["files"])
    sums[usbhelper.MANIFEST] = manifest["manifest_sha256"]
    check = "/usr/bin/shasum -a 256 -c -s" if sys.platform == "darwin" else "sha256sum -c --quiet"
    lines = ["set -eu", "umask 077", "export " + SAFE_PATH]
    if guard:
        lines.append(f"[ -S {q(str(guard))} ] || {{ echo 'Cancelled in XSPtune. Nothing was done.'; exit 130; }}")
    lines += [f"D={q(str(target))}", 'P=$(dirname "$D")',
              '[ ! -L "$P" ] && [ ! -L "$D" ] || { echo "unexpected link at $P"; exit 1; }',
              'mkdir -p "$P"', f'chown {q(owner)}:{q(group)} "$P"', 'chmod 755 "$P"',
              'T=$(mktemp -d "$P/.install.XXXXXX")', "trap 'rm -rf \"$T\"' EXIT",
              'mkdir -p "$T/xsptune/transport"']
    for rel in sums:
        lines.append(f'cp -- {q(str(staging / rel))} "$T/{rel}"')
    lines.append(f'(cd "$T" && {check} <<\'SUMS\'')
    lines += [f"{digest}  {rel}" for rel, digest in sums.items()]
    lines += ["SUMS", ")",
              f'chown -R {q(owner)}:{q(group)} "$T"', 'find "$T" -type d -exec chmod 755 {} +',
              'find "$T" -type f -exec chmod 644 {} +', 'chmod 755 "$T"',
              'if [ -e "$D" ]; then rm -rf "$D.old"; mv "$D" "$D.old"; fi',
              'mv "$T" "$D"', "trap - EXIT", 'rm -rf "$D.old"']
    return "\n".join(lines) + "\n"


def installed(python: str, owner: int = 0, target: Path | None = None) -> bool:
    """The installed helper is intact and matches this XSPtune's helper files and interpreter."""
    target = target or install_dir()
    try:
        manifest = usbhelper.verify_install(str(target), owner)
    except (usbhelper.HelperError, OSError):
        return False
    src = package_root()
    return manifest.get("python") == python and all(
        manifest["files"].get(rel) == usbhelper.sha256_file(str(src / rel)) for rel in usbhelper.HELPER_FILES)


# ------------------------------------------------------------------------------------ connection
class HelperLink:
    """A private socket the helper connects to, with cancel/connect coordination.

    ``state`` is ``waiting`` → ``connected`` or ``cancelled``; ``cancel()`` only succeeds while waiting,
    under the same lock that ``accept()`` takes before accepting the helper, so the two never overlap.
    """

    def __init__(self, peer_uid: int = 0):
        self.peer_uid = peer_uid
        self.dir = Path(tempfile.mkdtemp(prefix="xsptune-usb-"))       # 0700
        self.path = self.dir / "s"
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.bind(str(self.path))
        os.chmod(self.path, 0o600)
        self.server.listen(1)
        self.lock = threading.Lock()
        self.state = "waiting"
        self.rejected: list[str] = []

    def accept(self, timeout: float = 600.0, alive=lambda: True):
        """Wait for the helper. Returns the connection, or None if cancelled, timed out, or ``alive()`` turned
        false (the authorisation ended without the helper connecting)."""
        import time
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self.lock:
                if self.state != "waiting":
                    return None
                ready = select.select([self.server], [], [], 0.2)[0]
                if ready:
                    conn, _addr = self.server.accept()
                    if usbhelper.peer_uid(conn) != self.peer_uid:
                        self.rejected.append("a process that is not the USB helper tried to connect")
                        conn.close()
                        continue
                    self.state = "connected"
                    self._close_server()
                    return conn
            if not alive():
                break
        with self.lock:
            if self.state == "waiting":
                self.state = "ended"
                self._close_server()
        return None

    def cancel(self) -> bool:
        with self.lock:
            if self.state != "waiting":
                return False
            self.state = "cancelled"
            self._close_server()
            return True

    def _close_server(self) -> None:
        try:
            self.server.close()
        finally:
            self.path.unlink(missing_ok=True)

    def close(self) -> None:
        with self.lock:
            if self.state == "waiting":
                self.state = "ended"
            self._close_server()
        shutil.rmtree(self.dir, ignore_errors=True)


class RemotePort:
    """FlashPort backed by the helper. Errors from the loader come back as :class:`LoaderError`."""

    def __init__(self, sock, loader_blob: bytes, on_close=None):
        self.sock = sock
        self.on_close = on_close
        sock.settimeout(120)
        header, _ = usbhelper.recv(sock)
        if header.get("hello") != usbhelper.PROTOCOL:
            raise LoaderError("the USB helper speaks another protocol version; reinstall XSPtune's helper")
        if len(loader_blob) > usbhelper.MAX_PAYLOAD:
            raise LoaderError("br28loader.bin is too large")
        info = self._call({"op": "open"}, loader_blob)[0]
        self.chip_key, self.flash_id, self.flash_size = info["chip_key"], info["flash_id"], info["flash_size"]

    def _call(self, header: dict, payload: bytes = b""):
        usbhelper.send(self.sock, header, payload)
        reply, data = usbhelper.recv(self.sock)
        if not reply.get("ok"):
            error = reply.get("error") or "the USB helper reported an error"
            raise (Refused if reply.get("kind") == "Refused" else LoaderError)(error)
        return reply, data

    def read(self, address: int, length: int, progress=None) -> bytes:
        out = bytearray()
        while len(out) < length:
            n = min(usbhelper.READ_CHUNK, length - len(out))
            data = self._call({"op": "read", "address": address + len(out), "length": n})[1]
            if len(data) != n:
                raise LoaderError("short read from the USB helper")
            out += data
            if progress:
                progress(len(out), length)
        return bytes(out)

    def allow_writes(self, sectors) -> None:
        self._call({"op": "allow", "sectors": sorted(int(s) for s in sectors)})

    def erase_sector(self, address: int) -> None:
        self._call({"op": "erase", "address": address})

    def write_sector(self, address: int, data: bytes) -> None:
        self._call({"op": "write", "address": address}, data)

    def reboot(self) -> None:
        self._call({"op": "reboot"})

    def close(self) -> None:
        try:
            usbhelper.send(self.sock, {"op": "close"})
            usbhelper.recv(self.sock)
        except (OSError, ConnectionError, usbhelper.HelperError):
            pass
        finally:
            self.sock.close()
            if self.on_close:
                self.on_close()


# ------------------------------------------------------------------------------------ commands
class Launch:
    """Everything needed to start the helper for one operation: the link, the root command and,
    if the helper must be (re)installed first, the staged files."""

    def __init__(self, libusb: str | None = None):
        if not needs_helper():
            raise HelperUnavailable("the USB helper is not used on this system")
        self.python = find_python()
        self.link = HelperLink(peer_uid=0)
        try:
            self.install = not installed(self.python)
            script = ""
            if self.install:
                staging = self.link.dir / "stage"
                staging.mkdir(mode=0o700)
                manifest = stage(staging, self.python, find_libusb(libusb) if sys.platform == "darwin" else None)
                script = install_script(staging, manifest, install_dir(), guard=self.link.path)
            helper = [self.python, "-I", "-S", "-B", str(install_dir() / "xsptune" / "usbhelper.py"),
                      "--connect", str(self.link.path), "--uid", str(os.getuid())]
            run = " ".join(["exec", "/usr/bin/env", "-i", SAFE_PATH, *map(shlex.quote, helper)])
            self.root_command = ["/bin/sh", "-c", script + run]
        except BaseException:
            self.link.close()
            raise

    def sudo_command(self, prompt: str, interactive: bool = True) -> list[str]:
        return [SUDO, *([] if interactive else ["-n"]), "-p", prompt, *self.root_command]

    def terminal_script(self, intro: list[str], prompt: str, done: str, exit_file: Path,
                        countdown: list[str] = ()) -> str:
        """The script the macOS Terminal window runs: explain, run sudo, record its exit code (as the user).

        With ``countdown`` (one text per second, e.g. "closes in 5 s…" … "1 s…"), the window then closes
        itself: a detached ``osascript`` asks Terminal to close the window showing this script's terminal.
        A script controlling its own app needs no Automation permission. Nothing runs as root here."""
        q = shlex.quote
        lines = ["#!/bin/bash", "clear", "own_tty=$(tty 2>/dev/null) || own_tty=", "printf '\\n'"]
        lines += [f"printf '  %s\\n' {q(text)}" for text in intro]
        lines += ["printf '\\n'", " ".join(map(q, self.sudo_command(prompt))), "code=$?",
                  f"echo $code > {q(str(exit_file))}", f"printf '\\n  %s\\n\\n' {q(done)}"]
        if countdown:
            for text in countdown:
                lines.append(f"printf '\\r  %s ' {q(text)}; sleep 1")
            close = ["on run argv", "delay 0.5", "tell application \"Terminal\"",
                     "repeat with w in windows", "try",
                     "if tty of tab 1 of w is (item 1 of argv) then", "close w", "exit repeat", "end if",
                     "end try", "end repeat", "end tell", "end run"]
            args = " ".join(f"-e {q(line)}" for line in close)
            lines += ["printf '\\n'",
                      f'case "$own_tty" in /dev/*) nohup {q(OSASCRIPT)} {args} "$own_tty" '
                      ">/dev/null 2>&1 </dev/null & ;; esac", "exit 0"]
        return "\n".join(lines) + "\n"


def connect_cli(loader_blob: bytes, libusb: str | None, say, prompt: str, intro: str, install_note: str,
                failed: str) -> RemotePort:
    """CLI: run sudo in this terminal, wait for the helper and return a connected :class:`RemotePort`."""
    launch = Launch(libusb)
    say(intro)
    if launch.install:
        say(install_note.format(path=install_dir()))
    proc = subprocess.Popen(launch.sudo_command(prompt, interactive=sys.stdin.isatty()))
    result = {}

    def wait():
        result["conn"] = launch.link.accept(timeout=600, alive=lambda: proc.poll() is None)
    waiter = threading.Thread(target=wait, daemon=True)
    waiter.start()
    try:
        while waiter.is_alive():
            waiter.join(0.2)
    except KeyboardInterrupt:
        launch.link.cancel()
        waiter.join()
        proc.wait()
        launch.link.close()
        raise
    conn = result.get("conn")
    if conn is None:
        proc.wait()
        launch.link.close()
        raise RuntimeError(failed)

    def finish():
        try:
            proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            pass
        launch.link.close()
    try:
        return RemotePort(conn, loader_blob, on_close=finish)
    except BaseException:
        conn.close()
        finish()
        raise
