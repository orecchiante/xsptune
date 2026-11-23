"""Synthetic demo workspace for GUI tests and screenshots (no vendor data).

    python tests/gui_demo.py [--workspace DIR]   # builds a demo workspace and opens the GUI on it
"""
import os
import struct
import sys

sys.path[:0] = [os.path.join(os.path.dirname(__file__), "..", "src"), os.path.dirname(__file__)]

import fixtures  # noqa: E402
from fixtures import CHIP_KEY, TONE, VM, entry, mp3  # noqa: E402
from xsptune.crypto import crc16, sfc_crypt  # noqa: E402
from xsptune.image import APP_BASE, FLASH_SIZE, SECTOR  # noqa: E402

TONES = ["power_on.mp3", "power_off.mp3", "bt.mp3", "bt_conn.mp3", "bt_dconn.mp3", "paired.mp3", "tws_conn.mp3",
         "tws_dconn.mp3", "tws_pair.mp3", "low_power.mp3", "du.mp3", "0.wtg", "ring.wtg"]
# (type, freq, gain, q) — 0 = highpass, 2 = peak, 3 = highshelf, 4 = lowshelf. Shapes like the reference unit.
MODULES = {
    0x2001: (0.0, [(4, 90, 0.0, 0.7), (2, 250, 0.0, 1.0), (2, 1000, 0.0, 1.0), (2, 3500, 0.0, 1.2),
                   (3, 9000, 0.0, 0.7)]),
    0x2016: (-1.5, [(2, 55, 4.0, 1.4), (2, 85, 6.0, 1.4), (2, 120, 5.0, 1.4)]),
    0x2041: (-2.5, [(0, 55, 0.0, 0.7), (0, 70, 0.0, 0.7), (2, 13500, -7.0, 1.0)]),
}


def eq_record(group, gain, bands):
    data = bytearray(204)
    struct.pack_into("<fii", data, 0, gain, 12, (1 << len(bands)) - 1)
    for k in range(12):
        t, f, g, q = bands[k] if k < len(bands) else (2, 1000, 0.0, 1.0)
        struct.pack_into("<HHiff", data, 12 + 16 * k, k, t, int(f), g, q)
    rec = struct.pack("<HH", group, len(data)) + data
    return struct.pack("<H", crc16(rec)) + rec


def eq_blob():
    head = bytes.fromhex("020100000" + "3fdff5600")
    table_at, groups = 10, list(MODULES)
    dir_at = table_at + 6
    block_at = dir_at + 1 + 4 * len(groups)
    blob = bytearray(head + b"\x01")
    blob += struct.pack("<HHH", 4, dir_at, block_at)
    recs, at = [], block_at + 4
    for g in groups:
        r = eq_record(g, *MODULES[g])
        recs.append((g, at, r))
        at += len(r)
    blob += bytes([len(groups)]) + b"".join(struct.pack("<HH", g, off) for g, off, _r in recs)
    blob += struct.pack("<HH", 4, at - block_at)
    blob += b"".join(r for _g, _o, r in recs)
    return bytes(blob)


def build():
    logical = bytearray(b"\xff" * FLASH_SIZE)
    logical[APP_BASE:APP_BASE + 32] = entry("app_area_head", 0x100, TONE - APP_BASE, 0x83)
    logical[APP_BASE + 32:APP_BASE + 64] = entry("VM", VM, 0x1A000, 0x12, last=1)
    from xsptune.tonesets import FRAMES                # real sizes, so XSPtune's sound sets fit the demo
    files = [(n, mp3(frames=FRAMES.get(n[:-4], 6), gain=170) if n.endswith(".mp3") else b"\x78\x4a" * 50)
             for n in TONES]
    table = 32 * len(files)
    cursor = TONE + 32 + table
    ents = b""
    for i, (name, body) in enumerate(files):
        ents += entry(name, cursor - TONE, len(body), 0x82, last=int(i == len(files) - 1), data_crc=crc16(body))
        logical[cursor:cursor + len(body)] = body
        cursor += len(body)
    logical[TONE + 32:TONE + 32 + table] = ents
    logical[TONE:TONE + 32] = entry("tone", 0x20, cursor - TONE, 0x83, data_crc=crc16(logical[TONE + 32:cursor]))
    at = cursor
    for i, (name, body) in enumerate([("cfg_tool.bin", fixtures.cfg_blob()), ("eq_cfg_hw.bin", eq_blob()),
                                      ("p11_code.bin", b"\0" * 40)]):
        logical[at:at + 32] = entry(name, 0x20, 32 + len(body), 0x82, last=int(i == 2), data_crc=crc16(body))
        logical[at + 32:at + 32 + len(body)] = body
        at += 32 + len(body)
    raw = bytearray(logical)
    for s in range(APP_BASE, VM, SECTOR):
        raw[s:s + SECTOR] = sfc_crypt(bytes(logical[s:s + SECTOR]), s, CHIP_KEY, APP_BASE)
    return bytes(raw)


def make_workspace(path):
    os.environ["XSPTUNE_HOME"] = str(path)
    from xsptune.workspace import Device
    raw = build()
    dev = Device.open_or_create(0x856014, CHIP_KEY, len(raw))
    dev.add_backup(raw)
    return dev


if __name__ == "__main__":
    import tempfile
    where = sys.argv[sys.argv.index("--workspace") + 1] if "--workspace" in sys.argv else tempfile.mkdtemp()
    make_workspace(where)
    from xsptune.gui.app import main
    raise SystemExit(main())
