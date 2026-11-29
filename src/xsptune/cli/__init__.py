"""Command-line interface. Run ``xsptune`` (no arguments) for guidance or ``xsptune --help``."""
from __future__ import annotations

import argparse
import os
import sys

from .. import __version__, effects
from ..i18n import _, set_language
from . import device, edit, guide

# Exit codes (stable, for scripts and agents): 0 ok · 1 error · 2 usage error (argparse)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="xsptune", description=_(
        "Customize the prompt tones, Bluetooth name and equalizer of the Xiaomi Sound Pocket (MDZ-37-DB) speaker."))
    p.add_argument("--version", action="version", version=f"xsptune {__version__}")
    p.add_argument("--device", help=_("workspace name (<flash_id>-<chip_key>) when several exist"))
    p.add_argument("--loader", help=_("path to br28loader.bin instead of downloading it"))
    p.add_argument("--libusb", help=_("path to the libusb-1.0 library"))
    p.add_argument("--port", help=_("serial port (normal mode)"))
    p.add_argument("--lang", metavar="CODE", help=_("interface language for this run, e.g. es, fr, zh (see `xsptune language`)"))
    p.set_defaults(func=guide.cmd_guide)
    sub = p.add_subparsers(dest="cmd", metavar="command")

    sub.add_parser("status", help=_("detect the speaker and its mode")).set_defaults(func=device.cmd_status)
    sub.add_parser("doctor", help=_("check that everything needed is installed and connected")).set_defaults(func=device.cmd_doctor)
    sub.add_parser("backup", help=_("save a full backup of the speaker (asks for your password)")).set_defaults(func=device.cmd_backup)
    s = sub.add_parser("apply", help=_("write the staged changes to the speaker (asks for confirmation and your password)"))
    s.add_argument("--yes", action="store_true", help=_("do not ask for confirmation (for scripts and agents)"))
    s.add_argument("--note", help=_("note stored in the device history"))
    s.set_defaults(func=device.cmd_apply)
    sub.add_parser("maintenance", help=_("switch to maintenance mode (backup and apply do it for you)")).set_defaults(func=device.cmd_maintenance)

    s = sub.add_parser("show", help=_("show tones, config and EQ (offline)"))
    s.add_argument("what", nargs="?", default="all", choices=["all", "tones", "config", "eq"])
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=edit.cmd_show)
    s = sub.add_parser("tones", help=_("stage a tone level relative to the original"))
    s.add_argument("db", type=float, help=_("level in dB, multiple of 1.5 and <= 0 (e.g. -12)"))
    s.add_argument("--only", nargs="+", metavar="NAME", help=_("tone file names, e.g. power_on.mp3"))
    s.set_defaults(func=edit.cmd_tones)
    s = sub.add_parser("sounds", help=_("stage a sound for the tones: the factory one or one of XSPtune's sets"))
    s.add_argument("sound", help=_("`original`, or a set key from `xsptune sets list`"))
    s.add_argument("--only", nargs="+", metavar="NAME", help=_("tone file names, e.g. power_on.mp3"))
    s.set_defaults(func=edit.cmd_sounds)
    s = sub.add_parser("sets", help=_("sound sets: make, import, list or remove (`xsptune sets guide`)"))
    sets = s.add_subparsers(dest="action", required=True, metavar="ACTION")
    a = sets.add_parser("list", help=_("list sound sets and the sets folder"))
    a.set_defaults(func=edit.cmd_sets_list)
    a = sets.add_parser("guide", help=_("print the guide to make sets (for you or an AI agent)"))
    a.set_defaults(func=edit.cmd_sets_guide)
    a = sets.add_parser("folder", help=_("print the sets folder (new sets there show up in the app)"))
    a.set_defaults(func=edit.cmd_sets_folder)
    a = sets.add_parser("design", help=_("synthesise a set from a JSON recipe (needs lame and ffmpeg)"))
    a.add_argument("recipe")
    a.add_argument("--out", help=_("output folder (default: the sets folder)"))
    a.set_defaults(func=edit.cmd_sets_design)
    a = sets.add_parser("convert", help=_("make a set from your audio files (needs lame and ffmpeg)"))
    a.add_argument("--name", required=True, help=_("set name shown in XSPtune (1-40 characters)"))
    a.add_argument("--author")
    a.add_argument("--credits", help=_("credits for third-party material and its licence"))
    a.add_argument("--readme", help=_("a README.md to keep with the set"))
    a.add_argument("--out", help=_("output folder (default: the sets folder)"))
    a.add_argument("tones", nargs="+", metavar="TONE=FILE")
    a.set_defaults(func=edit.cmd_sets_convert)
    a = sets.add_parser("import", help=_("import a set folder or .zip; without a path, "
                                         "import new sets and update changed ones in the sets folder"))
    a.add_argument("target", nargs="?")
    a.add_argument("--replace", action="store_true", help=_("replace an imported set with the same name"))
    a.set_defaults(func=edit.cmd_sets_import)
    a = sets.add_parser("remove", help=_("remove an imported set"))
    a.add_argument("target", metavar="KEY")
    a.set_defaults(func=edit.cmd_sets_remove)
    s = sub.add_parser("name", help=_("stage a new Bluetooth name (1-31 bytes)"))
    s.add_argument("name")
    s.set_defaults(func=edit.cmd_name)
    s = sub.add_parser("eq", help=_("stage EQ changes"))
    s.add_argument("module", choices=sorted(effects.EQ_ALIASES))
    s.add_argument("--global", dest="global_gain", type=float, help=_("global gain in dB"))
    s.add_argument("--band", action="append", metavar="N:DB", help=_("band gain, e.g. 3:-2"))
    s.set_defaults(func=edit.cmd_eq)
    s = sub.add_parser("reset", help=_("stage a return to the original for some or all settings"))
    s.add_argument("what", choices=["all", "tones", "name", "eq"])
    s.set_defaults(func=edit.cmd_reset)
    sub.add_parser("plan", help=_("list pending changes and the sectors to write")).set_defaults(func=edit.cmd_plan)
    sub.add_parser("discard", help=_("drop pending changes")).set_defaults(func=edit.cmd_discard)
    s = sub.add_parser("language", help=_("show or choose the interface language"))
    s.add_argument("code", nargs="?", help=_("language code to save, or 'auto' to follow the system"))
    s.set_defaults(func=guide.cmd_language)
    sub.add_parser("gui", help=_("open the graphical interface (needs: pip install 'xsptune[gui]')")).set_defaults(func=_gui)
    s = sub.add_parser("adopt-original", help=_("use an older full backup as the factory reference"))
    s.add_argument("file")
    s.set_defaults(func=edit.cmd_adopt_original)
    return p


def _gui(args):
    try:
        from ..gui.app import main as gui_main
    except ImportError as exc:
        raise RuntimeError(_("the GUI needs PySide6: pip install 'xsptune[gui]'")) from exc
    gui_main()


def _early_lang(argv) -> None:
    """Apply --lang before the parser is built, so --help is translated too."""
    argv = list(sys.argv[1:] if argv is None else argv)
    for i, arg in enumerate(argv):
        if arg == "--lang" and i + 1 < len(argv):
            set_language(argv[i + 1])
        elif arg.startswith("--lang="):
            set_language(arg.split("=", 1)[1])


def main(argv=None) -> int:
    _early_lang(argv)
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except BrokenPipeError:
        sys.stdout = open(os.devnull, "w")
        return 0
    except (RuntimeError, ValueError, KeyError, OSError) as exc:
        print(_("error: {message}").format(message=exc), file=sys.stderr)
        return 1
    return 0
