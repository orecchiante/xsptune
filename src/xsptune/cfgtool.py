"""``cfg_tool.bin``: system settings written by JieLi's configuration tool.

Format: ``u32 length (file size - 4)`` followed by items. Each item has a 4-byte header::

    byte 0      check = low byte of CRC16(data)
    bytes 1..3  id (low 12 bits) | length (high 12 bits), little-endian
    data

Which items the firmware actually reads depends on how it was compiled; see docs/formats.md.
"""
from __future__ import annotations

from dataclasses import dataclass

from .crypto import crc16

NAMES = {
    101: "bt_name", 102: "bt_mac", 103: "ble_name", 104: "ble_mac", 524: "audio",
    537: "mic_type", 538: "combine_sys_vol", 539: "combine_call_vol", 601: "bt_rf_power",
    602: "tws_pair_code", 603: "auto_off_time", 604: "aec", 605: "ui_status", 607: "lrc",
    615: "ble_rf_power", 1022: "unknown_1022", 1023: "tool_version",
}
BT_NAME, NAME_SLOT, NAME_MAX = 101, 33, 31
# Items whose reading code is compiled out of the reference firmware (verified or inferred, docs/formats.md).
IGNORED_BY_FIRMWARE = {"audio", "auto_off_time", "mic_type"}


@dataclass
class Item:
    id: int
    data: bytearray

    @property
    def name(self) -> str:
        return NAMES.get(self.id, f"id_{self.id}")


def parse(blob: bytes) -> list[Item]:
    if int.from_bytes(blob[:4], "little") != len(blob) - 4:
        raise ValueError("cfg_tool.bin: length field does not match the file size")
    items, i = [], 4
    while i < len(blob):
        if i + 4 > len(blob):
            raise ValueError(f"cfg_tool.bin: truncated item header at {i:#x}")
        check = blob[i]
        ident = blob[i + 1] | ((blob[i + 2] & 0x0F) << 8)
        n = (blob[i + 2] >> 4) | (blob[i + 3] << 4)
        data = bytearray(blob[i + 4:i + 4 + n])
        if len(data) != n:
            raise ValueError(f"cfg_tool.bin: item {ident} truncated")
        if check != crc16(data) & 0xFF:
            raise ValueError(f"cfg_tool.bin: item {ident} check byte mismatch")
        items.append(Item(ident, data))
        i += 4 + n
    return items


def build(items: list[Item]) -> bytes:
    body = bytearray()
    for it in items:
        n = len(it.data)
        body += bytes([crc16(it.data) & 0xFF, it.id & 0xFF, ((it.id >> 8) & 0x0F) | ((n & 0x0F) << 4), n >> 4])
        body += it.data
    return len(body).to_bytes(4, "little") + bytes(body)


def item(items: list[Item], ident: int) -> Item:
    for it in items:
        if it.id == ident:
            return it
    raise KeyError(f"cfg_tool.bin has no item {ident}")


def get_bt_name(items: list[Item]) -> str:
    d = item(items, BT_NAME).data
    return d[1:NAME_SLOT].split(b"\0")[0].decode("utf-8", "replace")


def set_bt_name(items: list[Item], name: str) -> None:
    raw = name.encode("utf-8")
    if not 1 <= len(raw) <= NAME_MAX:
        raise ValueError(f"Bluetooth name must be 1..{NAME_MAX} bytes in UTF-8")
    if any(c < 0x20 for c in raw):
        raise ValueError("Bluetooth name cannot contain control characters")
    d = item(items, BT_NAME).data
    d[0] = 1
    d[1:NAME_SLOT] = raw.ljust(NAME_SLOT - 1, b"\0")


def describe(items: list[Item]) -> dict:
    out = {}
    for it in items:
        d = it.data
        if it.id == BT_NAME:
            out[it.name] = get_bt_name(items)
        elif it.id == 103:
            out[it.name] = d.split(b"\0")[0].decode("utf-8", "replace")
        elif it.id in (102, 104):
            out[it.name] = "chip default" if d == b"\xff" * 6 else d.hex(":")
        elif it.id == 524:
            out[it.name] = dict(zip(["enabled", "max_volume", "default_volume", "tone_volume"], d))
        elif it.id in (601, 603, 615):
            out[it.name] = d[0]
        elif it.id == 604:
            out[it.name] = {"mic_gain": d[0], "dac_gain": d[1]}
        elif it.id == 1023:
            out[it.name] = d.decode("ascii", "replace")
        else:
            out[it.name] = d.hex()
    return out
