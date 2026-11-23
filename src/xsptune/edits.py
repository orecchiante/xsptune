"""Offline edits shared by the command line and the GUI.

Every function works on the device workspace only: it reads the image the user is editing
(``pending.bin`` if it exists, otherwise ``current.bin``), changes it and stages the result.
Nothing here talks to the speaker; ``operations.apply`` writes the staged image later.
"""
from __future__ import annotations

from . import cfgtool, effects, tones
from .workspace import Device

PARTS = ("tones", "name", "eq")


def state(dev: Device) -> dict:
    """Everything a front-end shows: tones, Bluetooth name and EQ modules of the working image."""
    orig, img = dev.image("original"), dev.working()
    eq_blob, eq_orig = img.resource_bytes("eq_cfg_hw.bin"), orig.resource_bytes("eq_cfg_hw.bin")
    eq, eq_original = {}, {}
    for alias, group in effects.EQ_ALIASES.items():
        try:
            eq[alias] = effects.read_eq(eq_blob, group)
            eq_original[alias] = effects.read_eq(eq_orig, group)
        except KeyError:
            pass
    return {
        "device": dev.path.name,
        "pending": dev.has_pending(),
        "tones": tones.list_tones(img, orig),
        "name": cfgtool.get_bt_name(cfgtool.parse(img.resource_bytes("cfg_tool.bin"))),
        "original_name": cfgtool.get_bt_name(cfgtool.parse(orig.resource_bytes("cfg_tool.bin"))),
        "eq": eq,
        "eq_original": eq_original,
    }


def set_tones(dev: Device, db: float, names: list[str] | None = None) -> list[str]:
    """Stage tones at ``db`` relative to the original. Returns the tones that changed."""
    orig, img = dev.image("original"), dev.working()
    changed = tones.set_level(img, orig, db, names)
    dev.stage(img)
    return changed


def set_sound(dev: Device, sound: str, names: list[str] | None = None, db: float | None = None) -> list[str]:
    """Stage a sound for tones: "original" (factory) or one of XSPtune's sets (``tonesets.available()``).
    Tones keep their level unless ``db`` is given. Returns the tones that changed."""
    orig, img = dev.image("original"), dev.working()
    changed = tones.set_sound(img, orig, sound, names, db)
    dev.stage(img)
    return changed


def set_name(dev: Device, name: str) -> str:
    """Stage a new Bluetooth name. Returns the previous one."""
    img = dev.working()
    items = cfgtool.parse(img.resource_bytes("cfg_tool.bin"))
    old = cfgtool.get_bt_name(items)
    cfgtool.set_bt_name(items, name)
    img.replace_resource("cfg_tool.bin", cfgtool.build(items))
    dev.stage(img)
    return old


def set_eq(dev: Device, module: str, global_gain: float | None = None,
           band_gains: dict[int, float] | None = None) -> None:
    """Stage EQ changes for ``module`` (a key of ``effects.EQ_ALIASES``)."""
    img = dev.working()
    blob = effects.set_eq(img.resource_bytes("eq_cfg_hw.bin"), effects.EQ_ALIASES[module], global_gain, band_gains)
    img.replace_resource("eq_cfg_hw.bin", blob)
    dev.stage(img)


def reset(dev: Device, parts=PARTS) -> None:
    """Stage a return to the original for ``parts`` (any of "tones", "name", "eq")."""
    unknown = set(parts) - set(PARTS)
    if unknown:
        raise ValueError(f"unknown parts: {sorted(unknown)}")
    orig, img = dev.image("original"), dev.working()
    if "tones" in parts:
        tones.restore(img, orig)                       # factory sound at the factory level
    for name, part in (("cfg_tool.bin", "name"), ("eq_cfg_hw.bin", "eq")):
        if part in parts:
            img.replace_resource(name, orig.resource_bytes(name))
    dev.stage(img)


def revert(dev: Device, changes: list[dict]) -> None:
    """Undo some prepared changes (items of ``operations.plan().changes``): each part goes back to what the
    speaker has now (``current.bin``); the other prepared changes stay. Nothing prepared left = no pending."""
    if not dev.has_pending():
        return
    cur, orig, img = dev.image("current"), dev.image("original"), dev.working()
    for c in changes:
        if c["kind"] == "name":
            img.replace_resource("cfg_tool.bin", cur.resource_bytes("cfg_tool.bin"))
        elif c["kind"] == "tone":                       # sound and level exactly as on the speaker now
            e = img.layout.tone(c["name"])
            img.logical[e.data_address:e.data_address + e.size] = cur.file_bytes(cur.layout.tone(c["name"]))
            img.refresh_tone_crcs([e])
        elif c["kind"] == "eq":
            now = effects.read_eq(cur.resource_bytes("eq_cfg_hw.bin"), effects.EQ_ALIASES[c["module"]])
            blob = effects.set_eq(img.resource_bytes("eq_cfg_hw.bin"), effects.EQ_ALIASES[c["module"]],
                                  now["global_gain_db"], {b["band"]: b["gain_db"] for b in now["bands"]})
            img.replace_resource("eq_cfg_hw.bin", blob)
        else:
            raise ValueError(f"unknown change: {c['kind']}")
    dev.stage(img)


def tone_preview(dev: Device, name: str, db: float, sound: str = "original") -> bytes:
    """The MP3 of tone ``name`` with ``sound`` at ``db``, for listening before writing."""
    orig = dev.image("original")
    base = tones.sounds_for(name, orig.file_bytes(orig.layout.tone(name))).get(sound)
    if base is None:
        raise ValueError(f"no {sound!r} sound for {name}")
    return tones.shift_gain(base, round(db / tones.STEP_DB))
