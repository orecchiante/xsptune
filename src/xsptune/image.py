"""A 1 MiB flash image with its logical (decrypted) view and file layout.

Two views of the same bytes:

* ``raw``      exactly what is stored in the flash chip (what the USB loader reads/writes);
* ``logical``  the application region ``[0x2000, VM)`` decrypted, everything else as-is.
              JLFS structures, CRCs, MP3s and config files are only meaningful here.

Edit ``logical`` and call :meth:`FlashImage.to_raw` to obtain bytes ready to be written.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import jlfs
from .crypto import sfc_crypt

SECTOR = 0x1000
FLASH_SIZE = 0x100000
APP_BASE = 0x2000          # start of the encrypted application region
MAX_TONES = 64             # far more than any JL701N tone directory seen; bounds the parser
MAX_RESOURCES = 33


@dataclass
class Layout:
    app_end: int                      # start of the VM area (end of encrypted region)
    app_dir: list                     # entries at 0x2000 (app_area_head, app.bin, VM, ...)
    tone_dir: jlfs.Entry              # the "tone" directory entry
    tones: list                       # entries inside the tone directory
    resources: list                   # cfg_tool.bin, eq_cfg_hw.bin, p11_code.bin, ...

    def resource(self, name: str) -> jlfs.Entry:
        for e in self.resources:
            if e.name == name:
                return e
        raise KeyError(name)

    def tone(self, name: str) -> jlfs.Entry:
        for e in self.tones:
            if e.name == name:
                return e
        raise KeyError(name)

    def editable_sectors(self) -> set[int]:
        """Sectors that hold tones, cfg_tool.bin or eq_cfg_hw.bin (and nothing that we refuse to touch)."""
        return {sector for start, end in self.editable_spans()
                for sector in range(start & ~(SECTOR - 1), end, SECTOR)}

    def editable_spans(self) -> list[tuple[int, int]]:
        """Byte ranges allowed to change, excluding their sector padding."""
        spans = [(self.tone_dir.address, self.tone_dir.address + self.tone_dir.size)]
        for name in ("cfg_tool.bin", "eq_cfg_hw.bin"):
            e = self.resource(name)
            spans.append((e.address, e.address + e.size))
        return sorted(spans)


class FlashImage:
    def __init__(self, raw: bytes, chip_key: int):
        if not isinstance(raw, (bytes, bytearray, memoryview)):
            raise TypeError("a flash image is raw bytes")
        if not isinstance(chip_key, int) or not 0 <= chip_key <= 0xFFFF:
            raise ValueError("the chip key is a 16-bit value")
        if len(raw) != FLASH_SIZE:
            raise ValueError(f"expected a {FLASH_SIZE // 1024} KiB image, got {len(raw)} bytes")
        self.chip_key = chip_key
        self._raw = bytes(raw)
        self.app_end = self._find_app_end(raw)
        self.logical = bytearray(raw)
        for s in range(APP_BASE, self.app_end, SECTOR):
            self.logical[s:s + SECTOR] = sfc_crypt(raw[s:s + SECTOR], s, chip_key, APP_BASE)
        self.layout = self._parse_layout()

    # --- construction helpers -------------------------------------------------------------
    def _find_app_end(self, raw: bytes) -> int:
        probe = bytearray(raw[APP_BASE:APP_BASE + 0x100])
        probe = bytearray(sfc_crypt(bytes(probe), APP_BASE, self.chip_key, APP_BASE))
        buf = bytearray(FLASH_SIZE)
        buf[APP_BASE:APP_BASE + 0x100] = probe
        try:
            entries = jlfs.read_list(buf, APP_BASE, APP_BASE, limit=8)
        except ValueError as exc:
            raise ValueError("application directory not found: wrong chip key or not a JL701N image") from exc
        for e in entries:
            if e.name == "VM":
                if APP_BASE < e.offset <= len(raw) and e.offset % SECTOR == 0:
                    return e.offset
                raise ValueError("VM starts outside the aligned application region")
        raise ValueError("VM entry not found in the application directory")

    def _parse_layout(self) -> Layout:
        buf = self.logical
        app_dir = [jlfs.parse_entry(buf, APP_BASE + 32 * i, APP_BASE + 32 * i) for i in range(len(
            jlfs.read_list(buf, APP_BASE, APP_BASE)))]
        head = app_dir[0]
        tone_at = APP_BASE + head.size
        if not APP_BASE + 32 * len(app_dir) <= tone_at <= self.app_end - 32:
            raise ValueError("tone directory starts outside the application region")
        tone_dir = jlfs.parse_entry(buf, tone_at, tone_at)
        if tone_dir.name != "tone":
            raise ValueError(f"expected the 'tone' directory at {tone_at:#x}, found {tone_dir.name!r}")
        tone_end = tone_at + tone_dir.size
        if not tone_at + 32 <= tone_dir.data_address <= tone_end - 32 or tone_end > self.app_end:
            raise ValueError("tone directory extends outside its application region")
        tones = jlfs.read_list(buf[:tone_end], tone_dir.data_address, tone_at, limit=MAX_TONES)
        first_tone = tone_dir.data_address + 32 * len(tones)
        if any(not first_tone <= entry.data_address < entry.data_address + entry.size <= tone_end
               for entry in tones):
            raise ValueError("tone data extends outside its directory")
        spans = sorted((e.data_address, e.data_address + e.size) for e in tones)
        if any(a[1] > b[0] for a, b in zip(spans, spans[1:])):
            raise ValueError("tone files overlap")
        if len({e.name for e in tones}) != len(tones):
            raise ValueError("duplicate tone names")
        resources = []
        at = tone_end
        for _ in range(MAX_RESOURCES):
            if at > self.app_end - 32:
                raise ValueError("resource header extends outside the application region")
            e = jlfs.parse_entry(buf, at, at)
            if not at + 32 <= e.data_address <= at + e.size or not (
                    e.data_address + e.size - 32 <= at + e.size <= self.app_end):
                raise ValueError("resource data extends outside the application region")
            if e.size < 32:
                raise ValueError("resource smaller than its header")
            resources.append(e)
            if e.last:
                layout = Layout(self.app_end, app_dir, tone_dir, tones, resources)
                self._check_spans(layout, APP_BASE + 32 * len(app_dir))
                return layout
            at += e.size
        raise ValueError("resource list has no terminator")

    @staticmethod
    def _check_spans(layout: Layout, dir_end: int) -> None:
        """Editable byte ranges must exist, lie after the application directory and inside the encrypted
        region, and not overlap."""
        try:
            spans = layout.editable_spans()
        except KeyError as exc:
            raise ValueError(f"{exc.args[0]} not found in the resource list") from None
        if any(not dir_end <= a < b <= layout.app_end for a, b in spans):
            raise ValueError("editable files extend outside the application region")
        if any(x[1] > y[0] for x, y in zip(spans, spans[1:])):
            raise ValueError("editable files overlap")

    # --- access ---------------------------------------------------------------------------
    def file_bytes(self, entry: jlfs.Entry, header_included: bool = False) -> bytes:
        n = entry.size - (32 if header_included else 0)
        return bytes(self.logical[entry.data_address:entry.data_address + n])

    def resource_bytes(self, name: str) -> bytes:
        return self.file_bytes(self.layout.resource(name), header_included=True)

    def replace_resource(self, name: str, data: bytes) -> None:
        e = self.layout.resource(name)
        if len(data) != e.size - 32:
            raise ValueError(f"{name}: size must stay {e.size - 32} bytes")
        self.logical[e.data_address:e.data_address + len(data)] = data
        jlfs.write_entry_crcs(self.logical, e, len(data))

    def refresh_tone_crcs(self, changed: list[jlfs.Entry]) -> None:
        for e in changed:
            jlfs.write_entry_crcs(self.logical, e, e.size)
        jlfs.write_entry_crcs(self.logical, self.layout.tone_dir, self.layout.tone_dir.size - 32)

    def to_raw(self) -> bytes:
        out = bytearray(self.logical)
        for s in range(APP_BASE, self.app_end, SECTOR):
            out[s:s + SECTOR] = sfc_crypt(bytes(self.logical[s:s + SECTOR]), s, self.chip_key, APP_BASE)
        return bytes(out)

    def copy(self) -> "FlashImage":
        return FlashImage(self.to_raw(), self.chip_key)

    def validate(self) -> list[str]:
        """Return a list of problems (empty if every CRC in the editable files is valid)."""
        from .crypto import crc16
        problems = []
        lay = self._parse_layout()
        if crc16(self.file_bytes(lay.tone_dir, True)) != lay.tone_dir.data_crc:
            problems.append("tone directory data CRC")
        for e in lay.tones:
            if crc16(self.file_bytes(e)) != e.data_crc:
                problems.append(f"tone {e.name} data CRC")
        for e in lay.resources:
            if crc16(self.file_bytes(e, True)) != e.data_crc:
                problems.append(f"{e.name} data CRC")
        return problems


def changed_sectors(a: bytes, b: bytes) -> list[int]:
    return [s for s in range(0, min(len(a), len(b)), SECTOR) if a[s:s + SECTOR] != b[s:s + SECTOR]]
