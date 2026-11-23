"""Make prompt-tone sets: synthesise them from a recipe (``design``) or fit existing audio (``convert``).

Used by ``xsptune sets design|convert`` and by ``tools/tone_sets.py build`` (XSPtune's own sets). Needs
``lame`` and ``ffmpeg`` on the PATH, only here: importing and using sets never does. The set format, the
recipe format and the rules for this speaker are in ``tonesets/guide.md`` (``xsptune sets guide``).

Each tone is rendered or decoded at 16 kHz mono, encoded with LAME to the speaker's exact MP3 layout (MPEG-2
Layer III, 32 kbit/s, mono, 144-byte frames, no bit reservoir, no tags) and padded or cut to the number of
frames of the factory file it replaces (files can never change size).

Loudness is calibrated as heard through the speaker, not by peak: the factory tones keep much of their
energy below 400 Hz, which the small driver barely reproduces, so a tone made of mid frequencies sounds
10-18 dB louder at the same file level. Each tone is measured with a 400 Hz high-pass (a model of the
driver) and its loudest moment (EBU R128 momentary loudness, 400 ms window: how loud an alert is heard),
then lowered in 1.5 dB steps of the MP3 ``global_gain`` to one common ``TARGET``: every tone of every set
sounds equally loud (the factory tones do not: up to 8 dB apart). The target sits near the factory tones'
median. Changing ``global_gain`` keeps the audio data, so XSPtune still recognises tones written with an
earlier build of the same set.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

from . import tones, tonesets
from .tonesets import FRAMES


class SetMakerError(Exception):
    """A recipe, a sound or the tools needed to make a set are not usable (the message says why)."""


RATE = 16000
FRAME_SAMPLES = 576                    # MPEG-2 Layer III at 16 kHz: 36 ms per 144-byte frame
# loudest moment of every tone as heard through the speaker (momentary LUFS after a 400 Hz high-pass, see
# ``loudness``), near the median of the factory tones (firmware JL701N_V1.4.2)
TARGET = -30.5
SPEAKER = "highpass=f=400,highpass=f=400,apad=pad_dur=1,ebur128"
LAME = ["-r", "-s", "16", "--bitwidth", "16", "--signed", "--little-endian", "-m", "m",
        "-b", "32", "--cbr", "--nores", "-t", "--noreplaygain", "--quiet"]

# FFmpeg reads only local files (no network or other protocols, no stdin) and never runs for long; a
# decoded tone is cut to its slot by FFmpeg itself, so a long recording never fills the memory
FFMPEG = ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-protocol_whitelist", "file"]
TIMEOUT = 120                          # seconds for one lame/ffmpeg run
MAX_INPUT = 512 * 1024 * 1024          # an audio file given to ``convert``
MAX_RECIPE = 1024 * 1024
MAX_README = tonesets.MAX_DOC

NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

def hz(note) -> float:
    """'A4' → 440 Hz (equal temperament); numbers are taken as Hz."""
    if isinstance(note, (int, float)):
        return float(note)
    name, octave = note[:-1], int(note[-1])
    if name not in NAMES:
        raise SetMakerError(f"unknown note {note!r} (use C4, F#5, A#3… or a frequency in Hz)")
    return 440.0 * 2 ** ((NAMES.index(name) - 9) / 12 + (octave - 4))


# ----------------------------------------------------------------------------------- voices
def marimba(f: float, t: float, length: float) -> float:
    """A soft mallet on a tuned bar: fundamental plus the bar's 4th partial, which dies quickly."""
    if t < 0 or t > length:
        return 0.0
    attack = min(1.0, t / 0.004)
    tau = 0.42 * math.sqrt(523.0 / f)
    body = math.sin(2 * math.pi * f * t) * math.exp(-t / tau)
    bright = 0.22 * math.sin(2 * math.pi * 3.93 * f * t) * math.exp(-t / (tau * 0.18))
    warm = 0.10 * math.sin(2 * math.pi * 2.0 * f * t) * math.exp(-t / (tau * 0.5))
    release = min(1.0, (length - t) / 0.05)
    return attack * release * (body + bright + warm)


def bell(f: float, t: float, length: float) -> float:
    """Glassy bell: a long fundamental with a slow shimmer (two slightly detuned sines) and a bright,
    short-lived inharmonic partial."""
    if t < 0 or t > length:
        return 0.0
    attack = min(1.0, t / 0.003)
    tau = 0.75 * math.sqrt(784.0 / f)
    body = 0.5 * (math.sin(2 * math.pi * f * t) + math.sin(2 * math.pi * (f + 1.8) * t)) * math.exp(-t / tau)
    octave = 0.18 * math.sin(2 * math.pi * 2.0 * f * t) * math.exp(-t / (tau * 0.4))
    glass = 0.16 * math.sin(2 * math.pi * 2.76 * f * t) * math.exp(-t / (tau * 0.12))
    release = min(1.0, (length - t) / 0.08)
    return attack * release * (body + octave + glass)


