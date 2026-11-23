"""Colours shared by the style sheet and the widgets that paint themselves.

The accent is the system accent colour (``QPalette.Accent``, Qt 6.6+). ``QPalette.Highlight`` is the text
selection colour on macOS (a pale blue), so it is not used for buttons, curves or sliders.
"""
from __future__ import annotations

from PySide6.QtGui import QColor, QPalette

STATUS = {   # (light, dark): at least 4.5:1 on cards and on the page in their mode
    "ok": ("#1e7b43", "#4cc77a"),
    "warning": ("#9a5b00", "#f0a830"),
    "danger": ("#c4271f", "#ff6b61"),
    "neutral": ("#6e6e6e", "#9a9a9a"),
}


def is_dark(pal: QPalette) -> bool:
    return pal.color(QPalette.Window).lightness() < 128


def accent(pal: QPalette) -> QColor:
    role = getattr(QPalette, "Accent", QPalette.Highlight)      # Qt < 6.6 has no Accent role
    return QColor(pal.color(role))


def status_color(kind: str, dark: bool) -> str:
    return STATUS[kind][1 if dark else 0]


def status_for(widget, kind: str) -> QColor:
    return QColor(status_color(kind, is_dark(widget.palette())))
