"""Commands that talk to the speaker: status, maintenance, backup, apply, doctor."""
from __future__ import annotations

import os
import sys

from .. import operations
from ..i18n import _
from ..workspace import Device
from . import common
from .common import out


def cmd_status(args):
    from ..transport import serial_cfg
    from ..transport.uboot import loader_present
    try:
        ports = serial_cfg.find_ports()
    except RuntimeError as exc:
        ports = []
        out(str(exc))
    if ports:
        out(_("Normal mode: {ports}").format(ports=", ".join(ports)))
        with serial_cfg.CfgClient(ports[0]) as c:
            info = c.basic_info()
        out(_("  firmware {sdk} · build {build} · protocol {protocol}").format(
            sdk=info["sdk"], build=info["build_id"], protocol=info["protocol"]))
    elif loader_present(args.libusb):
        out(_("Maintenance mode: speaker ready (BR28, 4c4a:3442)."))
    else:
        out(common.not_found())


def cmd_maintenance(args):
    from ..transport import serial_cfg
    from ..transport.uboot import loader_present
    if loader_present(args.libusb):
        out(_("Already in maintenance mode."))
        return
    ports = serial_cfg.find_ports()
    if not ports:
        raise SystemExit(common.not_found())
    common.switch_and_wait(args, args.port or ports[0])
    out(_("To leave it: unplug the cable, wait about 10 seconds and turn the speaker on with its power button."))


def cmd_backup(args):
    out(_("Backing up the whole flash memory (read-only, about a minute)."))
    common.ensure_maintenance(args)
    port = common.open_port(args)
    last = [-1]

    def progress(ev):
        pct = ev["done"] * 100 // ev["total"]
        if pct // 10 != last[0]:
            last[0] = pct // 10
            out(_("  reading… {pct}%").format(pct=pct))
    try:
        r = operations.backup(port, progress)
    except operations.OperationError as exc:
        raise SystemExit(common.explain(exc))
    finally:
        port.close()
    if not r.accepted:
        out(_("The copy was saved as {path}, but it was not accepted as the speaker's current state: {problems}").format(
            path=r.path, problems="; ".join(r.problems)))
        out(_("If a write was interrupted, run `xsptune apply --yes` to finish it, then make a new backup."))
        out(common.leave())
        raise SystemExit(1)
    out(_("Backup saved: {path}").format(path=r.path))
    if r.first:
        out(_("This is the first backup: kept as your factory reference (original.bin). Keep it private."))
    elif r.unexpected_sectors:
        out(_("Note: the flash changed outside the settings area since the last backup: {sectors}").format(
            sectors=", ".join(hex(s) for s in r.unexpected_sectors)))
    out(common.leave())
    out(_("Next: `xsptune show` to see the current settings."))


def cmd_apply(args):
    from .edit import summary
    dev = Device.select(args.device)
    try:
        summary(dev)
    except operations.OperationError as exc:
        raise SystemExit(common.explain(exc))
    if not args.yes:
        if not sys.stdin.isatty():
            raise SystemExit(_("Not a terminal: re-run with --yes to confirm."))
        answer = input(_("Write these changes to the speaker? [y/N] ")).strip().lower()
        if answer not in ("y", "yes", _("y"), _("yes")):
            raise SystemExit(_("Cancelled. Nothing was written; the changes are still staged."))
    common.ensure_maintenance(args)
    port = common.open_port(args)

    def progress(ev):
        if ev["stage"] != "sector":
            return
        text = _("already up to date") if ev["status"] == "skipped" else _("written and verified")
        out(f"  [{ev['index']}/{ev['total']}] {ev['address']:#x} {text}")
    try:
        operations.apply(dev, port, progress, args.note or "apply")
    except operations.OperationError as exc:
        raise SystemExit(common.explain(exc))
    finally:
        port.close()
    out(_("All changes written and verified."))
    out(common.leave())


def cmd_doctor(args):
    """Check everything xsptune needs and say how to fix what is missing."""
    import platform

    from .. import privileged
    from ..transport import serial_cfg
    from ..transport.uboot import LoaderError, _load_libusb, loader_present
    from ..workspace import home
    ok_all = True

    def check(ok: bool, label: str, fix: str = "") -> None:
        nonlocal ok_all
        ok_all &= ok
        out(f"  {'✓' if ok else '✗'} {label}" + ("" if ok or not fix else f"\n      → {fix}"))

    out(_("xsptune doctor · {system} {release} · Python {py}").format(
        system=platform.system(), release=platform.release(), py=platform.python_version()))
    check(sys.version_info >= (3, 11), _("Python 3.11 or newer"), _("install a newer Python"))
    try:
        import serial  # noqa: F401
        check(True, _("pyserial installed"))
    except ImportError:
        check(False, _("pyserial installed"), "pip install pyserial")
    try:
        _load_libusb(args.libusb)
        check(True, _("libusb available (needed for backup and apply)"))
    except LoaderError:
        fix = {"darwin": "brew install libusb", "win32": _("put libusb-1.0.dll next to Python or on PATH")}.get(
            sys.platform, "sudo apt install libusb-1.0-0")
        check(False, _("libusb available (needed for backup and apply)"), fix)
    if sys.platform.startswith("linux"):
        check(os.path.exists("/etc/udev/rules.d/60-xsptune.rules") or os.geteuid() == 0
              or privileged.needs_helper(), _("USB permissions (udev rule or USB helper)"), _("see docs/platforms.md"))
    if privileged.needs_helper():
        try:
            python = privileged.find_python()
            check(True, _("system-protected Python for the USB helper: {path}").format(path=python))
            out("  · " + (_("USB helper installed: {path}") if privileged.installed(python) else
                          _("USB helper will be installed in {path} the first time you back up or write "
                            "(asks for your password)")).format(path=privileged.install_dir()))
        except privileged.HelperUnavailable as exc:
            check(False, _("system-protected Python for the USB helper"), str(exc))
    if sys.platform == "win32":
        out("  · " + _("Windows: maintenance mode needs the WinUSB driver for 4c4a:3442 (Zadig). Experimental."))
    cached = (home() / "br28loader.bin").exists()
    out("  · " + (_("maintenance program cached") if cached else _("maintenance program will be downloaded on first use")))
    try:
        ports = serial_cfg.find_ports()
    except RuntimeError:
        ports = []
    present = loader_present(args.libusb)
    check(bool(ports) or present, _("speaker connected") + (f" ({_('maintenance mode') if present else ports[0]})" if ports or present else ""),
          common.not_found())
    try:
        dev = Device.select(args.device)
        check(True, _("workspace with {n} backup(s): {path}").format(n=len(dev.meta["backups"]), path=dev.path))
    except RuntimeError:
        check(False, _("workspace with a backup"), _("run `xsptune backup`"))
    out("")
    out(_("Everything looks ready.") if ok_all else _("Fix the items marked ✗ and run `xsptune doctor` again."))
