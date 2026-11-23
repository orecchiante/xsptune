"""The USB helper: the only part of XSPtune that runs with administrator rights (macOS, and Linux without
the udev rule).

Capturing the speaker's USB loader needs root, but nothing else does. So the interface, the workspace,
the backups and the log always stay with the user's account, and only this small program is started with
``sudo`` (in Terminal on macOS) or ``pkexec``:

* It runs from a root-owned installation (``privileged.install_dir()``) with an interpreter whose files
  are root-owned (on macOS the Command Line Tools' Python), started as ``python -I -S -B``: no
  ``PYTHONPATH``, no user or site packages, no bytecode written. Before importing anything else it checks
  that every installed file is root-owned, writable by nobody else and matches ``manifest.json``.
* It loads only its own verified copy of libusb (macOS) or a root-owned system libusb (Linux).
* It never opens a file in the user's folders. It connects to a Unix socket that XSPtune created in a
  private folder, checks that the socket belongs to the user who authorised it and that the process at
  the other end runs as that user, and then serves a handful of flash commands with fixed limits:
  read (≤ 64 KiB per request), approve sectors, erase sector, write sector (exactly 4 KiB). The
  loader's :class:`CommandFilter` still applies, and sectors below the application area are refused.
* It serves one connection and exits. Hang-up and Ctrl-C are ignored once connected, so closing the
  Terminal window never stops a sector half-way; it ends when XSPtune closes the connection.

This file is also imported by the unprivileged side for the message format and the installation checks.
Standard library only, Python 3.9 syntax.
"""
from __future__ import annotations

import hashlib
import json
import os
import signal
import socket
import stat
import struct
import sys

PROTOCOL = 1
MAX_HEADER = 64 * 1024
MAX_PAYLOAD = 64 * 1024
READ_CHUNK = 64 * 1024
SECTOR = 0x1000
APP_BASE = 0x2000                 # header/boot area below this address is never written
MAX_SECTORS = 256
MANIFEST = "manifest.json"
MAX_MANIFEST = 64 * 1024
# package files copied to the protected installation (paths relative to the installation folder)
HELPER_FILES = ("xsptune/__init__.py", "xsptune/crypto.py", "xsptune/transport/__init__.py",
                "xsptune/transport/uboot.py", "xsptune/usbhelper.py")
LIBUSB_NAME = "libusb-1.0.dylib"  # macOS only: the helper's own copy


class HelperError(RuntimeError):
    """The helper's installation, interpreter or connection is not trustworthy, or a request is invalid."""


# ------------------------------------------------------------------------------------ messages
def send(sock, header: dict, payload: bytes = b"") -> None:
    """One message: two big-endian lengths, a JSON header and a binary payload."""
    head = json.dumps(header, separators=(",", ":")).encode("utf-8")
    if len(head) > MAX_HEADER or len(payload) > MAX_PAYLOAD:
        raise HelperError("message too large")
    sock.sendall(struct.pack(">II", len(head), len(payload)) + head + bytes(payload))


