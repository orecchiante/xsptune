"""JLFS file entries (32 bytes) used inside the application region.

Layout (little-endian)::

    u16 hdr_crc   CRC16 of bytes 2..31
    u16 data_crc  CRC16 of the data (size - 32 bytes for files that follow their header)
    u32 offset    data offset relative to the directory/entry base
    u32 size
    u8  attr      0x82 file, 0x83 directory, 0x92 special area, 0x12 VM
    u8  reserved
    u16 last      non-zero on the last entry of a list
    char name[16]
"""
from __future__ import annotations

import struct
from dataclasses import dataclass

from .crypto import crc16

ENTRY_SIZE = 32


@dataclass
class Entry:
    address: int          # where the 32-byte entry lives
    data_crc: int
    offset: int
    size: int
    attr: int
    reserved: int
    last: int
    name: str
    base: int             # base used to resolve ``offset``

    @property
    def data_address(self) -> int:
        return self.base + self.offset


def parse_entry(buf: bytes, address: int, base: int) -> Entry:
    raw = buf[address:address + ENTRY_SIZE]
    if len(raw) != ENTRY_SIZE:
        raise ValueError(f"truncated entry at {address:#x}")
    hdr_crc, data_crc, offset, size, attr, reserved, last = struct.unpack_from("<HHIIBBH", raw)
    if crc16(raw[2:]) != hdr_crc:
        raise ValueError(f"bad entry header CRC at {address:#x}")
    name = raw[16:].split(b"\0")[0].decode("ascii", "replace")
    return Entry(address, data_crc, offset, size, attr, reserved, last, name, base)


def write_entry_crcs(buf: bytearray, entry: Entry, data_len: int) -> None:
    """Recompute data CRC (over ``data_len`` bytes) and header CRC of an entry in place."""
    struct.pack_into("<H", buf, entry.address + 2, crc16(buf[entry.data_address:entry.data_address + data_len]))
    struct.pack_into("<H", buf, entry.address, crc16(buf[entry.address + 2:entry.address + ENTRY_SIZE]))
    entry.data_crc = struct.unpack_from("<H", buf, entry.address + 2)[0]


def read_list(buf: bytes, address: int, base: int, limit: int = 256) -> list[Entry]:
    out = []
    for i in range(limit):
        e = parse_entry(buf, address + i * ENTRY_SIZE, base)
        out.append(e)
        if e.last:
            return out
    raise ValueError("entry list without terminator")
