"""`xsptune` without arguments: where you are and what to do next."""
from __future__ import annotations

from .. import __version__
from ..i18n import _
from ..workspace import Device
from .common import out


def cmd_guide(args):
    from ..transport import serial_cfg
    from ..transport.uboot import loader_present
    out(_("xsptune {version} — tune your Xiaomi Sound Pocket").format(version=__version__))
    out("")
    try:
        ports = serial_cfg.find_ports()
    except RuntimeError:
        ports = []
    if loader_present(args.libusb):
        mode = _("maintenance mode")
    else:
        mode = _("connected (normal mode)") if ports else _("not connected")
    out(_("Speaker: {mode}").format(mode=mode))
    try:
        dev = Device.select(args.device)
    except RuntimeError:
        out(_("Backup:  none yet"))
        out("")
        out(_("Start here: connect the speaker, turn it on and run `xsptune backup`."))
        return
    out(_("Backup:  {n} saved in {path}").format(n=len(dev.meta["backups"]), path=dev.path))
    out(_("Pending: {state}").format(state=_("yes") if dev.has_pending() else _("no changes")))
    out("")
    if dev.has_pending():
        out(_("Next: `xsptune plan` to review, `xsptune apply` to write, `xsptune discard` to drop them."))
        return
    out(_("Things you can do:"))
    out("  xsptune show                 " + _("see tones, name and EQ"))
    out("  xsptune tones -12            " + _("make every prompt tone 12 dB quieter than the original"))
    out('  xsptune name "My speaker"    ' + _("rename it"))
    out("  xsptune reset all            " + _("go back to the factory settings"))
    out("  xsptune language             " + _("change the interface language"))
    out(_("Then `xsptune apply` writes the changes."))


def cmd_language(args):
    from .. import i18n
    if args.code:
        if args.code.lower() == "auto":
            i18n.set_language(None)
            i18n.save_language(None)
            code = i18n.language()
            out(_("Language now follows the system: {name}.").format(name=i18n.name(code)))
            return
        code = i18n.match(args.code)
        if not code:
            raise ValueError(_("unknown language {code!r}. Available: {codes}").format(
                code=args.code, codes=", ".join(i18n.available())))
        i18n.set_language(None)
        i18n.save_language(code)
        out(_("Language saved: {name}. It will be used from now on.").format(name=i18n.name(code)))
        return
    code, source = i18n.resolve()
    sources = {"option": _("chosen with --lang"), "env": _("from XSPTUNE_LANG"),
               "saved": _("saved setting"), "system": _("system language")}
    out(_("Language: {name} ({code}) · {source}").format(name=i18n.name(code), code=code, source=sources[source]))
    out("")
    out(_("Available languages:"))
    for c in i18n.available():
        out(f"  {'●' if c == code else ' '} {c:<3} {i18n.name(c)}")
    out("")
    out(_("Choose one with `xsptune language <code>`; `xsptune language auto` follows the system again."))
