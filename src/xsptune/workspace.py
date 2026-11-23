"""Per-device working directory.

    $XSPTUNE_HOME (default ~/.xsptune)/
      br28loader.bin                  cached loader (verified)
      <flash_id>-<chip_key>/
        device.json                   identity, backups, history
        original.bin                  first full backup: the factory reference, never overwritten
        current.bin                   last known raw contents of the flash
        pending.bin                   staged changes (raw), created by edit commands
        backups/<timestamp>.bin       every full backup (also the ones not accepted as current.bin)
      .lock                           held while a backup, a write or an edit uses the workspace

Images are raw flash dumps. They contain per-device data (pairings, MAC, calibration) and vendor
firmware: keep them private and never commit or publish them.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from .image import FlashImage


def home() -> Path:
    if os.environ.get("XSPTUNE_HOME"):
        return Path(os.environ["XSPTUNE_HOME"])
    return Path.home() / ".xsptune"


def private_dir(path: Path) -> None:
    """Create a private directory or tighten permissions on an existing workspace."""
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or (hasattr(os, "getuid") and info.st_uid != os.getuid()):
        raise RuntimeError(f"Not a private workspace directory: {path}")
    if os.name != "nt" and info.st_mode & 0o077:
        path.chmod(0o700)


def _private_file(path: Path) -> None:
    """Check a legacy workspace file before using it and restrict its permissions."""
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or path.is_symlink() or (
            hasattr(os, "getuid") and info.st_uid != os.getuid()
        ):
            raise RuntimeError(f"Not a private workspace file: {path}")
        if os.name != "nt" and info.st_mode & 0o077:
            os.fchmod(fd, 0o600)
    finally:
        os.close(fd)


def private_write(path: Path, data: bytes) -> None:
    """Atomically replace a workspace file with a new owner-only file (mode 600, fsynced, then renamed).
    An existing symbolic link or foreign file at ``path`` is refused, never followed."""
    private_dir(path.parent)
    if path.exists() or path.is_symlink():
        _private_file(path)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp = Path(name)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)
        _sync_dir(path.parent)
    finally:
        tmp.unlink(missing_ok=True)


def _sync_dir(path: Path) -> None:
    if os.name == "nt":
        return
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def read_private(path: Path, limit: int = 2 * 1024 * 1024) -> bytes:
    """Read a workspace file after checking it (regular, owned by this user, no link), bounded in size."""
    _private_file(path)
    with open(path, "rb") as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise RuntimeError(f"Unexpectedly large workspace file: {path}")
    return data


class Busy(RuntimeError):
    """Another XSPtune process (or window) is using the speaker or this workspace."""


_held: dict[str, list] = {}
_held_guard = threading.Lock()


@contextmanager
def lock():
    """Exclusive lock on the workspace home, held by backup, apply, adopt-original and every edit.

    Non-blocking: a second XSPtune process gets :class:`Busy` instead of waiting. Re-entrant within one
    process (an operation may stage or commit while holding it)."""
    root = home()
    private_dir(root)
    key = str(root / ".lock")
    with _held_guard:
        entry = _held.get(key)
        if entry is None:
            fd = os.open(key, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
            try:
                _try_lock(fd)
            except OSError:
                os.close(fd)
                raise Busy("Another XSPtune window or command is using the speaker or its workspace. "
                           "Wait for it to finish and try again.") from None
            entry = _held[key] = [fd, 0, threading.get_ident()]
        elif entry[2] != threading.get_ident():
            raise Busy("Another XSPtune operation is using the speaker or its workspace. Wait for it to finish.")
        entry[1] += 1
    try:
        yield
    finally:
        with _held_guard:
            entry[1] -= 1
            if entry[1] == 0:
                del _held[key]
                _unlock(entry[0])
                os.close(entry[0])


def _try_lock(fd: int) -> None:
    if os.name == "nt":
        import msvcrt
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock(fd: int) -> None:
    if os.name == "nt":
        import msvcrt
        os.lseek(fd, 0, 0)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fcntl.flock(fd, fcntl.LOCK_UN)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Device:
    def __init__(self, path: Path):
        private_dir(home())
        private_dir(path)
        for name in ("device.json", "original.bin", "current.bin", "pending.bin"):
            file = path / name
            if file.exists() or file.is_symlink():
                _private_file(file)
        backups = path / "backups"
        if backups.exists() or backups.is_symlink():
            private_dir(backups)
            for file in backups.glob("*.bin"):
                _private_file(file)
        self.path = path
        self.meta = json.loads(read_private(path / "device.json").decode("utf-8"))

    @property
    def chip_key(self) -> int:
        return int(self.meta["chip_key"], 16)

    @staticmethod
    def dirname(flash_id: int, chip_key: int) -> str:
        return f"{flash_id:06x}-{chip_key:04x}"

    @classmethod
    def open_or_create(cls, flash_id: int, chip_key: int, flash_size: int) -> "Device":
        private_dir(home())
        path = home() / cls.dirname(flash_id, chip_key)
        if not (path / "device.json").exists():
            meta = {"flash_id": f"{flash_id:06x}", "chip_key": f"{chip_key:04x}", "flash_size": flash_size,
                    "created": time.strftime("%Y-%m-%dT%H:%M:%S"), "backups": [], "history": []}
            private_write(path / "device.json", json.dumps(meta, indent=2).encode("utf-8"))
        return cls(path)

    @classmethod
    def select(cls, name: str | None = None) -> "Device":
        root = home()
        found = sorted(p for p in root.glob("*-*") if (p / "device.json").exists()) if root.exists() else []
        if name:
            found = [p for p in found if p.name == name]
        if not found:
            raise RuntimeError("no device workspace yet: run `xsptune backup` first")
        if len(found) > 1:
            raise RuntimeError(f"several devices: {[p.name for p in found]}; choose one with --device")
        return cls(found[0])

    def save_meta(self) -> None:
        self._write("device.json", json.dumps(self.meta, indent=2).encode("utf-8"))

    def _write(self, name: str, data: bytes) -> Path:
        p = self.path / name
        private_write(p, data)
        return p

    def add_backup(self, raw: bytes, accept: bool = True, note: str = "") -> Path:
        """Keep a full backup. Only an accepted one (complete, stable and with valid checksums) becomes
        ``original.bin`` (if there is none yet) and ``current.bin``."""
        stamp = time.strftime("%Y%m%d-%H%M%S")
        p = self._write(f"backups/{stamp}-{uuid4().hex[:12]}{'' if accept else '-rejected'}.bin", raw)
        if accept:
            if not (self.path / "original.bin").exists():
                self._write("original.bin", raw)
            self._write("current.bin", raw)
        entry = {"file": p.name, "sha256": sha256(raw), "accepted": accept}
        if note:
            entry["note"] = note
        self.meta["backups"].append(entry)
        self.save_meta()
        return p

    def raw(self, which: str) -> bytes:
        p = self.path / f"{which}.bin"
        if not p.exists():
            raise RuntimeError(f"{which}.bin not found in {self.path}")
        return read_private(p)

    def image(self, which: str) -> FlashImage:
        return FlashImage(self.raw(which), self.chip_key)

    def has_pending(self) -> bool:
        return (self.path / "pending.bin").exists()

    def working(self) -> FlashImage:
        """The image edits apply to: pending if it exists, otherwise current."""
        return self.image("pending" if self.has_pending() else "current")

    def stage(self, img: FlashImage) -> None:
        raw = img.to_raw()
        with lock():
            if raw == self.raw("current"):
                self._discard()
            else:
                self._write("pending.bin", raw)

    def discard(self) -> None:
        with lock():
            self._discard()

    def _discard(self) -> None:
        (self.path / "pending.bin").unlink(missing_ok=True)

    def commit(self, written: dict[int, bytes], base: bytes) -> bytes:
        """Record verified sectors: ``current.bin`` becomes ``base`` (the current.bin read when the operation
        started) with ``written`` applied. The staged changes are dropped once all of them are on the speaker.
        Returns the new current image."""
        cur = bytearray(base)
        for addr, data in written.items():
            cur[addr:addr + len(data)] = data
        new = bytes(cur)
        self._write("current.bin", new)
        if self.has_pending() and self.raw("pending") == new:
            self._discard()
        return new

    def log(self, entry: dict) -> None:
        self.meta.setdefault("history", []).append({"time": time.strftime("%Y-%m-%dT%H:%M:%S"), **entry})
        self.save_meta()