def _recv_exact(sock, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(min(n - len(buf), 65536))
        if not chunk:
            raise ConnectionError("the other side closed the connection")
        buf += chunk
    return bytes(buf)


def recv(sock):
    head_len, payload_len = struct.unpack(">II", _recv_exact(sock, 8))
    if head_len > MAX_HEADER or payload_len > MAX_PAYLOAD:
        raise HelperError("message too large")
    try:
        header = json.loads(_recv_exact(sock, head_len).decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise HelperError("invalid message")
    if not isinstance(header, dict):
        raise HelperError("invalid message")
    return header, _recv_exact(sock, payload_len) if payload_len else b""


def peer_uid(sock) -> int:
    """User id of the process at the other end of a connected Unix socket (kernel-provided)."""
    if sys.platform == "darwin":
        # SOL_LOCAL = 0, LOCAL_PEERCRED = 1 -> struct xucred {u_int version; uid_t uid; short n; gid_t groups[16]}
        raw = sock.getsockopt(0, 1, 76)
        return struct.unpack_from("=II", raw)[1]
    if hasattr(socket, "SO_PEERCRED"):
        raw = sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
        return struct.unpack("3i", raw)[1]
    raise HelperError("cannot identify the process at the other end of the connection")


# ------------------------------------------------------------------------------------ installation
def _check_owner_mode(path: str, st, owners) -> None:
    if st.st_uid not in owners:
        raise HelperError(f"{path}: not owned by root")
    if st.st_mode & 0o022:
        raise HelperError(f"{path}: writable by other users")


def check_protected(path: str, owner: int = 0) -> None:
    """``path`` is no symbolic link, and it and every folder above it belong to root (or ``owner``, for
    tests) and are writable by nobody else."""
    owners = {0, owner}
    path = os.path.abspath(path)
    st = os.lstat(path)
    if stat.S_ISLNK(st.st_mode):
        raise HelperError(f"{path}: symbolic link")
    _check_owner_mode(path, st, owners)
    parent = os.path.dirname(os.path.realpath(path))
    while True:
        _check_owner_mode(parent, os.stat(parent), owners)
        if parent == os.path.dirname(parent):
            return
        parent = os.path.dirname(parent)


def sha256_file(path: str, limit: int = 32 * 1024 * 1024) -> str:
    digest = hashlib.sha256()
    total = 0
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            total += len(chunk)
            if total > limit:
                raise HelperError(f"{path}: unexpectedly large")
            digest.update(chunk)
    return digest.hexdigest()


def verify_install(root: str, owner: int = 0) -> dict:
    """Check the installed helper (ownership, permissions, exact file list, SHA-256). Returns the manifest."""
    check_protected(root, owner)
    manifest_path = os.path.join(root, MANIFEST)
    check_protected(manifest_path, owner)
    with open(manifest_path, "rb") as f:
        raw = f.read(MAX_MANIFEST + 1)
    if len(raw) > MAX_MANIFEST:
        raise HelperError("manifest too large")
    try:
        manifest = json.loads(raw.decode("utf-8"))
        files = dict(manifest["files"])
    except (UnicodeDecodeError, ValueError, KeyError, TypeError):
        raise HelperError("invalid manifest")
    if manifest.get("protocol") != PROTOCOL:
        raise HelperError("the installed helper is for another XSPtune version")
    expected = set(HELPER_FILES) | ({LIBUSB_NAME} if sys.platform == "darwin" else set())
    if set(files) != expected:
        raise HelperError("unexpected file list in the manifest")
    seen = set()
    for folder, dirs, names in os.walk(root):
        for name in dirs:
            st = os.lstat(os.path.join(folder, name))
            if not stat.S_ISDIR(st.st_mode):
                raise HelperError(f"{os.path.join(folder, name)}: symbolic link")
            _check_owner_mode(os.path.join(folder, name), st, {0, owner})
        for name in names:
            full = os.path.join(folder, name)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            st = os.lstat(full)
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
                raise HelperError(f"{rel}: not a regular file")
            _check_owner_mode(full, st, {0, owner})
            if rel == MANIFEST:
                continue
            if rel not in files:
                raise HelperError(f"{rel}: unexpected file in the helper folder")
            if sha256_file(full) != files[rel]:
                raise HelperError(f"{rel}: does not match the manifest")
            seen.add(rel)
    if seen != set(files):
        raise HelperError("files missing from the helper folder")
    return manifest


def check_interpreter(owner: int = 0) -> None:
    """The running interpreter and its standard library must be as protected as the helper itself."""
    import ctypes  # noqa: F401  (load _ctypes now, so its folder is checked too)
    import _ctypes
    check_protected(os.path.realpath(sys.executable), owner)
    check_protected(os.path.dirname(os.path.realpath(os.__file__)), owner)
    if getattr(_ctypes, "__file__", None):
        check_protected(os.path.dirname(os.path.realpath(_ctypes.__file__)), owner)


# ------------------------------------------------------------------------------------ service
def _int(value, low: int, high: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or not low <= value <= high:
        raise HelperError("invalid request")
    return value


class Server:
    """Serve one client over a connected socket. ``open_loader(blob)`` returns a FlashPort-like object."""

    def __init__(self, sock, open_loader, log=None):
        self.sock = sock
        self.open_loader = open_loader
        self.log = log or (lambda text: None)
        self.port = None

    def run(self) -> None:
        send(self.sock, {"hello": PROTOCOL})
        header, blob = recv(self.sock)
        if header.get("op") != "open":
            raise HelperError("invalid request")
        try:
            self.port = self.open_loader(blob)
        except Exception as exc:  # noqa: BLE001 - the message is shown by XSPtune
            send(self.sock, {"ok": False, "kind": type(exc).__name__, "error": str(exc)})
            return
        try:
            send(self.sock, {"ok": True, "chip_key": self.port.chip_key, "flash_id": self.port.flash_id,
                             "flash_size": self.port.flash_size})
            while True:
                header, payload = recv(self.sock)
                if header.get("op") == "close":
                    send(self.sock, {"ok": True})
                    return
                try:
                    reply, data = self.handle(header, payload)
                except HelperError:
                    raise
                except Exception as exc:  # noqa: BLE001 - loader errors go back to XSPtune
                    send(self.sock, {"ok": False, "kind": type(exc).__name__, "error": str(exc)})
                    continue
                send(self.sock, reply, data)
        finally:
            self.port.close()

    def handle(self, header: dict, payload: bytes):
        op, size = header.get("op"), self.port.flash_size
        if op == "read":
            length = _int(header.get("length"), 1, READ_CHUNK)
            address = _int(header.get("address"), 0, size - length)
            return {"ok": True}, self.port.read(address, length)
        if op == "allow":
            sectors = header.get("sectors")
            if not isinstance(sectors, list) or len(sectors) > MAX_SECTORS:
                raise HelperError("invalid request")
            checked = [_int(s, APP_BASE, size - SECTOR) for s in sectors]
            if any(s % SECTOR for s in checked):
                raise HelperError("invalid request")
            self.port.allow_writes(checked)
            return {"ok": True}, b""
        if op == "erase":
            address = _int(header.get("address"), APP_BASE, size - SECTOR)
            self.port.erase_sector(address)
            return {"ok": True}, b""
        if op == "write":
            address = _int(header.get("address"), APP_BASE, size - SECTOR)
            if len(payload) != SECTOR:
                raise HelperError("invalid request")
            self.port.write_sector(address, payload)
            return {"ok": True}, b""
        if op == "reboot":
            self.port.reboot()
            return {"ok": True}, b""
        raise HelperError("invalid request")


def connect(path: str, uid: int, timeout: float = 30.0):
    """Connect to XSPtune's socket after checking that it and its folder belong to ``uid`` and are private,
    then check that the process listening runs as ``uid``."""
    cancelled = "XSPtune is no longer waiting (the request was cancelled). Nothing was done."
    folder = os.path.dirname(path)
    try:
        st = os.lstat(folder)
    except FileNotFoundError:
        raise HelperError(cancelled)
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != uid or st.st_mode & 0o077:
        raise HelperError("XSPtune's connection folder is not private")
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        raise HelperError(cancelled)
    if not stat.S_ISSOCK(st.st_mode) or st.st_uid != uid:
        raise HelperError("unexpected connection file")
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        sock.connect(path)
    except OSError:
        sock.close()
        raise HelperError(cancelled)
    if peer_uid(sock) != uid:
        sock.close()
        raise HelperError("the connection does not belong to the user who started XSPtune")
    return sock


def main(argv=None) -> int:
    import argparse
    parser = argparse.ArgumentParser(prog="xsptune-usb-helper")
    parser.add_argument("--connect", required=True)
    parser.add_argument("--uid", required=True, type=int)
    args = parser.parse_args(argv)
    say = lambda text: print("  " + text, file=sys.stderr, flush=True)  # noqa: E731
    if not hasattr(os, "geteuid") or os.geteuid() != 0:
        say("The USB helper is started by XSPtune with administrator rights; nothing to do.")
        return 2
    for name in ("SUDO_UID", "PKEXEC_UID"):
        if os.environ.get(name) not in (None, str(args.uid)):
            say("The authorising user does not match XSPtune's user.")
            return 2
    os.umask(0o077)
    os.chdir("/")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        manifest = verify_install(root)
        check_interpreter()
        sys.path.insert(0, root)
        from xsptune.transport import uboot
        libusb = os.path.join(root, LIBUSB_NAME) if sys.platform == "darwin" else None
        sock = connect(args.connect, args.uid)
    except (HelperError, OSError) as exc:
        say(f"XSPtune USB helper: {exc}")
        return 1
    for sig in (signal.SIGHUP, signal.SIGINT):
        signal.signal(sig, signal.SIG_IGN)
    say(f"XSPtune USB helper {manifest.get('version', '')} connected. Keep the cable connected; "
        "XSPtune shows the progress.")
    try:
        Server(sock, lambda blob: uboot.Loader(blob, uboot.LOADER_SHA256, libusb, privileged=True)).run()
    except (HelperError, ConnectionError, OSError) as exc:
        say(f"XSPtune USB helper stopped: {exc}")
        return 1
    finally:
        sock.close()
    say("XSPtune USB helper finished.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
