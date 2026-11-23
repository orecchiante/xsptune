"""Prompt tones ("avisos"): listing, lossless-size MP3 attenuation and XSPtune's own sound sets.

Each MPEG-2 Layer III mono frame (header ``FF F3 48 C4``, 144 bytes at 16 kHz / 32 kbit/s) carries
an 8-bit ``global_gain``; one step is 1.5 dB. Lowering it attenuates the decoded audio exactly,
without changing size or duration, so the tone directory never needs to be relocated.
"""
from __future__ import annotations

from . import tonesets
from .image import FlashImage

FRAME_HEADER = bytes.fromhex("fff348c4")
FRAME_LEN = 144
STEP_DB = 1.5
GAIN_SHIFT = 72 - 30 - 8          # bit position of global_gain inside the 9-byte side info


def is_supported_mp3(data: bytes) -> bool:
    return len(data) % FRAME_LEN == 0 and all(
        data[i:i + 4] == FRAME_HEADER for i in range(0, len(data), FRAME_LEN))


def frame_gains(data: bytes) -> list[int]:
    return [(int.from_bytes(data[i + 4:i + 13], "big") >> GAIN_SHIFT) & 0xFF for i in range(0, len(data), FRAME_LEN)]


def shift_gain(data: bytes, steps: int) -> bytes:
    """Return the MP3 with ``global_gain`` changed by ``steps`` (negative = quieter)."""
    if not is_supported_mp3(data):
        raise ValueError("unsupported MP3 layout (expected MPEG-2 L3 mono, 144-byte frames)")
    out = bytearray(data)
    for i in range(0, len(out), FRAME_LEN):
        side = int.from_bytes(out[i + 4:i + 13], "big")
        gain = (side >> GAIN_SHIFT) & 0xFF
        new = gain + steps
        if new > 255:
            raise ValueError(f"global_gain would exceed 255 at frame {i // FRAME_LEN}")
        new = max(0, new)          # a frame this quiet is already inaudible (about -300 dB): floor it
        side = (side & ~(0xFF << GAIN_SHIFT)) | (new << GAIN_SHIFT)
        out[i + 4:i + 13] = side.to_bytes(9, "big")
    return bytes(out)


GAIN_MASK = ~(0xFF << GAIN_SHIFT) & ((1 << 72) - 1)


def same_sound(a: bytes, b: bytes) -> bool:
    """True if two supported MP3s are the same audio apart from ``global_gain`` (i.e. one is the other at
    another level). This is how a tone's sound (factory or one of XSPtune's sets) is recognised."""
    if len(a) != len(b):
        return False
    for i in range(0, len(a), FRAME_LEN):
        if a[i:i + 4] != b[i:i + 4] or a[i + 13:i + FRAME_LEN] != b[i + 13:i + FRAME_LEN]:
            return False
        if int.from_bytes(a[i + 4:i + 13], "big") & GAIN_MASK != int.from_bytes(b[i + 4:i + 13], "big") & GAIN_MASK:
            return False
    return True


def sounds_for(name: str, original: bytes) -> dict[str, bytes]:
    """Sounds available for tone ``name``: the factory one and each installed set's version of the same size."""
    out = {tonesets.ORIGINAL: original}
    for key in tonesets.available():
        data = tonesets.sound(key, name)
        if data is not None and len(data) == len(original) and is_supported_mp3(data):
            out[key] = data
    return out


def identify(data: bytes, original: bytes, name: str) -> tuple[str, bytes]:
    """(sound key, base MP3) of a tone: "original", a set key, or "custom" (unknown audio, measured
    against the factory file as before)."""
    for key, base in sounds_for(name, original).items():
        if same_sound(data, base):
            return key, base
    return "custom", original


def list_tones(img: FlashImage, reference: FlashImage | None = None) -> list[dict]:
    """Tones with their sound and level. ``db_vs_original`` is the level relative to the tone's own sound
    at full level (the factory file, or the set file it comes from)."""
    out = []
    for e in img.layout.tones:
        data = img.file_bytes(e)
        row = {"name": e.name, "bytes": e.size, "editable": e.name.endswith(".mp3") and is_supported_mp3(data)}
        if row["editable"] and reference is not None:
            ref = reference.file_bytes(reference.layout.tone(e.name))
            row["sound"], base = identify(data, ref, e.name)
            row["db_vs_original"] = (frame_gains(data)[0] - frame_gains(base)[0]) * STEP_DB
            row["sounds"] = list(sounds_for(e.name, ref))
        out.append(row)
    return out


def _targets(img: FlashImage, names: list[str] | None) -> list[str]:
    return names or [t["name"] for t in list_tones(img) if t["editable"]]


def _write(img: FlashImage, name: str, new: bytes, changed: list) -> None:
    e = img.layout.tone(name)
    if img.file_bytes(e) != new:
        img.logical[e.data_address:e.data_address + e.size] = new
        changed.append(e)


def _steps(db: float) -> int:
    steps = round(db / STEP_DB)
    if abs(steps * STEP_DB - db) > 1e-6:
        raise ValueError(f"level must be a multiple of {STEP_DB} dB")
    if steps > 0:
        raise ValueError("raising tones above the original level is not supported (risk of clipping)")
    return steps


def set_level(img: FlashImage, reference: FlashImage, db: float, names: list[str] | None = None) -> list[str]:
    """Set the listed tones (default: every supported MP3) to ``db`` relative to their sound's full level,
    keeping each tone's sound. Levels are always computed from the base file, so they never accumulate."""
    steps = _steps(db)
    changed = []
    for name in _targets(img, names):
        ref = reference.file_bytes(reference.layout.tone(name))
        _key, base = identify(img.file_bytes(img.layout.tone(name)), ref, name)
        _write(img, name, shift_gain(base, steps), changed)
    img.refresh_tone_crcs(changed)
    return [e.name for e in changed]


def set_sound(img: FlashImage, reference: FlashImage, sound: str, names: list[str] | None = None,
              db: float | None = None) -> list[str]:
    """Give the listed tones the sound ``sound`` ("original" or a set key). Each tone keeps its current
    level unless ``db`` is given. Tones the set has no file for (or of another size) are left alone."""
    changed = []
    for name in _targets(img, names):
        ref = reference.file_bytes(reference.layout.tone(name))
        base = sounds_for(name, ref).get(sound)
        if base is None:
            if names:
                raise ValueError(f"sound set {sound!r} has no file for {name} with the right size")
            continue
        data = img.file_bytes(img.layout.tone(name))
        _key, current = identify(data, ref, name)
        steps = _steps(db) if db is not None else frame_gains(data)[0] - frame_gains(current)[0]
        _write(img, name, shift_gain(base, min(0, steps)), changed)
    img.refresh_tone_crcs(changed)
    return [e.name for e in changed]


def restore(img: FlashImage, reference: FlashImage, names: list[str] | None = None) -> list[str]:
    """Factory sound at the factory level."""
    return set_sound(img, reference, tonesets.ORIGINAL, names, 0)
