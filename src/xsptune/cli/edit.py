"""Offline commands: inspect and stage changes (no speaker needed)."""
from __future__ import annotations

import json
import os

from .. import cfgtool, edits, effects, operations, tones, tonesets
from ..i18n import _
from ..workspace import Device
from .common import out


def _images(args):
    dev = Device.select(args.device)
    return dev, dev.image("original"), dev.working()


def _next(dev) -> None:
    if dev.has_pending():
        out(_("Next: `xsptune plan` to review, then `xsptune apply` to write."))
    else:
        out(_("No changes pending: the speaker already has these settings."))


def summary(dev) -> None:
    p = operations.plan(dev)
    out(_("Pending changes:"))
    for c in p.changes:
        if c["kind"] == "name":
            out("  • " + _("Bluetooth name: {old!r} -> {new!r}").format(old=c["from"], new=c["to"]))
        elif c["kind"] == "tone":
            line = _("tone {name}: {old:+.1f} -> {new:+.1f} dB").format(name=c["name"], old=c["from"], new=c["to"])
            if c.get("sound_from") != c.get("sound_to"):
                line += " · " + _("sound {old} -> {new}").format(old=c["sound_from"], new=c["sound_to"])
            out("  • " + line)
        elif c["kind"] == "eq":
            out("  • " + _("EQ {module}: changed (see `xsptune show eq`)").format(module=c["module"]))
    status = _("all checksums valid") if not p.problems else _("PROBLEMS: {problems}").format(problems=", ".join(p.problems))
    count = _("1 memory sector of 4 KiB to write") if len(p.sectors) == 1 else \
        _("{n} memory sectors of 4 KiB to write").format(n=len(p.sectors))
    out("  " + count + " · " + status)
    if p.problems:
        raise SystemExit(_("Refusing to continue with invalid checksums."))


def cmd_show(args):
    dev, orig, img = _images(args)
    data = {}
    if args.what in ("all", "tones"):
        data["tones"] = tones.list_tones(img, orig)
    if args.what in ("all", "config"):
        data["config"] = cfgtool.describe(cfgtool.parse(img.resource_bytes("cfg_tool.bin")))
    if args.what in ("all", "eq"):
        blob = img.resource_bytes("eq_cfg_hw.bin")
        data["eq"] = {}
        for alias, g in effects.EQ_ALIASES.items():
            try:
                data["eq"][alias] = effects.read_eq(blob, g)
            except KeyError:
                pass
    if args.json:
        print(json.dumps(data, indent=1, ensure_ascii=False))
        return
    which = _("pending changes") if dev.has_pending() else _("current speaker contents")
    out(_("Device {name} · showing {which}").format(name=dev.path.name, which=which))
    other = [t["name"] for t in data.get("tones", []) if "db_vs_original" not in t]
    for t in data.get("tones", []):
        if "db_vs_original" in t:
            out("  " + _("tone  {name:<16} {db:+.1f} dB · sound {sound}").format(
                name=t["name"], db=t["db_vs_original"], sound=t.get("sound", "original")))
    if other:
        out("  " + _("tone  (not adjustable: {names})").format(names=", ".join(other)))
    for k, v in data.get("config", {}).items():
        note = "   " + _("(ignored by this firmware)") if k in cfgtool.IGNORED_BY_FIRMWARE else ""
        out(f"  cfg   {k:<16} {v}{note}")
    for alias, eq in data.get("eq", {}).items():
        out("  " + _("EQ    {alias:<5} global {gain:+.1f} dB").format(alias=alias, gain=eq["global_gain_db"]))
        for b in eq["bands"]:
            if b["type"] in ("highpass_adv", "lowpass_adv") and not b["enabled"]:
                continue
            out(f"          {_('band')} {b['band']:<2} {b['type']:<10} {b['freq_hz']:>6} Hz  {b['gain_db']:+5.1f} dB  Q {b['q']}")


def cmd_tones(args):
    dev = Device.select(args.device)
    changed = edits.set_tones(dev, args.db, args.only)
    which = ", ".join(args.only) if args.only else _("all adjustable tones")
    if changed:
        out(_("Staged: {which} at {db:+.1f} dB vs the original.").format(which=which, db=args.db))
    else:
        out(_("Nothing new: {which} already at {db:+.1f} dB.").format(which=which, db=args.db))
    _next(dev)


def cmd_sounds(args):
    dev = Device.select(args.device)
    changed = edits.set_sound(dev, args.sound, args.only)
    which = ", ".join(args.only) if args.only else _("all adjustable tones")
    if changed:
        out(_("Staged: sound {sound} for {n} tone(s) (levels kept).").format(sound=args.sound, n=len(changed)))
    else:
        out(_("No change: {sound} is already selected for {which}.").format(which=which, sound=args.sound))
    _next(dev)


