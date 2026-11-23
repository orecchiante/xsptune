"""Maintenance mode: the BR28 USB loader (``BR28 / UBOOT1.00``, VID:PID 4c4a:3442).

The ROM bootloader is a USB mass-storage device that accepts vendor SCSI commands over Bulk-Only
Transport. xsptune uploads JieLi's ``br28loader.bin`` into RAM (never into flash), runs it and then
talks to it to read and write the SPI flash directly. Protocol: kagaimiq/jl-uboot-tool (MIT).

Operating-system notes (libusb via ctypes, no extra Python packages):
* macOS: the system mass-storage driver owns the interface; libusb must "capture" the device, which
  requires root. Only the USB helper (``usbhelper``) runs as root; it loads its own verified libusb copy.
* Linux: same with the usb-storage driver; run as root or install the udev rule from docs/.
* Windows: install the WinUSB driver for 4c4a:3442 (e.g. with Zadig). Experimental.

Safety: every command goes through :class:`CommandFilter`. Flash erase/write are refused unless the
caller explicitly allows a set of 4 KiB sectors; chip erase, block erase, flash-command changes and
chip-key writes are always refused.
"""
from __future__ import annotations

# Also runs inside the privileged USB helper: standard library only, Python 3.9 syntax.
import ctypes
import ctypes.util
import glob
import hashlib
import os
import stat
import struct
import sys
import time

from ..crypto import crc16, crc_cipher

VID, PID = 0x4C4A, 0x3442
LOADER_ADDR, LOADER_ARG, LOADER_BLOCK = 0x120000, 0x0001, 512
IO_CHUNK, SECTOR = 512, 0x1000

WRITE_MEMORY, JUMP_TO_MEMORY = 0xFB06, 0xFB08
ERASE_SECTOR, WRITE_FLASH, READ_FLASH = 0xFB01, 0xFB04, 0xFD05
READ_KEY, ONLINE_DEVICE, RUN_APP, USB_BUFFER_SIZE = 0xFC09, 0xFC0A, 0xFC0C, 0xFC14
ALWAYS_REFUSED = {0xFB00: "erase block", 0xFB02: "erase chip", 0xFC0D: "set flash commands",
                  0xFC12: "write chip key", 0xFB31: "write memory (RxGp)"}
LOADER_SIZE = 23552                              # br28loader.bin (see loaderblob)
LOADER_SHA256 = "ab1b77eb73385aaa78ab769253b2af7ef63d0ade46f391bd7424cc598a40267c"
READ_ONLY = {JUMP_TO_MEMORY, READ_FLASH, READ_KEY, ONLINE_DEVICE, RUN_APP, USB_BUFFER_SIZE}


class LoaderError(RuntimeError):
    pass


class Refused(LoaderError):
    pass


class CommandFilter:
    """Last check before any CDB leaves the computer."""

    def __init__(self):
        self.ram_window: tuple[int, int] | None = None
        self.writable: frozenset[int] = frozenset()

    def check(self, cdb: bytes, out_len: int) -> None:
        if cdb[0] == 0x12 and len(cdb) == 6:            # SCSI INQUIRY
            return
        cmd = int.from_bytes(cdb[:2], "big")
        addr = int.from_bytes(cdb[2:6], "big")
        size = int.from_bytes(cdb[6:8], "big")
        if cmd in ALWAYS_REFUSED:
            raise Refused(f"refused: {ALWAYS_REFUSED[cmd]}")
        if cmd in READ_ONLY:
            return
        if cmd == WRITE_MEMORY:
            w = self.ram_window
            if not w or not (w[0] <= addr and addr + size <= w[1]) or size != out_len:
                raise Refused(f"refused: RAM write outside the loader image ({addr:#x}+{size})")
            return
        if cmd == ERASE_SECTOR:
            if addr % SECTOR or addr not in self.writable:
                raise Refused(f"refused: erase of sector {addr:#x} not in the approved plan")
            return
        if cmd == WRITE_FLASH:
            sec = addr & ~(SECTOR - 1)
            if sec not in self.writable or addr + size > sec + SECTOR or size != out_len:
                raise Refused(f"refused: flash write at {addr:#x} not in the approved plan")
            return
        raise Refused(f"refused: unknown command {cmd:#06x}")


def _root_owned(path: str) -> bool:
    """A regular file (after resolving links) owned by root and writable by nobody else."""
    try:
        st = os.stat(path)
    except OSError:
        return False
    return stat.S_ISREG(st.st_mode) and st.st_uid == 0 and not st.st_mode & 0o022


def _system_libusb() -> list:
    """libusb from root-owned system folders (Linux), for the privileged helper."""
    found = []
    for pattern in ("/usr/lib/*-linux-gnu/libusb-1.0.so.0", "/lib/*-linux-gnu/libusb-1.0.so.0",
                    "/usr/lib64/libusb-1.0.so.0", "/usr/lib/libusb-1.0.so.0", "/lib64/libusb-1.0.so.0"):
        found += sorted(glob.glob(pattern))
    return [p for p in found if _root_owned(p)]