def beep(f: float, t: float, length: float) -> float:
    """Clean electronic beep: steady tone with a touch of 2nd and 3rd harmonic and short ramps (no clicks)."""
    if t < 0 or t > length:
        return 0.0
    env = min(1.0, t / 0.008, (length - t) / 0.025)
    w = 2 * math.pi * f * t
    return env * (math.sin(w) + 0.12 * math.sin(2 * w) + 0.05 * math.sin(3 * w))


def blip(f: float, t: float, length: float) -> float:
    """A very short tonal tap: fast attack, fast exponential decay."""
    if t < 0 or t > length:
        return 0.0
    env = min(1.0, t / 0.002) * math.exp(-t / 0.035) * min(1.0, (length - t) / 0.01)
    return env * math.sin(2 * math.pi * f * t)


VOICES = {"marimba": marimba, "bell": bell, "beep": beep, "blip": blip}


class Voice:
    """An instrument defined in a recipe: additive partials, each ``[ratio, amplitude, decay s]`` (decay =
    time for the partial to fall to 37 %; 0 = sustained), with attack/release ramps and optional detune
    (a second copy ``detune`` Hz higher: shimmer) and vibrato ``[rate Hz, depth]`` (depth 0.01 = 1 %)."""

    def __init__(self, spec: dict):
        self.partials = [(float(r), float(a), float(d)) for r, a, d in spec["partials"]][:12]
        self.attack = max(0.001, float(spec.get("attack", 0.004)))
        self.release = max(0.005, float(spec.get("release", 0.05)))
        self.detune = float(spec.get("detune", 0.0))
        self.vibrato = tuple(spec.get("vibrato", (0.0, 0.0)))

    def __call__(self, f0: float, t: float, length: float, f1: float | None = None) -> float:
        if t < 0 or t > length:
            return 0.0
        env = min(1.0, t / self.attack, (length - t) / self.release)
        rate, depth = self.vibrato
        out = 0.0
        for ratio, amp, decay in self.partials:
            f = f0 * ratio
            if max(f0, f1 or f0) * ratio * (1 + abs(depth)) >= RATE / 2 - 300:
                continue                            # would pass 8 kHz somewhere in the note and fold back
            if f1 and f1 != f0:                     # exponential glide f0 → f1 over the note
                k = math.log(f1 / f0) / length
                phase = f * (math.exp(k * t) - 1) / k
            else:
                phase = f * t
            if rate and depth:
                phase += depth * f / rate * math.sin(2 * math.pi * rate * t) / (2 * math.pi)
            level = amp * (math.exp(-t / decay) if decay > 0 else 1.0)
            out += level * math.sin(2 * math.pi * phase)
            if self.detune:
                out += 0.5 * level * math.sin(2 * math.pi * (phase + self.detune * t))
        return env * out


def render(voice, notes, peak_db: float, frames: int) -> list[float]:
    """``voice``: a name in VOICES or a :class:`Voice`; ``notes``: ``(start s, note, gain, length s)`` and,
    for recipe voices, an optional 5th element: the note to glide to."""
    n = frames * FRAME_SAMPLES - 1152           # leave room for LAME's delay and the encoder's padding
    fn = VOICES[voice] if isinstance(voice, str) else voice
    out = [0.0] * n
    for start, note, gain, length, *glide in notes:
        f = hz(note)
        args = (hz(glide[0]),) if glide and glide[0] is not None else ()
        first = int(start * RATE)
        for i in range(first, min(n, first + int(length * RATE))):
            out[i] += gain * fn(f, (i - first) / RATE, length, *args)
    fade = int(0.03 * RATE)                     # never stop abruptly at the end of the slot
    for k in range(min(fade, n)):
        out[n - 1 - k] *= k / fade
    peak = max(abs(x) for x in out) or 1.0
    scale = 10 ** (peak_db / 20) / peak
    return [x * scale for x in out]


