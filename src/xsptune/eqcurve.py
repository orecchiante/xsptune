"""Frequency response of EQ modules, for display (RBJ "Audio EQ Cookbook" biquads).

Pure Python, no dependencies. The speaker's exact DSP sample rate is not documented; 44.1 kHz is used,
which only affects the drawing near the top of the audible range.
"""
from __future__ import annotations

import cmath
import math

FS = 44100.0


def log_frequencies(n: int = 200, lo: float = 20.0, hi: float = 20000.0) -> list[float]:
    return [lo * (hi / lo) ** (i / (n - 1)) for i in range(n)]


def _coeffs(kind: str, f0: float, gain_db: float, q: float):
    if f0 <= 0 or f0 >= FS / 2 or q <= 0:
        return None
    a = 10 ** (gain_db / 40)
    w0 = 2 * math.pi * f0 / FS
    cw, sw = math.cos(w0), math.sin(w0)
    alpha = sw / (2 * q)
    if kind == "peak":
        b = (1 + alpha * a, -2 * cw, 1 - alpha * a)
        den = (1 + alpha / a, -2 * cw, 1 - alpha / a)
    elif kind == "lowpass":
        b = ((1 - cw) / 2, 1 - cw, (1 - cw) / 2)
        den = (1 + alpha, -2 * cw, 1 - alpha)
    elif kind == "highpass":
        b = ((1 + cw) / 2, -(1 + cw), (1 + cw) / 2)
        den = (1 + alpha, -2 * cw, 1 - alpha)
    elif kind in ("lowshelf", "lowshelf_q"):
        s = 2 * math.sqrt(a) * alpha
        b = (a * ((a + 1) - (a - 1) * cw + s), 2 * a * ((a - 1) - (a + 1) * cw), a * ((a + 1) - (a - 1) * cw - s))
        den = ((a + 1) + (a - 1) * cw + s, -2 * ((a - 1) + (a + 1) * cw), (a + 1) + (a - 1) * cw - s)
    elif kind in ("highshelf", "highshelf_q"):
        s = 2 * math.sqrt(a) * alpha
        b = (a * ((a + 1) + (a - 1) * cw + s), -2 * a * ((a - 1) + (a + 1) * cw), a * ((a + 1) + (a - 1) * cw - s))
        den = ((a + 1) - (a - 1) * cw + s, 2 * ((a - 1) - (a + 1) * cw), (a + 1) - (a - 1) * cw - s)
    else:
        return None                      # advanced HP/LP (order stored in the gain field) are not drawn
    return b, den


def band_response(band: dict, freqs: list[float]) -> list[float]:
    """Magnitude in dB of one band (as returned by ``effects.read_eq``) at ``freqs``."""
    if not band.get("enabled", True):
        return [0.0] * len(freqs)
    c = _coeffs(band["type"], band["freq_hz"], band["gain_db"], band["q"])
    if c is None:
        return [0.0] * len(freqs)
    b, a = c
    out = []
    for f in freqs:
        z = cmath.exp(-1j * 2 * math.pi * f / FS)
        h = (b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z)
        out.append(20 * math.log10(max(abs(h), 1e-9)))
    return out


def module_response(eq: dict, freqs: list[float]) -> list[float]:
    """Global gain plus every enabled band of one EQ module."""
    total = [eq["global_gain_db"]] * len(freqs)
    for band in eq["bands"]:
        total = [t + r for t, r in zip(total, band_response(band, freqs))]
    return total


def chain_response(modules: list[dict], freqs: list[float]) -> list[float]:
    """Sum of several EQ modules in series (ignores the DRCs, which depend on the signal level)."""
    total = [0.0] * len(freqs)
    for m in modules:
        total = [t + r for t, r in zip(total, module_response(m, freqs))]
    return total