def libusb_candidates(path: str | None = None) -> list:
    """Where an unprivileged XSPtune looks for libusb. Root never searches home folders: the helper
    loads only its own verified copy (macOS) or a root-owned system library (Linux)."""
    if path:
        return [path]
    candidates = []
    if sys.platform == "darwin":
        candidates += ["/opt/homebrew/lib/libusb-1.0.dylib", "/usr/local/lib/libusb-1.0.dylib"]
        if hasattr(os, "geteuid") and os.geteuid() != 0:
            candidates.append(os.path.expanduser("~/.homebrew/lib/libusb-1.0.dylib"))
    elif sys.platform == "win32":
        candidates.append("libusb-1.0.dll")
    else:
        candidates += ["libusb-1.0.so.0", "libusb-1.0.so"]
    found = ctypes.util.find_library("usb-1.0")
    if found:
        candidates.append(found)
    return candidates


def _load_libusb(path: str | None = None, privileged: bool = False):
    if privileged:
        # root: only an absolute, root-owned library chosen by the helper; no search, no user paths
        if path:
            candidates = [path] if os.path.isabs(path) and _root_owned(path) else []
        else:
            candidates = _system_libusb() if sys.platform.startswith("linux") else []
    else:
        candidates = libusb_candidates(path)
    for c in candidates:
        try:
            lib = ctypes.CDLL(c)
            break
        except OSError:
            continue
    else:
        raise LoaderError("libusb-1.0 not found (macOS: brew install libusb; Linux: install libusb-1.0-0)")
    vp, i, u = ctypes.c_void_p, ctypes.c_int, ctypes.c_uint
    lib.libusb_init.argtypes = [ctypes.POINTER(vp)]
    lib.libusb_exit.argtypes = [vp]
    lib.libusb_open_device_with_vid_pid.restype = vp
    lib.libusb_open_device_with_vid_pid.argtypes = [vp, ctypes.c_uint16, ctypes.c_uint16]
    lib.libusb_close.argtypes = [vp]
    lib.libusb_set_auto_detach_kernel_driver.argtypes = [vp, i]
    lib.libusb_claim_interface.argtypes = [vp, i]
    lib.libusb_release_interface.argtypes = [vp, i]
    lib.libusb_clear_halt.argtypes = [vp, ctypes.c_ubyte]
    lib.libusb_bulk_transfer.argtypes = [vp, ctypes.c_ubyte, ctypes.c_void_p, i, ctypes.POINTER(i), u]
    lib.libusb_control_transfer.argtypes = [vp, ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint16, ctypes.c_uint16,
                                            ctypes.c_void_p, ctypes.c_uint16, u]
    lib.libusb_error_name.restype = ctypes.c_char_p
    lib.libusb_error_name.argtypes = [i]
    return lib


