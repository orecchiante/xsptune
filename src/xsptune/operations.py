"""Device operations shared by the command line and the GUI.

Everything that touches the speaker's flash lives here, so both front-ends follow exactly the same
verified procedure. Functions report progress through an optional callback and raise
:class:`OperationError` with a stable ``code`` that front-ends translate into messages.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional, Protocol

from . import cfgtool, effects, tones
from .image import APP_BASE, FLASH_SIZE, SECTOR, FlashImage, changed_sectors
from .workspace import Device, home, lock, sha256

Progress = Optional[Callable[[dict], None]]


class FlashPort(Protocol):
    """What operations need from a maintenance-mode connection (real loader or test double)."""
    chip_key: int
    flash_id: int
    flash_size: int

    def read(self, address: int, length: int, progress=None) -> bytes: ...
    def allow_writes(self, sectors) -> None: ...
    def erase_sector(self, address: int) -> None: ...
    def write_sector(self, address: int, data: bytes) -> None: ...


class OperationError(RuntimeError):
    """Failure with a machine-readable ``code`` (see CODES) and the affected sector, if any."""
    CODES = {
        "nothing_pending", "outside_editable", "invalid_checksums", "wrong_device", "unstable_read",
        "mismatch", "erase_no_effect", "verify_failed", "unstable_backup",
        "not_found", "unsupported_firmware", "switch_failed", "unsupported_flash",
    }

    def __init__(self, code: str, message: str, sector: int | None = None):
        assert code in self.CODES, code
        super().__init__(message)
        self.code = code
        self.sector = sector


def _emit(progress: Progress, **event) -> None:
    if progress:
        progress(event)


# ------------------------------------------------------------------------------------- backup
@dataclass
class BackupResult:
    device: Device
    path: object
    first: bool
    changed_sectors: list[int] = field(default_factory=list)
    unexpected_sectors: list[int] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)       # why the copy was not accepted as current.bin
    accepted: bool = True


def backup(port: FlashPort, progress: Progress = None) -> BackupResult:
    """Read the whole flash twice. Only a complete, stable image that parses and whose checksums are valid
    (and, after the first backup, whose firmware matches the factory reference) becomes ``current.bin``
    (and ``original.bin`` the first time). Anything else is kept under ``backups/`` marked as rejected."""
    with lock():
        if port.flash_size != FLASH_SIZE:
            raise OperationError("unsupported_flash", f"unexpected flash size {port.flash_size}")
        raw = port.read(0, port.flash_size, lambda done, total: _emit(progress, stage="read", done=done, total=total))
        if len(raw) != port.flash_size or port.read(0, port.flash_size) != raw:
            raise OperationError("unstable_backup", "two full reads of the flash differ")
        img = FlashImage(raw, port.chip_key)                    # validates layout, bounds and key
        problems = img.validate()
        first = not (home() / Device.dirname(port.flash_id, port.chip_key) / "original.bin").exists()
        if first and problems:
            raise OperationError("invalid_checksums", f"invalid checksums in the first full backup: {problems}")
        dev = Device.open_or_create(port.flash_id, port.chip_key, port.flash_size)
        if not first:
            orig = dev.image("original")
            foreign = _foreign_changes(orig, img)
            if foreign:
                problems.append("the firmware differs from the original backup at "
                                + ", ".join(hex(s) for s in foreign[:8]))
        prev = dev.raw("current") if (dev.path / "current.bin").exists() else None
        accepted = not problems
        path = dev.add_backup(raw, accept=accepted, note="; ".join(problems))
        diff = changed_sectors(prev, raw) if prev else []
        unexpected = [s for s in diff if not img.app_end <= s < 0xFD000]
        return BackupResult(dev, path, first, diff, unexpected, problems, accepted)


# ------------------------------------------------------------------------------------- plan
@dataclass
class Plan:
    sectors: list[int]
    changes: list[dict]
    problems: list[str]


def plan(dev: Device) -> Plan:
    if not dev.has_pending():
        raise OperationError("nothing_pending", "no pending changes")
    return _plan(dev.image("current"), dev.image("pending"), dev.image("original"))


def _plan(cur: FlashImage, pend: FlashImage, orig: FlashImage) -> Plan:
    sectors = changed_sectors(bytes(cur.logical), bytes(pend.logical))
    changes: list[dict] = []
    a = cfgtool.get_bt_name(cfgtool.parse(cur.resource_bytes("cfg_tool.bin")))
    b = cfgtool.get_bt_name(cfgtool.parse(pend.resource_bytes("cfg_tool.bin")))
    if a != b:
        changes.append({"kind": "name", "from": a, "to": b})
    before = {t["name"]: t for t in tones.list_tones(cur, orig)}
    for t in tones.list_tones(pend, orig):
        if t.get("db_vs_original") is None:
            continue
        b = before[t["name"]]
        if (b.get("sound"), b.get("db_vs_original")) != (t["sound"], t["db_vs_original"]):
            changes.append({"kind": "tone", "name": t["name"], "from": b["db_vs_original"], "to": t["db_vs_original"],
                            "sound_from": b["sound"], "sound_to": t["sound"]})
    ea, eb = cur.resource_bytes("eq_cfg_hw.bin"), pend.resource_bytes("eq_cfg_hw.bin")
    for alias, g in effects.EQ_ALIASES.items():
        try:
            if effects.read_eq(ea, g) != effects.read_eq(eb, g):
                changes.append({"kind": "eq", "module": alias})
        except KeyError:
            pass
    return Plan(sectors, changes, pend.validate())


def _layout_signature(image: FlashImage) -> tuple:
    layout = image.layout
    entries = [*layout.app_dir, layout.tone_dir, *layout.tones, *layout.resources]
    return layout.app_end, [
        (e.name, e.address, e.base, e.offset, e.size, e.attr, e.reserved, e.last) for e in entries
    ]


def _foreign_changes(orig: FlashImage, img: FlashImage) -> list[int]:
    """Sectors of the firmware area (below VM) that differ from the factory reference outside the
    editable sectors: these never change through XSPtune."""
    editable = orig.layout.editable_sectors()
    return [s for s in changed_sectors(bytes(orig.logical), bytes(img.logical))
            if s < orig.app_end and s not in editable] + (
        [] if _layout_signature(orig) == _layout_signature(img) else [APP_BASE])


def _verify_editable_changes(cur: FlashImage, pend: FlashImage, orig: FlashImage) -> None:
    signature = _layout_signature(orig)
    if _layout_signature(cur) != signature or _layout_signature(pend) != signature:
        raise OperationError("outside_editable", "the firmware directory differs from the original backup")
    end = 0
    for start, stop in orig.layout.editable_spans():
        if cur.logical[end:start] != pend.logical[end:start]:
            raise OperationError("outside_editable", "changes outside tones/config/EQ")
        end = stop
    if cur.logical[end:] != pend.logical[end:]:
        raise OperationError("outside_editable", "changes outside tones/config/EQ")


def writable_sectors(orig: FlashImage) -> set[int]:
    """The memory map writes are checked against: editable sectors of the validated factory reference,
    never the boot area or the application directory sector, never VM or beyond."""
    return {s for s in orig.layout.editable_sectors() if APP_BASE + SECTOR <= s and s + SECTOR <= orig.app_end}


# ------------------------------------------------------------------------------------- apply
@dataclass
class ApplyResult:
    written: list[int]
    skipped: list[int]


def apply(dev: Device, port: FlashPort, progress: Progress = None, note: str = "apply") -> ApplyResult:
    """Write ``pending.bin`` to the speaker, sector by sector, with full verification.

    ``current.bin``, ``pending.bin`` and ``original.bin`` are read once, checked, and those bytes are used
    for the whole run. Before the first erase: the staged image may differ from current only inside the
    writable sectors of the factory reference; the speaker must be the same unit (chip key, flash ID and
    size, boot area and application directory); every planned sector is read twice and must equal
    current.bin (or already the staged data, or be the sector an interrupted run left half-written).
    Per sector: erase -> must read back as 0xFF -> write -> read twice, both must equal the staged data ->
    current.bin is updated. The sector being written is recorded as ``in_progress`` first, and every run
    (finished or not) is logged in the device history, so an interrupted run can always resume.
    """
    with lock():
        if not dev.has_pending():
            raise OperationError("nothing_pending", "no pending changes")
        cur, pend, orig = dev.raw("current"), dev.raw("pending"), dev.raw("original")
        cur_image, pend_image, orig_image = (FlashImage(cur, dev.chip_key), FlashImage(pend, dev.chip_key),
                                             FlashImage(orig, dev.chip_key))
        if _foreign_changes(orig_image, cur_image):
            raise OperationError("outside_editable", "current.bin differs from the original outside tones/config/EQ")
        _verify_editable_changes(cur_image, pend_image, orig_image)
        p = _plan(cur_image, pend_image, orig_image)
        if p.problems:
            raise OperationError("invalid_checksums", f"invalid checksums in the staged image: {p.problems}")
        allowed = writable_sectors(orig_image)
        outside = [s for s in p.sectors if s not in allowed]
        if outside:
            raise OperationError("outside_editable", f"sectors outside the editable area: {[hex(s) for s in outside]}")
        if (port.chip_key != dev.chip_key or port.flash_id != int(dev.meta["flash_id"], 16)
                or port.flash_size != len(cur)):
            raise OperationError("wrong_device", "the connected speaker is not the one in this workspace")
        head = APP_BASE + SECTOR
        if port.read(0, head) != cur[:head] or port.read(0, head) != cur[:head]:
            raise OperationError("wrong_device", "boot area or application directory differ from this workspace")
        interrupted = set(dev.meta.get("in_progress", []))

        def read_expected(s: int, want: bytes, start: bytes) -> bytes:
            now = port.read(s, SECTOR)
            if len(now) != SECTOR or now != port.read(s, SECTOR):
                raise OperationError("unstable_read", f"unstable reads at {s:#x}", s)
            if now not in (want, start) and f"{s:#x}" not in interrupted:
                raise OperationError("mismatch", f"sector {s:#x} does not match the last backup", s)
            return now

        for s in p.sectors:                                  # all of them before the first erase
            read_expected(s, pend[s:s + SECTOR], cur[s:s + SECTOR])
        written: dict[int, bytes] = {}
        result = ApplyResult([], [])
        port.allow_writes(p.sectors)
        try:
            for n, s in enumerate(p.sectors, 1):
                want, start = pend[s:s + SECTOR], cur[s:s + SECTOR]
                now = read_expected(s, want, start)
                if now == want:
                    written[s] = want
                    dev.commit(written, cur)
                    if f"{s:#x}" in dev.meta.get("in_progress", []):
                        dev.meta["in_progress"] = []
                        dev.save_meta()
                    result.skipped.append(s)
                    _emit(progress, stage="sector", index=n, total=len(p.sectors), address=s, status="skipped")
                    continue
                dev.meta["in_progress"] = [f"{s:#x}"]          # a retry may rewrite this sector whatever it holds
                dev.save_meta()
                _emit(progress, stage="erase", index=n, total=len(p.sectors), address=s)
                port.erase_sector(s)
                if port.read(s, SECTOR) != b"\xff" * SECTOR:
                    raise OperationError("erase_no_effect", f"erase had no effect at {s:#x}", s)
                port.write_sector(s, want)
                if not (port.read(s, SECTOR) == want == port.read(s, SECTOR)):
                    raise OperationError("verify_failed", f"verification failed at {s:#x}", s)
                written[s] = want
                dev.commit(written, cur)
                dev.meta["in_progress"] = []
                dev.save_meta()
                result.written.append(s)
                _emit(progress, stage="sector", index=n, total=len(p.sectors), address=s, status="written")
        except BaseException as exc:
            dev.log({"note": note, "result": "interrupted", "error": f"{type(exc).__name__}: {exc}",
                     "sectors": [f"{a:#x}" for a in result.written],
                     "in_progress": list(dev.meta.get("in_progress", []))})
            raise
        finally:
            try:
                port.allow_writes(())
            except Exception:  # noqa: BLE001 - the connection may be gone; the filter dies with it
                pass
        new = dev.raw("current")
        dev.log({"note": note, "result": "done", "sectors": [f"{a:#x}" for a in result.written],
                 "current_sha256": sha256(new)})
        return result


# ------------------------------------------------------------------------------------- adopt
def adopt_original(dev: Device, raw: bytes) -> None:
    with lock():
        old = FlashImage(raw, dev.chip_key)
        cur = dev.image("current")
        if _layout_signature(old) != _layout_signature(cur):
            raise OperationError("wrong_device", "the file's firmware directory differs from this speaker")
        editable, vm = cur.layout.editable_sectors(), range(cur.app_end, 0xFD000)
        diff = [s for s in changed_sectors(raw, cur.to_raw()) if s not in editable and s not in vm]
        if diff:
            raise OperationError("wrong_device", f"the file differs from this speaker outside tones/config/EQ: {[hex(s) for s in diff][:8]}")
        if old.validate():
            raise OperationError("invalid_checksums", f"invalid checksums in the file: {old.validate()}")
        dev._write("original.bin", raw)
        dev.save_meta()


# ------------------------------------------------------------------------------------- modes
def enter_maintenance(port: str | None = None, libusb: str | None = None, wait: float = 20.0) -> str:
    """Make sure the USB loader is present. Returns "already" or "switched". No privileges needed."""
    import time
    from .transport import serial_cfg
    from .transport.uboot import loader_present
    if loader_present(libusb):
        return "already"
    try:
        ports = serial_cfg.find_ports()
    except RuntimeError:
        ports = []
    if not port and not ports:
        raise OperationError("not_found", "speaker not connected")
    with serial_cfg.CfgClient(port or ports[0]) as c:
        sdk = c.basic_info()["sdk"]
        if not sdk.startswith("JL701N"):
            raise OperationError("unsupported_firmware", f"unsupported firmware {sdk!r}")
        c.enter_maintenance()
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        time.sleep(0.5)
        if loader_present(libusb):
            return "switched"
    raise OperationError("switch_failed", "the speaker did not switch to maintenance mode")
