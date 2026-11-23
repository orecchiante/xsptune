"""Builds a small but complete synthetic flash image (no vendor data) for the test-suite."""
import struct

from xsptune import cfgtool
from xsptune.crypto import crc16, sfc_crypt
from xsptune.image import APP_BASE, FLASH_SIZE, SECTOR

CHIP_KEY = 0x1234
VM = 0xE3000
TONE = 0x10000


def entry(name, offset, size, attr, last=0, data_crc=0):
    e = bytearray(32)
    struct.pack_into("<HHIIBBH", e, 0, 0, data_crc, offset, size, attr, 0, last)
    e[16:16 + len(name)] = name.encode()
    struct.pack_into("<H", e, 0, crc16(e[2:]))
    return bytes(e)


def mp3(frames=4, gain=150):
    out = bytearray()
    for _ in range(frames):
        f = bytearray(144)
        f[:4] = bytes.fromhex("fff348c4")
        side = gain << (72 - 30 - 8)
        f[4:13] = side.to_bytes(9, "big")
        out += f
    return bytes(out)


def cfg_blob():
    names = bytearray(660)
    names[0] = 1
    names[1:1 + 9] = b"Test Spkr"
    items = [cfgtool.Item(101, names), cfgtool.Item(524, bytearray([1, 31, 25, 25])),
             cfgtool.Item(1023, bytearray(b"soundbox-1.1.0"))]
    return cfgtool.build(items)


def eq_blob():
    data = bytearray(204)
    struct.pack_into("<fii", data, 0, -2.5, 12, 0x3FF)
    for k in range(12):
        struct.pack_into("<HHiff", data, 12 + 16 * k, k, 2, 100 * (k + 1), 0.0, 0.7)
    head = bytes.fromhex("020100000" + "3fdff5600")
    table_at = 10
    dir_at = table_at + 6
    block_at = dir_at + 1 + 4
    rec_at = block_at + 4
    rec = struct.pack("<HH", 0x2041, len(data)) + data
    rec = struct.pack("<H", crc16(rec)) + rec
    blob = bytearray(head + b"\x01")
    blob += struct.pack("<HHH", 4, dir_at, block_at)
    blob += bytes([1]) + struct.pack("<HH", 0x2041, rec_at)
    blob += struct.pack("<HH", 4, len(rec)) + rec
    return bytes(blob)


def build():
    logical = bytearray(b"\xff" * FLASH_SIZE)
    # application directory: app_area_head (defines where the tone directory starts) and VM
    logical[APP_BASE:APP_BASE + 32] = entry("app_area_head", 0x100, TONE - APP_BASE, 0x83)
    logical[APP_BASE + 32:APP_BASE + 64] = entry("VM", VM, 0x1A000, 0x12, last=1)
    # tone directory with one MP3 and one non-MP3 tone
    files = [("beep.mp3", mp3()), ("1.wtg", b"\x78\x4a" * 50)]
    table = 32 * len(files)
    data_at = TONE + 32 + table
    cursor = data_at
    ents = b""
    for i, (name, body) in enumerate(files):
        ents += entry(name, cursor - TONE, len(body), 0x82, last=int(i == len(files) - 1), data_crc=crc16(body))
        logical[cursor:cursor + len(body)] = body
        cursor += len(body)
    logical[TONE + 32:TONE + 32 + table] = ents
    tone_size = cursor - TONE
    logical[TONE:TONE + 32] = entry("tone", 0x20, tone_size, 0x83, data_crc=crc16(logical[TONE + 32:cursor]))
    # resources chained after the tone directory
    at = cursor
    for i, (name, body) in enumerate([("cfg_tool.bin", cfg_blob()), ("eq_cfg_hw.bin", eq_blob()), ("p11_code.bin", b"\0" * 40)]):
        logical[at:at + 32] = entry(name, 0x20, 32 + len(body), 0x82, last=int(i == 2), data_crc=crc16(body))
        logical[at + 32:at + 32 + len(body)] = body
        at += 32 + len(body)
    raw = bytearray(logical)
    for s in range(APP_BASE, VM, SECTOR):
        raw[s:s + SECTOR] = sfc_crypt(bytes(logical[s:s + SECTOR]), s, CHIP_KEY, APP_BASE)
    return bytes(raw)