class _Bot:
    """Minimal USB Mass Storage Bulk-Only Transport."""
    PIPE = -9

    def __init__(self, libusb_path: str | None = None, wait: float = 0.0, privileged: bool = False):
        self.lib = _load_libusb(libusb_path, privileged)
        self.ctx = ctypes.c_void_p()
        self.h = None
        self.claimed = False
        self.tag = 0x6A6C7475
        if self.lib.libusb_init(ctypes.byref(self.ctx)):
            raise LoaderError("libusb_init failed")
        deadline = time.monotonic() + wait
        while True:
            self.h = self.lib.libusb_open_device_with_vid_pid(self.ctx, VID, PID)
            if self.h or time.monotonic() >= deadline:
                break
            time.sleep(0.5)
        if not self.h:
            self.lib.libusb_exit(self.ctx)
            self.ctx = None
            raise LoaderError("loader 4c4a:3442 not found (run `xsptune maintenance` first; on Windows install WinUSB)")
        self.iface, self.ep_in, self.ep_out = self._endpoints()
        # Right after the switch, macOS may still be attaching its mass-storage driver (and capturing the
        # device re-enumerates it), so claiming can fail transiently: reopen and retry for a while.
        claim_deadline = time.monotonic() + max(wait, 10.0)
        while True:
            self.lib.libusb_set_auto_detach_kernel_driver(self.h, 1)   # NOT_SUPPORTED on Windows is fine
            r = self.lib.libusb_claim_interface(self.h, self.iface)
            if r == 0:
                break
            if r == -3 or time.monotonic() >= claim_deadline:          # ACCESS: retrying will not help
                hint = " — run with sudo" if r == -3 and sys.platform != "win32" else ""
                self.close()
                raise LoaderError(f"cannot claim the USB interface: {self._name(r)}{hint}")
            self.lib.libusb_close(self.h)
            self.h = None
            time.sleep(1.0)
            while not self.h and time.monotonic() < claim_deadline:
                self.h = self.lib.libusb_open_device_with_vid_pid(self.ctx, VID, PID)
                if not self.h:
                    time.sleep(0.5)
            if not self.h:
                self.close()
                raise LoaderError(f"cannot claim the USB interface: {self._name(r)}")
        self.claimed = True

    def _name(self, r: int) -> str:
        return self.lib.libusb_error_name(r).decode()

    def _endpoints(self):
        buf = (ctypes.c_ubyte * 512)()
        n = self.lib.libusb_control_transfer(self.h, 0x80, 6, 0x0200, 0, buf, 512, 1000)
        if n < 9:
            raise LoaderError("cannot read the configuration descriptor")
        d, i, cur, iface, ep_in, ep_out = bytes(buf[:n]), 0, None, None, None, None
        while i + 2 <= len(d) and d[i] >= 2:
            if d[i + 1] == 4:
                cur = (d[i + 2], d[i + 5], d[i + 6], d[i + 7])
            elif d[i + 1] == 5 and cur and cur[1:] == (8, 6, 0x50) and d[i + 3] & 3 == 2:
                iface = cur[0]
                if d[i + 2] & 0x80:
                    ep_in = d[i + 2]
                else:
                    ep_out = d[i + 2]
            i += d[i]
        if None in (iface, ep_in, ep_out):
            raise LoaderError("no bulk-only mass-storage interface found")
        return iface, ep_in, ep_out

    def _bulk(self, ep, buf, n, timeout=8000):
        done = ctypes.c_int(0)
        r = self.lib.libusb_bulk_transfer(self.h, ep, buf, n, ctypes.byref(done), timeout)
        return r, done.value

    def transfer(self, cdb: bytes, n_in: int = 0, data_out: bytes | None = None) -> bytes:
        self.tag = (self.tag + 1) & 0xFFFFFFFF
        n = n_in or (len(data_out) if data_out else 0)
        cbw = struct.pack("<4sIIBBB", b"USBC", self.tag, n, 0x80 if n_in else 0, 0, len(cdb)) + cdb.ljust(16, b"\0")
        r, k = self._bulk(self.ep_out, (ctypes.c_ubyte * 31).from_buffer_copy(cbw), 31)
        if r or k != 31:
            raise LoaderError(f"CBW failed: {self._name(r) if r else k}")
        data = b""
        if n_in:
            b = (ctypes.c_ubyte * n_in)()
            r, k = self._bulk(self.ep_in, b, n_in)
            if r == self.PIPE:
                self.lib.libusb_clear_halt(self.h, self.ep_in)
            elif r:
                raise LoaderError(f"data-in failed: {self._name(r)}")
            data = bytes(b[:k])
        elif data_out:
            b = (ctypes.c_ubyte * len(data_out)).from_buffer_copy(data_out)
            r, k = self._bulk(self.ep_out, b, len(data_out))
            if r == self.PIPE:
                self.lib.libusb_clear_halt(self.h, self.ep_out)
            elif r or k != len(data_out):
                raise LoaderError(f"data-out failed: {self._name(r) if r else k}")
        b = (ctypes.c_ubyte * 13)()
        r, k = self._bulk(self.ep_in, b, 13)
        if r == self.PIPE:
            self.lib.libusb_clear_halt(self.h, self.ep_in)
            r, k = self._bulk(self.ep_in, b, 13)
        if r or k != 13:
            raise LoaderError(f"CSW failed: {self._name(r) if r else k}")
        sig, tag, _residue, status = struct.unpack("<4sIIB", bytes(b))
        if sig != b"USBS" or tag != self.tag:
            raise LoaderError("invalid CSW")
        if status:
            raise LoaderError(f"command {cdb[:2].hex()} rejected by the device (status {status})")
        return data

    def close(self):
        if self.h:
            if self.claimed:
                self.lib.libusb_release_interface(self.h, self.iface)
            self.lib.libusb_close(self.h)
            self.h = None
        if self.ctx:
            self.lib.libusb_exit(self.ctx)
            self.ctx = None


def _cdb(cmd: int, args: bytes = b"") -> bytes:
    c = cmd.to_bytes(2, "big") + args
    return c + b"\xff" * (16 - len(c))


