"""Normal mode: JieLi "cfg tool" protocol over the speaker's USB CDC serial port (VID:PID 4c4a:4a55).

Frame: ``5A AA A5 | u16 CRC16(body) | body``, body = ``u8 len, u8 type (0x12), u8 seq, u32 opcode, args``.
This module only implements read-only operations and the switch to maintenance mode. Flash writes
go through the USB loader (see uboot.py), which can be verified immediately.
"""
from __future__ import annotations

import struct
import time

from ..crypto import crc16

VID, PID = 0x4C4A, 0x4A55
MAGIC = bytes.fromhex("5aaaa5")
OP_BASIC_INFO, OP_READ_RANGE, OP_ENTER_UPGRADE = 0x23, 0x27, 0x26
READ_CHUNK = 96


def _serial():
    try:
        import serial  # type: ignore
        import serial.tools.list_ports  # type: ignore
        return serial
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("pyserial is required: pip install pyserial") from exc


def find_ports() -> list[str]:
    """Serial ports that belong to the speaker.

    Ports reporting VID:PID 4c4a:4a55 come first. Some systems do not report USB IDs for composite
    CDC devices, so typical CDC names are also returned; callers confirm them with ``basic_info()``.
    """
    import glob
    import sys
    serial = _serial()
    ports = list(serial.tools.list_ports.comports())
    matched = [p.device for p in ports if p.vid == VID and p.pid == PID]
    if matched:
        return matched
    if sys.platform == "darwin":
        names = glob.glob("/dev/cu.usbmodem*")
    elif sys.platform.startswith("linux"):
        names = glob.glob("/dev/ttyACM*")
    else:
        names = []
    return sorted(set(names) | {p.device for p in ports if p.vid is None and p.device in names})


def build_frame(seq: int, opcode: int, args: bytes = b"") -> bytes:
    body_args = struct.pack("<I", opcode) + args
    body = bytes([len(body_args) + 2, 0x12, seq & 0xFF]) + body_args
    return MAGIC + struct.pack("<H", crc16(body)) + body


def parse_frame(buf: bytes, seq: int) -> bytes | None:
    """Return the payload of the first valid reply for ``seq`` in ``buf`` (None if incomplete)."""
    i = buf.find(MAGIC)
    while i >= 0:
        if len(buf) < i + 6:
            return None
        end = i + 6 + buf[i + 5]
        if len(buf) < end:
            return None
        body = buf[i + 5:end]
        if crc16(body) == int.from_bytes(buf[i + 3:i + 5], "little") and body[2] == seq & 0xFF:
            return bytes(body[3:])
        i = buf.find(MAGIC, i + 1)
    return None


class CfgClient:
    def __init__(self, port: str | None = None, timeout: float = 2.0):
        serial = _serial()
        if port is None:
            ports = find_ports()
            if not ports:
                raise RuntimeError("speaker not found in normal mode (USB 4c4a:4a55); power it on and connect it")
            if len(ports) > 1:
                raise RuntimeError(f"several speakers found: {ports}; choose one with --port")
            port = ports[0]
        self.port = port
        self.timeout = timeout
        self.ser = serial.Serial(port, 115200, timeout=0.05)
        self.seq = 0
        try:
            info = self.basic_info()
        except TimeoutError:
            self.close()
            raise RuntimeError(f"{port} did not answer the JieLi protocol; is it the speaker?") from None
        if not info["sdk"].startswith("JL"):
            self.close()
            raise RuntimeError(f"{port} answered with an unexpected identity {info['sdk']!r}")

    def close(self) -> None:
        self.ser.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _request(self, opcode: int, args: bytes = b"") -> bytes:
        self.seq = self.seq % 255 + 1
        self.ser.reset_input_buffer()
        self.ser.write(build_frame(self.seq, opcode, args))
        buf, deadline = bytearray(), time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            buf += self.ser.read(4096)
            reply = parse_frame(bytes(buf), self.seq)
            if reply is not None:
                return reply
        raise TimeoutError(f"no reply to opcode {opcode:#x}")

    def basic_info(self) -> dict:
        r = self._request(OP_BASIC_INFO)
        text = lambda b: b.split(b"\0")[0].decode("ascii", "replace")
        return {"protocol": struct.unpack_from("<H", r)[0], "build_id": text(r[2:34]),
                "sdk": text(r[34:66]), "pid": text(r[66:82]), "vid": text(r[82:98])}

    def read_range(self, address: int, length: int) -> bytes:
        """Read through the firmware. Requests never cross a 4 KiB boundary (required for stable results)."""
        out = bytearray()
        at = address
        while at < address + length:
            n = min(READ_CHUNK, address + length - at, 0x1000 - at % 0x1000)
            data = self._request(OP_READ_RANGE, struct.pack("<II", at, n))
            if len(data) != n:
                raise IOError(f"short read at {at:#x}")
            out += data
            at += n
        return bytes(out)

    def enter_maintenance(self) -> None:
        """Switch to the BR28 USB loader. The serial port disappears; unplug ~10 s to leave."""
        self.seq = self.seq % 255 + 1
        self.ser.write(build_frame(self.seq, OP_ENTER_UPGRADE))
        self.ser.flush()
        time.sleep(0.3)
