"""Build XSPtune's own prompt-tone sets (synthesised here: original sounds, no third-party audio).

    python tools/tone_sets.py build src/xsptune/tonesets [--set soft]

The synthesis, encoding and loudness calibration live in ``xsptune.setmaker`` (also used by
``xsptune sets design|convert`` for user sets). Needs ``lame`` and ``ffmpeg``; the app ships the MP3s.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from xsptune import tones  # noqa: E402
from xsptune.setmaker import calibrate, check_tools, encode, render, silent_frame  # noqa: E402
from xsptune.tonesets import FRAMES  # noqa: E402

# ------------------------------------------------------------------------------------- sets
# Each tone: (voice, [(start s, note, gain, length s), …], peak dBFS). Shared logic across sets:
# up = on/connected, down = off/disconnected, repeated pair = pairing, low notes = low battery.
SETS = {
    "soft": {
        "title": "Soft",
        "tones": {
            "power_on": ("marimba", [(0.00, "C5", 0.8, 2.6), (0.13, "E5", 0.8, 2.4), (0.26, "G5", 0.85, 2.3),
                                     (0.40, "C6", 1.0, 2.6)], -3.0),
            "power_off": ("marimba", [(0.00, "C6", 0.9, 1.5), (0.12, "G5", 0.85, 1.4), (0.24, "E5", 0.8, 1.3),
                                      (0.36, "C5", 1.0, 1.3)], -3.0),
            "bt": ("marimba", [(0.00, "E5", 0.9, 1.2), (0.14, "B5", 1.0, 1.25)], -4.0),
            "bt_conn": ("marimba", [(0.00, "G5", 0.9, 1.1), (0.13, "C6", 1.0, 1.15)], -3.0),
            "bt_dconn": ("marimba", [(0.00, "C6", 1.0, 1.3), (0.16, "G5", 0.9, 1.45)], -4.0),
            "paired": ("marimba", [(0.00, "E5", 0.85, 1.2), (0.11, "G5", 0.9, 1.2), (0.22, "C6", 1.0, 1.2)],
                       -3.0),
            "tws_conn": ("marimba", [(0.00, "C5", 0.7, 1.6), (0.00, "G5", 0.6, 1.6), (0.24, "E5", 0.75, 2.2),
                                     (0.24, "C6", 0.75, 2.2)], -4.0),
            "tws_dconn": ("marimba", [(0.00, "E5", 0.75, 1.6), (0.00, "C6", 0.75, 1.6), (0.26, "C5", 0.7, 2.4),
                                      (0.26, "G5", 0.6, 2.4)], -5.0),
            "tws_pair": ("marimba", [(0.00, "G5", 0.9, 0.7), (0.12, "C6", 1.0, 0.7), (0.80, "G5", 0.8, 0.7),
                                     (0.92, "C6", 0.9, 0.7), (1.60, "G5", 0.7, 0.75), (1.72, "C6", 0.8, 0.7)], -7.0),
            "low_power": ("marimba", [(0.00, "A4", 1.0, 1.0), (0.22, "F4", 1.0, 1.8)], -4.0),
            "du": ("marimba", [(0.00, "A5", 1.0, 0.45)], -11.0),
        },
    },
    "classic": {
        "title": "Classic",
        "tones": {
            "power_on": ("beep", [(0.00, "C6", 1.0, 0.11), (0.15, "E6", 1.0, 0.11), (0.30, "G6", 1.0, 0.22)], -5.0),
            "power_off": ("beep", [(0.00, "G6", 1.0, 0.11), (0.15, "E6", 1.0, 0.11), (0.30, "C6", 1.0, 0.22)],
                          -5.0),
            "bt": ("beep", [(0.00, "D6", 1.0, 0.09), (0.13, "D6", 1.0, 0.09)], -6.0),
            "bt_conn": ("beep", [(0.00, "A5", 1.0, 0.10), (0.14, "E6", 1.0, 0.16)], -5.0),
            "bt_dconn": ("beep", [(0.00, "E6", 1.0, 0.10), (0.14, "A5", 1.0, 0.16)], -6.0),
            "paired": ("beep", [(0.00, "A5", 1.0, 0.08), (0.11, "C#6", 1.0, 0.08), (0.22, "E6", 1.0, 0.16)], -5.0),
            "tws_conn": ("beep", [(0.00, "A5", 0.6, 0.12), (0.00, "E6", 0.5, 0.12), (0.18, "C#6", 0.6, 0.2),
                                  (0.18, "A6", 0.5, 0.2)], -6.0),
            "tws_dconn": ("beep", [(0.00, "C#6", 0.6, 0.12), (0.00, "A6", 0.5, 0.12), (0.18, "A5", 0.6, 0.2),
                                   (0.18, "E6", 0.5, 0.2)], -7.0),
            "tws_pair": ("beep", [(0.00, "E6", 1.0, 0.07), (0.11, "E6", 1.0, 0.07), (0.70, "E6", 1.0, 0.07),
                                  (0.81, "E6", 1.0, 0.07), (1.40, "E6", 1.0, 0.07), (1.51, "E6", 1.0, 0.07)], -8.0),
            "low_power": ("beep", [(0.00, "E5", 1.0, 0.16), (0.24, "C5", 1.0, 0.30)], -5.0),
            "du": ("beep", [(0.00, "A6", 1.0, 0.07)], -12.0),
        },
    },
    "crystal": {
        "title": "Crystal",
        "tones": {
            "power_on": ("bell", [(0.00, "G5", 0.8, 2.8), (0.16, "D6", 0.8, 2.7), (0.32, "G6", 1.0, 2.8)], -4.0),
            "power_off": ("bell", [(0.00, "G6", 0.9, 1.5), (0.14, "D6", 0.85, 1.45), (0.28, "G5", 1.0, 1.35)],
                          -4.0),
            "bt": ("bell", [(0.00, "B5", 1.0, 1.35)], -5.0),
            "bt_conn": ("bell", [(0.00, "D6", 0.9, 1.2), (0.14, "G6", 1.0, 1.1)], -4.0),
            "bt_dconn": ("bell", [(0.00, "G6", 1.0, 1.4), (0.18, "D6", 0.9, 1.45)], -5.0),
            "paired": ("bell", [(0.00, "B5", 0.85, 1.3), (0.12, "D6", 0.9, 1.25), (0.24, "G6", 1.0, 1.2)], -4.0),
            "tws_conn": ("bell", [(0.00, "G5", 0.7, 2.0), (0.00, "D6", 0.6, 2.0), (0.26, "B5", 0.75, 2.5),
                                  (0.26, "G6", 0.7, 2.5)], -5.0),
            "tws_dconn": ("bell", [(0.00, "B5", 0.75, 2.0), (0.00, "G6", 0.7, 2.0), (0.28, "G5", 0.7, 2.9),
                                   (0.28, "D6", 0.6, 2.9)], -6.0),
            "tws_pair": ("bell", [(0.00, "D6", 0.9, 0.7), (0.12, "G6", 1.0, 0.7), (0.80, "D6", 0.8, 0.7),
                                  (0.92, "G6", 0.9, 0.7), (1.60, "D6", 0.7, 0.75), (1.72, "G6", 0.8, 0.7)], -8.0),
            "low_power": ("bell", [(0.00, "D5", 1.0, 1.0), (0.24, "A#4", 1.0, 1.9)], -5.0),
            "du": ("bell", [(0.00, "D6", 1.0, 0.6)], -12.0),
        },
    },
    "minimal": {
        "title": "Minimal",
        "tones": {
            "power_on": ("blip", [(0.00, "E6", 1.0, 0.2), (0.09, "B6", 1.0, 0.25)], -8.0),
            "power_off": ("blip", [(0.00, "B6", 1.0, 0.2), (0.09, "E6", 1.0, 0.25)], -8.0),
            "bt": ("blip", [(0.00, "A6", 1.0, 0.2)], -9.0),
            "bt_conn": ("blip", [(0.00, "E6", 1.0, 0.18), (0.07, "A6", 1.0, 0.2)], -8.0),
            "bt_dconn": ("blip", [(0.00, "A6", 1.0, 0.18), (0.07, "E6", 1.0, 0.2)], -9.0),
            "paired": ("blip", [(0.00, "E6", 1.0, 0.15), (0.07, "G#6", 1.0, 0.15), (0.14, "B6", 1.0, 0.2)], -8.0),
            "tws_conn": ("blip", [(0.00, "E6", 0.7, 0.18), (0.00, "B6", 0.6, 0.18), (0.08, "A6", 0.7, 0.2),
                                  (0.08, "E7", 0.5, 0.2)], -9.0),
            "tws_dconn": ("blip", [(0.00, "A6", 0.7, 0.18), (0.00, "E7", 0.5, 0.18), (0.08, "E6", 0.7, 0.2),
                                   (0.08, "B6", 0.6, 0.2)], -10.0),
            "tws_pair": ("blip", [(0.00, "A6", 1.0, 0.15), (0.70, "A6", 1.0, 0.15), (1.40, "A6", 1.0, 0.15)],
                         -10.0),
            "low_power": ("blip", [(0.00, "A5", 1.0, 0.2), (0.12, "E5", 1.0, 0.25)], -8.0),
            "du": ("blip", [(0.00, "E6", 1.0, 0.12)], -13.0),
        },
    },
}


def cmd_build(args) -> None:
    silent = silent_frame()
    for key in args.sets or sorted(SETS):
        folder = args.outdir / key
        folder.mkdir(parents=True, exist_ok=True)
        for name, (voice, notes, peak) in SETS[key]["tones"].items():
            frames = FRAMES[name]
            mp3, steps = calibrate(encode(render(voice, notes, peak, frames), frames, silent), name)
            (folder / f"{name}.mp3").write_bytes(mp3)
            print(f"{key}/{name}.mp3  {len(mp3)} bytes  {frames * 0.036:.2f} s  -{steps * tones.STEP_DB:.1f} dB")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="build XSPtune's own sets")
    b.add_argument("outdir", type=Path)
    b.add_argument("--set", action="append", dest="sets", choices=sorted(SETS))
    b.set_defaults(func=cmd_build)
    args = ap.parse_args()
    check_tools()
    args.func(args)


if __name__ == "__main__":
    main()
