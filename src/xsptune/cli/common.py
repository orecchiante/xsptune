"""Helpers shared by all commands: output, the connection to the speaker, mode switching and error messages."""
from __future__ import annotations

import sys
import time

from .. import loaderblob
from ..i18n import _
from ..workspace import home

DEVICE_PROFILE = {"flash_id": 0x856014, "sdk_prefix": "JL701N"}


def out(msg: str = "") -> None:
    # While the USB helper runs, sudo (use_pty) keeps the terminal in raw mode, where "\n" does not
    # return to the first column: end lines with "\r\n" on a terminal (identical in normal mode).
    stream = sys.stdout
    if stream.isatty():
        stream.write(msg.replace("\n", "\r\n") + "\r\n")
        stream.flush()
    else:
        print(msg, flush=True)


def not_found() -> str:
    return _("Speaker not found. Connect it to this computer with a USB data cable and turn it on "
             "(hold the power button until it lights up), then run the command again.")


def leave() -> str:
    return _("Now unplug the cable, wait about 10 seconds and turn the speaker on with its power button.")


def switch_and_wait(args, port: str) -> None:
    from ..transport import serial_cfg
    from ..transport.uboot import loader_present
    with serial_cfg.CfgClient(port) as c:
        info = c.basic_info()
        if not info["sdk"].startswith(DEVICE_PROFILE["sdk_prefix"]):
            raise SystemExit(_("Unexpected firmware {sdk!r}: xsptune does not support this device.").format(sdk=info["sdk"]))
        c.enter_maintenance()
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        time.sleep(0.5)
        if loader_present(args.libusb):
            out(_("Maintenance mode active."))
            return
    raise SystemExit(_("The speaker did not switch to maintenance mode. Unplug it, wait 10 seconds, "
                       "reconnect it and try again."))


def ensure_maintenance(args) -> None:
    """Make sure the USB loader is present, switching the speaker over if it is in normal mode."""
    from ..transport import serial_cfg
    from ..transport.uboot import loader_present
    if loader_present(args.libusb):
        return
    try:
        ports = serial_cfg.find_ports()
    except RuntimeError:
        ports = []
    if not ports:
        raise SystemExit(not_found())
    out(_("Switching the speaker to maintenance mode…"))
    switch_and_wait(args, args.port or ports[0])


def open_port(args):
    """Connect to the speaker in maintenance mode.

    Where raw USB needs root (macOS, Linux without the udev rule) only XSPtune's USB helper is started
    with ``sudo``, in this terminal; this command, its files and its output stay with your account."""
    from .. import privileged
    from ..transport.uboot import Loader
    if privileged.under_sudo():
        raise SystemExit(_("Run XSPtune without sudo: it asks for your password itself, only for its USB helper."))
    blob = loaderblob.get(home(), args.loader)
    if privileged.needs_helper():
        try:
            ld = privileged.connect_cli(
                blob, args.libusb, out, prompt=_("Password:") + " ",
                intro=_("Your computer password is needed to communicate with the speaker over USB "
                        "(only XSPtune's small USB helper runs with administrator rights)."),
                install_note=_("First, XSPtune's USB helper will be installed in {path}."),
                failed=_("The authorization did not complete. Nothing was read or written."))
        except privileged.HelperUnavailable as exc:
            raise SystemExit(str(exc))
    else:
        ld = Loader(blob, loaderblob.SHA256, args.libusb)
    out(_("Connected to the speaker in maintenance mode · flash {fid:#08x} ({kib} KiB)").format(fid=ld.flash_id, kib=ld.flash_size // 1024))
    if ld.flash_id != DEVICE_PROFILE["flash_id"]:
        out(_("Warning: this flash memory has not been tested with xsptune."))
    return ld


def explain(exc) -> str:
    texts = {
        "nothing_pending": _("Nothing to apply. Stage a change first, for example `xsptune tones -12`."),
        "outside_editable": _("Refusing: the staged image changes memory that xsptune never writes."),
        "invalid_checksums": _("Refusing: the staged image has invalid checksums."),
        "wrong_device": _("This is not the speaker saved in your workspace. Connect the right one or use --device."),
        "unstable_read": _("Unstable USB connection; stopped before writing. Try another cable or port."),
        "mismatch": _("The speaker changed since your last backup. Run `xsptune backup`, then `xsptune apply` again."),
        "erase_no_effect": _("The speaker ignored the erase command; stopped (that part of the memory is unchanged)."),
        "verify_failed": _("A write could not be verified. Keep the speaker connected and run `xsptune apply` again "
                           "to finish: it resumes where it stopped."),
        "unstable_backup": _("Two reads differed; the backup was discarded. Try another cable or port."),
        "unsupported_flash": _("This flash memory size is not supported by XSPtune. Nothing was saved."),
    }
    where = _(" (sector {sector:#x})").format(sector=exc.sector) if getattr(exc, "sector", None) is not None else ""
    return texts.get(exc.code, str(exc)) + where