class Loader:
    """High-level access to the flash through the BR28 USB loader."""

    def __init__(self, loader_blob: bytes, loader_sha256: str = LOADER_SHA256, libusb_path: str | None = None,
                 wait: float = 15.0, privileged: bool = False):
        if len(loader_blob) != LOADER_SIZE or hashlib.sha256(loader_blob).hexdigest() != loader_sha256:
            raise LoaderError("br28loader.bin does not match the reviewed version")
        self.filter = CommandFilter()
        self.bot = _Bot(libusb_path, wait, privileged)
        try:
            self.vendor, self.product, self.revision = self._inquiry()
            if self.vendor != "BR28":
                raise LoaderError(f"unexpected device {self.vendor}/{self.product}; refusing to continue")
            if self.product == "UBOOT1.00":
                self._upload(loader_blob)
            self.chip_key = self._chip_key()
            od = self._cmd(ONLINE_DEVICE)
            self.flash_type, self.flash_id = od[0], int.from_bytes(od[2:6], "little")
            if self.flash_type != 0x03:
                raise LoaderError(f"active device is not SPI NOR flash (type {self.flash_type:#x})")
            density = self.flash_id & 0xFF
            if not 16 <= density <= 26:
                raise LoaderError(f"unexpected flash ID {self.flash_id:#x}")
            self.flash_size = 1 << density
        except Exception:
            self.close()
            raise

    # -- low level --------------------------------------------------------------------------
    def _exec(self, cdb: bytes, n_in: int = 0, data_out: bytes | None = None) -> bytes:
        self.filter.check(cdb, len(data_out) if data_out else 0)
        return self.bot.transfer(cdb, n_in, data_out)

    def _cmd(self, cmd: int, args: bytes = b"") -> bytes:
        r = self._exec(_cdb(cmd, args), n_in=16)
        if int.from_bytes(r[:2], "big") != cmd:
            raise LoaderError(f"unexpected reply to {cmd:#06x}")
        return r[2:]

    def _inquiry(self):
        r = self._exec(bytes([0x12, 0, 0, 0, 36, 0]), n_in=36)
        t = lambda b: b.decode("ascii", "replace").strip()
        return t(r[8:16]), t(r[16:32]), t(r[32:36])

    def _upload(self, blob: bytes) -> None:
        self.filter.ram_window = (LOADER_ADDR, LOADER_ADDR + len(blob))
        try:
            for off in range(0, len(blob), LOADER_BLOCK):
                chunk = blob[off:off + LOADER_BLOCK]
                args = (LOADER_ADDR + off).to_bytes(4, "big") + len(chunk).to_bytes(2, "big") + b"\0" + \
                    crc16(chunk).to_bytes(2, "little")
                self._exec(_cdb(WRITE_MEMORY, args), data_out=chunk)
        finally:
            self.filter.ram_window = None
        self._cmd(JUMP_TO_MEMORY, LOADER_ADDR.to_bytes(4, "big") + LOADER_ARG.to_bytes(2, "big"))
        time.sleep(0.3)

    def _chip_key(self) -> int:
        r = self._cmd(READ_KEY, (0xAC6900).to_bytes(4, "big"))   # also unlocks flash reads
        return int.from_bytes(crc_cipher(r[4:6][::-1]), "little")

    # -- flash ------------------------------------------------------------------------------
    def read(self, address: int, length: int, progress=None) -> bytes:
        out = bytearray()
        at = address
        while at < address + length:
            n = min(IO_CHUNK, address + length - at)
            out += self._exec(_cdb(READ_FLASH, at.to_bytes(4, "big") + n.to_bytes(2, "big")), n_in=n)
            at += n
            if progress:
                progress(at - address, length)
        return bytes(out)

    def allow_writes(self, sectors) -> None:
        self.filter.writable = frozenset(sectors)

    def erase_sector(self, address: int) -> None:
        self._exec(_cdb(ERASE_SECTOR, address.to_bytes(4, "big")), n_in=16)

    def write_sector(self, address: int, data: bytes) -> None:
        if len(data) != SECTOR:
            raise ValueError("sector writes must be exactly 4 KiB")
        for off in range(0, SECTOR, IO_CHUNK):
            chunk = data[off:off + IO_CHUNK]
            args = (address + off).to_bytes(4, "big") + len(chunk).to_bytes(2, "big") + b"\0" + \
                crc16(chunk).to_bytes(2, "little")
            self._exec(_cdb(WRITE_FLASH, args), data_out=chunk)

    def reboot(self) -> None:
        try:
            self._cmd(RUN_APP, (1).to_bytes(4, "big"))
        except LoaderError:
            pass

    def close(self) -> None:
        self.bot.close()


def loader_present(libusb_path: str | None = None) -> bool:
    """True if the loader is enumerated. Works without root on macOS (open without claiming)."""
    try:
        lib = _load_libusb(libusb_path)
    except LoaderError:
        return False
    ctx = ctypes.c_void_p()
    if lib.libusb_init(ctypes.byref(ctx)):
        return False
    try:
        h = lib.libusb_open_device_with_vid_pid(ctx, VID, PID)
        if h:
            lib.libusb_close(h)
            return True
        return False
    finally:
        lib.libusb_exit(ctx)