def encode(samples: list[float], frames: int, silent: bytes) -> bytes:
    pcm = b"".join(struct.pack("<h", max(-32768, min(32767, round(x * 32767)))) for x in samples)
    mp3 = subprocess.run(["lame", *LAME, "-", "-"], input=pcm, capture_output=True, check=True,
                         timeout=TIMEOUT).stdout
    mp3 = mp3[: len(mp3) // tones.FRAME_LEN * tones.FRAME_LEN]
    have = len(mp3) // tones.FRAME_LEN
    if have > frames:
        mp3 = mp3[: frames * tones.FRAME_LEN]
    else:
        mp3 += silent * (frames - have)
    if not tones.is_supported_mp3(mp3) or len(mp3) != frames * tones.FRAME_LEN:
        raise SetMakerError("encoded tone does not match the speaker's MP3 layout")
    return mp3


def loudness(mp3: bytes) -> float:
    """Loudest momentary loudness (LUFS, 400 ms) of an MP3 as heard through the speaker's small driver."""
    with tempfile.NamedTemporaryFile(suffix=".mp3") as f:
        f.write(mp3)
        f.flush()
        log = subprocess.run([*FFMPEG[:3], "-nostats", "-protocol_whitelist", "file", "-i", f"file:{f.name}",
                              "-af", SPEAKER, "-f", "null", "-"],
                             capture_output=True, text=True, timeout=TIMEOUT).stderr
    return max(float(x) for x in re.findall(r"M:\s*(-?[\d.]+)", log))


def calibrate(mp3: bytes, name: str, strict: bool = True, log=print) -> tuple[bytes, int]:
    """Lower the tone (whole 1.5 dB steps) to the common loudness through the speaker."""
    steps = round((loudness(mp3) - TARGET) / tones.STEP_DB)
    if steps < 0:
        if strict:
            raise SetMakerError(f"{name} is quieter than the target: raise its peak in the recipe")
        log(f"  note: {name} stays {-steps * tones.STEP_DB:.1f} dB below the other tones "
              "(it is already at full scale; its sound has little energy above 400 Hz)")
        steps = 0
    return tones.shift_gain(mp3, -steps), steps


def silent_frame() -> bytes:
    pcm = bytes(2 * FRAME_SAMPLES * 20)
    mp3 = subprocess.run(["lame", *LAME, "-", "-"], input=pcm, capture_output=True, check=True,
                         timeout=TIMEOUT).stdout
    frame = mp3[5 * tones.FRAME_LEN: 6 * tones.FRAME_LEN]
    if frame[:4] != tones.FRAME_HEADER:
        raise SetMakerError("unexpected LAME output")
    return frame


def write_wav(path: Path, samples: list[float]) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", max(-32768, min(32767, round(x * 32767)))) for x in samples))


def local_audio(path) -> Path:
    """An existing regular local file of reasonable size (no URL, device, pipe or link to one)."""
    path = Path(path)
    if "://" in str(path):
        raise SetMakerError(f"{path}: give a local audio file, not an address")
    try:
        real = path.resolve(strict=True)
        info = real.stat()
    except OSError:
        raise SetMakerError(f"{path}: not found")
    import stat
    if not stat.S_ISREG(info.st_mode):
        raise SetMakerError(f"{path}: not a regular file")
    if info.st_size > MAX_INPUT:
        raise SetMakerError(f"{path}: larger than {MAX_INPUT // (1024 * 1024)} MB")
    return real


def decode(path: Path, seconds: float = 10.0) -> list[float]:
    """A local audio file → 16 kHz mono floats, leading silence removed, at most ``seconds`` long (needs ffmpeg).

    FFmpeg stops after ``seconds`` of output, so the decoded audio is bounded whatever the input's length."""
    real = local_audio(path)
    cmd = [*FFMPEG, "-i", f"file:{real}", "-af",
           "silenceremove=start_periods=1:start_threshold=-50dB", "-ac", "1", "-ar", str(RATE),
           "-t", f"{seconds:.3f}", "-f", "s16le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True, timeout=TIMEOUT).stdout
    raw = raw[: int(seconds * RATE) * 2]
    return [v / 32768 for (v,) in struct.iter_unpack("<h", raw[: len(raw) // 2 * 2])]


def fit(samples: list[float], frames: int, name: str, log=print) -> list[float]:
    """Cut to the tone's slot (150 ms fade-out) or leave shorter (the encoder pads with silence);
    5 ms fade-in so a cut start never clicks; peaks at -1 dBFS."""
    n = frames * FRAME_SAMPLES - 1152
    if not samples:
        raise SetMakerError(f"{name}: the file has no sound")
    if len(samples) > n:
        log(f"  {name}: cut from {len(samples) / RATE:.2f} s to {n / RATE:.2f} s (the most this tone can last)")
        samples = samples[:n]
        fade = int(0.15 * RATE)
        for k in range(fade):
            samples[n - 1 - k] *= k / fade
    for k in range(min(len(samples), int(0.005 * RATE))):
        samples[k] *= k / (0.005 * RATE)
    peak = max(abs(x) for x in samples) or 1.0
    return [x * 10 ** (-1 / 20) / peak for x in samples]

def write_preview(outdir: Path, files: dict[str, bytes]) -> Path:
    """WAVs to listen to before importing, filtered like the speaker's small driver (400 Hz high-pass):
    one per tone and ``all.wav`` with every tone in order, in the set's ``preview`` subfolder."""
    folder = outdir / "preview"                  # inside the set: the importer only reads the set's own files
    folder.mkdir(parents=True, exist_ok=True)
    order = [t for t in FRAMES if f"{t}.mp3" in files]
    with tempfile.TemporaryDirectory() as tmp:
        gap = Path(tmp) / "gap.wav"
        write_wav(gap, [0.0] * int(1.0 * RATE))
        listing = Path(tmp) / "list.txt"
        lines = []
        for tone in order:
            src = Path(tmp) / f"{tone}.mp3"
            src.write_bytes(files[f"{tone}.mp3"])
            wav = folder / f"{tone}.wav"
            subprocess.run([*FFMPEG, "-y", "-i", f"file:{src}", "-af",
                            "highpass=f=400,highpass=f=400", f"file:{wav}"], check=True, timeout=TIMEOUT)
            lines += [f"file '{wav}'", f"file '{gap}'"]
        listing.write_text("\n".join(lines))
        subprocess.run([*FFMPEG, "-y", "-f", "concat", "-safe", "0",
                        "-i", f"file:{listing}", f"file:{folder / 'all.wav'}"], check=True, timeout=TIMEOUT)
    return folder


def manifest_bytes(name: str, author: str | None, credits: str | None = None) -> bytes:
    data = {"format": tonesets.FORMAT, "name": name}
    if author:
        data["author"] = author
    if credits:
        data["credits"] = credits
    return json.dumps(data, ensure_ascii=False, indent=1).encode()


def check_tools() -> None:
    missing = [t for t in ("lame", "ffmpeg") if not shutil.which(t)]
    if missing:
        raise SetMakerError(f"{' and '.join(missing)} not found. Install them to make sets "
                            f"(macOS: brew install {' '.join(missing)}; Linux/Windows: your package manager).")


def default_out(name: str) -> Path:
    """Sets are made in the sets folder XSPtune watches, so they show up in the app by themselves."""
    return tonesets.inbox_dir() / tonesets.slug(name)


def save(out: Path, files: dict[str, bytes], given: list[str], log=print) -> Path:
    """Validate like the app, write the set (replacing an earlier version) and its preview."""
    tonesets.validate(files)
    out.mkdir(parents=True, exist_ok=True)
    files = dict(files)
    if (out / "README.md").is_file() and not any(k.lower() == "readme.md" for k in files):
        files["README.md"] = (out / "README.md").read_bytes()      # rebuilding keeps the set's README
    for old in out.glob("*.mp3"):
        if old.name not in files:
            old.unlink()
    for name, data in files.items():
        (out / name).write_bytes(data)
    preview = write_preview(out, {k: v for k, v in files.items() if k.endswith(".mp3")})
    missing = [t for t in FRAMES if t not in given]
    log(f"Set written to {out}.")
    log(f"Listen: {preview / 'all.wav'} (filtered to sound like the speaker; one WAV per tone there too).")
    if out.parent.resolve() == tonesets.inbox_dir().resolve():
        log("XSPtune shows it in Tones as a new set to import (open Tones, or switch back to the app).")
    else:
        log(f"Import it in XSPtune: drag the folder onto Tones, or `xsptune sets import {out}`.")
    if missing:
        log(f"Not in this set (those tones keep their current sound): {', '.join(missing)}.")
    return out


def design(recipe_path: Path, out: Path | None = None, log=print) -> Path:
    """A set from a JSON recipe: instruments (built-in or defined in the recipe) and notes per tone."""
    check_tools()
    try:
        raw = Path(recipe_path).read_bytes() if Path(recipe_path).stat().st_size <= MAX_RECIPE else None
        if raw is None:
            raise SetMakerError(f"recipe: {recipe_path} is too large")
        recipe = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError) as exc:
        raise SetMakerError(f"recipe: cannot read {recipe_path}: {exc}")
    if not isinstance(recipe, dict) or recipe.get("format") != 1:
        raise SetMakerError('recipe: "format" must be 1')
    name = recipe.get("name", "")
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 40:
        raise SetMakerError('recipe: "name" must be a text of 1 to 40 characters')
    voices = {}
    for vname, spec in (recipe.get("voices") or {}).items():
        try:
            voices[vname] = Voice(spec)
        except (KeyError, TypeError, ValueError) as exc:
            raise SetMakerError(f"recipe: voice {vname!r} is not valid ({exc})")
    silent = silent_frame()
    files = {"set.json": manifest_bytes(name, recipe.get("author"), recipe.get("credits"))}
    for tone, spec in (recipe.get("tones") or {}).items():
        if tone not in FRAMES:
            raise SetMakerError(f"recipe: {tone!r} is not a tone (use: {', '.join(FRAMES)})")
        voice = spec.get("voice", "marimba")
        if voice not in VOICES and voice not in voices:
            raise SetMakerError(f"recipe: {tone}: unknown voice {voice!r} (built in: {', '.join(VOICES)})")
        notes = []
        for n in spec.get("notes", [])[:64]:
            if isinstance(n, dict):
                n = [n.get("at", 0), n.get("note"), n.get("gain", 1.0), n.get("length", 0.5), n.get("to")]
            try:
                start, note, gain, length = float(n[0]), n[1], float(n[2]), float(n[3])
            except (IndexError, TypeError, ValueError):
                raise SetMakerError(f"recipe: {tone}: note {n} must be [start s, note, gain, length s]")
            glide = n[4] if len(n) > 4 else None
            if glide is not None and voice in VOICES:
                raise SetMakerError(f"recipe: {tone}: glides need a voice defined in the recipe")
            if not 0 <= start < FRAMES[tone] * 0.036 or not 0 < length <= 10:
                raise SetMakerError(f"recipe: {tone}: note {n} starts or lasts outside the tone's "
                                    f"{FRAMES[tone] * 0.036:.2f} s")
            if not 100 <= hz(note) <= 7500 or (glide is not None and not 100 <= hz(glide) <= 7500):
                raise SetMakerError(f"recipe: {tone}: notes must be between 100 Hz and 7.5 kHz")
            notes.append((start, note, gain, length, glide))
        if not notes:
            raise SetMakerError(f"recipe: {tone} has no notes")
        frames = FRAMES[tone]
        samples = render(voices.get(voice, voice), notes, float(spec.get("peak", -3.0)), frames)
        if not any(samples):
            raise SetMakerError(f"recipe: {tone} renders as silence")
        mp3, _steps = calibrate(encode(samples, frames, silent), tone, strict=False, log=log)
        files[f"{tone}.mp3"] = mp3
        log(f"{tone}.mp3  {len(notes)} note(s), voice {voice}")
    if len(files) == 1:
        raise SetMakerError("recipe: no tones")
    return save(Path(out) if out else default_out(name), files, list(recipe.get("tones") or {}), log)


def convert(name: str, pairs: dict[str, Path], author: str | None = None, out: Path | None = None,
            log=print, credits: str | None = None, readme: Path | None = None) -> Path:
    """A set from audio files in any format ffmpeg reads: ``pairs`` maps tone → file."""
    check_tools()
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 40:
        raise SetMakerError("the set name must be 1 to 40 characters")
    for tone, file in pairs.items():
        if tone not in FRAMES:
            raise SetMakerError(f"{tone!r} is not a tone (use: {', '.join(FRAMES)})")
        local_audio(file)
    if not pairs:
        raise SetMakerError("give at least one TONE=FILE")
    silent = silent_frame()
    files = {"set.json": manifest_bytes(name, author, credits)}
    if readme:
        if Path(readme).stat().st_size > MAX_README:
            raise SetMakerError(f"{readme}: a README for a set can be at most {MAX_README // 1024} KB")
        files["README.md"] = Path(readme).read_bytes()[:MAX_README]
    for tone, file in pairs.items():
        frames = FRAMES[tone]
        try:
            samples = decode(Path(file), frames * FRAME_SAMPLES / RATE + 0.5)
        except subprocess.CalledProcessError as exc:
            raise SetMakerError(f"{file}: ffmpeg cannot read it ({exc.stderr.decode(errors='replace').strip()})")
        except subprocess.TimeoutExpired:
            raise SetMakerError(f"{file}: ffmpeg took too long to read it")
        mp3, _steps = calibrate(encode(fit(samples, frames, tone, log), frames, silent), tone, strict=False, log=log)
        files[f"{tone}.mp3"] = mp3
        log(f"{tone}.mp3  from {Path(file).name}  ({frames * 0.036:.2f} s slot)")
    return save(Path(out) if out else default_out(name), files, list(pairs), log)
