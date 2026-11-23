"""``eq_cfg_hw.bin``: audio effects (EQ, DRC, virtual bass...) for each audio mode.

Layout: a 9-byte header, ``u8`` mode count, a mode table ``(u16 id, u16 directory, u16 block)``,
per-mode directories ``u8 count`` + ``(u16 group, u16 offset)`` and records::

    u16 crc = CRC16(group + length + data)   u16 group   u16 length   data

followed by a zlib-compressed diagram of the vendor tool (ignored by the firmware).
EQ data (``struct eq_tool``): ``f32 global_gain, i32 band_count, i32 enable_mask`` and bands of
16 bytes ``u16 index, u16 type, i32 freq_hz, f32 gain_db, f32 q``.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass

from .crypto import crc16

GROUPS = {
    0x2001: "music.eq", 0x2034: "music.virtual_bass", 0x2013: "music.drc_full",
    0x2014: "music.crossover", 0x2002: "music.drc_low", 0x2011: "music.drc_high",
    0x2016: "music.eq2", 0x2015: "music.dynamic_eq", 0x2035: "music.gain",
    0x2041: "music.post_eq", 0x1101: "call_rx.eq_wideband", 0x1102: "call_rx.eq_narrowband",
    0x1105: "call_rx.drc_wideband", 0x1106: "call_rx.drc_narrowband",
    0x1103: "mic.eq_wideband", 0x1104: "mic.eq_narrowband",
}
EQ_ALIASES = {"main": 0x2001, "eq2": 0x2016, "post": 0x2041}
FILTER_TYPES = ["highpass", "lowpass", "peak", "highshelf", "lowshelf", "highshelf_q", "lowshelf_q",
                "highpass_adv", "lowpass_adv"]
GLOBAL_RANGE, BAND_RANGE = (-24.0, 12.0), (-18.0, 18.0)


@dataclass
class Record:
    group: int
    offset: int        # offset of the record (its CRC) inside the file
    length: int

    @property
    def name(self) -> str:
        return GROUPS.get(self.group, f"group_{self.group:#06x}")


def records(blob: bytes) -> list[Record]:
    out = []
    count, at = blob[9], 10
    for _ in range(count):
        mode, directory, block = struct.unpack_from("<HHH", blob, at)
        at += 6
        if struct.unpack_from("<H", blob, block)[0] != mode:
            raise ValueError(f"eq_cfg_hw.bin: block of mode {mode} does not match")
        for k in range(blob[directory]):
            group, off = struct.unpack_from("<HH", blob, directory + 1 + 4 * k)
            crc, group2, n = struct.unpack_from("<HHH", blob, off)
            if group2 != group:
                raise ValueError(f"eq_cfg_hw.bin: record {group:#x} mismatch at {off:#x}")
            if crc16(blob[off + 2:off + 6 + n]) != crc:
                raise ValueError(f"eq_cfg_hw.bin: record {group:#x} CRC mismatch")
            out.append(Record(group, off, n))
    return out


def find(blob: bytes, group: int) -> Record:
    for r in records(blob):
        if r.group == group:
            return r
    raise KeyError(f"eq_cfg_hw.bin has no module {group:#x}")


def read_eq(blob: bytes, group: int) -> dict:
    r = find(blob, group)
    if r.length not in (124, 204):
        raise ValueError(f"{r.name} is not an EQ module")
    d = blob[r.offset + 6:r.offset + 6 + r.length]
    gain, count, mask = struct.unpack_from("<fii", d)
    bands = []
    for k in range(count):
        idx, typ, freq, g, q = struct.unpack_from("<HHiff", d, 12 + 16 * k)
        bands.append({"band": idx, "enabled": bool(mask >> k & 1),
                      "type": FILTER_TYPES[typ] if typ < len(FILTER_TYPES) else typ,
                      "freq_hz": freq, "gain_db": round(g, 2), "q": round(q, 3)})
    return {"module": r.name, "global_gain_db": round(gain, 2), "bands": bands}


def set_eq(blob: bytes, group: int, global_gain: float | None = None,
           band_gains: dict[int, float] | None = None) -> bytes:
    """Return a copy of ``blob`` with the EQ module changed and its record CRC updated."""
    r = find(blob, group)
    if r.length not in (124, 204):
        raise ValueError(f"{r.name} is not an EQ module")
    buf = bytearray(blob)
    base = r.offset + 6
    count = struct.unpack_from("<i", buf, base + 4)[0]
    if global_gain is not None:
        if not GLOBAL_RANGE[0] <= global_gain <= GLOBAL_RANGE[1]:
            raise ValueError(f"global gain must be within {GLOBAL_RANGE} dB")
        struct.pack_into("<f", buf, base, global_gain)
    for band, gain in (band_gains or {}).items():
        if not 0 <= band < count:
            raise ValueError(f"band {band} does not exist (0..{count - 1})")
        if not BAND_RANGE[0] <= gain <= BAND_RANGE[1]:
            raise ValueError(f"band gain must be within {BAND_RANGE} dB")
        struct.pack_into("<f", buf, base + 12 + 16 * band + 8, gain)
    struct.pack_into("<H", buf, r.offset, crc16(buf[r.offset + 2:base + r.length]))
    records(bytes(buf))  # re-validate
    return bytes(buf)