def cmd_sets_list(args):
    for key in tonesets.available():
        name = tonesets.title(key) or key
        tones_in = sum(tonesets.sound(key, f"{t}.mp3") is not None for t in tonesets.FRAMES)
        kind = _("imported") if tonesets.is_user(key) else _("built in")
        about = tonesets.info(key)
        by = " · " + _("by {author}").format(author=about["author"]) if about.get("author") else ""
        out(f"  {key:<24} {name}{by}  ({kind}, {tones_in}/{len(tonesets.FRAMES)})")
        if about.get("credits"):
            out("      " + _("Credits: {credits}").format(credits=about["credits"]))
    out(_("Sets folder: {path}").format(path=tonesets.inbox_dir()))
    for p in tonesets.pending_imports():
        out("  " + _("{status}: {name} ({path})").format(status=p["status"], name=p["name"], path=p["path"]))


def cmd_sets_guide(args):
    print(tonesets.guide())


def cmd_sets_folder(args):
    folder = tonesets.inbox_dir()
    folder.mkdir(parents=True, exist_ok=True)
    print(folder)


def _make(fn, *a, **k):
    from .. import setmaker
    try:
        return fn(setmaker)(*a, **k)
    except setmaker.SetMakerError as exc:
        raise SystemExit(str(exc))
    except tonesets.SetError as exc:
        raise SystemExit("\n".join(exc.problems))


def cmd_sets_design(args):
    _make(lambda m: m.design, args.recipe, args.out)


def cmd_sets_convert(args):
    pairs = {}
    for spec in args.tones:
        tone, _sep, file = spec.partition("=")
        if not file:
            raise SystemExit(_("{spec!r}: use TONE=FILE").format(spec=spec))
        pairs[tone] = file
    _make(lambda m: m.convert, args.name, pairs, args.author, args.out, credits=args.credits, readme=args.readme)


def _import_one(path, replace) -> None:
    try:
        key = tonesets.install(path, replace=replace)
    except tonesets.SetError as exc:
        out(_("Not imported. Fix these and try again:"))
        for p in exc.problems:
            out("  • " + p)
        raise SystemExit(1)
    except FileExistsError as exc:
        raise SystemExit(_("A set with this name is already imported ({key}). Use --replace to update it.")
                         .format(key=exc))
    out(_("Imported as {key}. Use it with `xsptune sounds {key}`.").format(key=key))


def cmd_sets_import(args):
    if args.target:
        _import_one(args.target, args.replace)
        return
    found = [p for p in tonesets.pending_imports() if p["status"] != "invalid"]
    if not found:
        out(_("No new sets in {path}.").format(path=tonesets.inbox_dir()))
    for p in found:
        _import_one(p["path"], True)


def cmd_sets_remove(args):
    tonesets.remove(args.target)
    out(_("Removed {key}. Tones already using it now show the sound “Other”.").format(key=args.target))


def cmd_name(args):
    dev = Device.select(args.device)
    old = edits.set_name(dev, args.name)
    out(_("Staged: Bluetooth name {old!r} -> {new!r}.").format(old=old, new=args.name))
    _next(dev)


def cmd_eq(args):
    dev = Device.select(args.device)
    bands = {}
    for spec in args.band or []:
        k, v = spec.split(":")
        bands[int(k)] = float(v)
    edits.set_eq(dev, args.module, args.global_gain, bands)
    out(_("Staged: {module} EQ updated.").format(module=args.module))
    _next(dev)


def cmd_reset(args):
    dev = Device.select(args.device)
    parts = list(edits.PARTS) if args.what == "all" else [args.what]
    edits.reset(dev, parts)
    out(_("Staged: {parts} back to the original.").format(parts=", ".join(parts)))
    _next(dev)


def cmd_plan(args):
    dev = Device.select(args.device)
    if not dev.has_pending():
        out(_("No pending changes. Stage one with `xsptune tones`, `xsptune name` or `xsptune eq`."))
        return
    summary(dev)
    out(_("To write them: `xsptune apply` (keep the speaker connected). To drop them: `xsptune discard`."))


def cmd_discard(args):
    Device.select(args.device).discard()
    out(_("Pending changes discarded. Nothing was written to the speaker."))


def cmd_adopt_original(args):
    """Use an older full backup as the factory reference (for devices modified before using xsptune)."""
    dev = Device.select(args.device)
    try:
        operations.adopt_original(dev, open(args.file, "rb").read())
    except operations.OperationError as exc:
        raise SystemExit(_("Refusing: {reason}").format(reason=exc))
    dev.meta["original_adopted_from"] = os.path.basename(args.file)
    dev.save_meta()
    out(_("Factory reference replaced. `xsptune show` now reports levels relative to this file."))
