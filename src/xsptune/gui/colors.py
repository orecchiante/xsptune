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


def svg_icon(name: str, color, selected=None, size: int = 16):
    """One of XSPtune's own line icons (``gui/resources/<name>.svg``, drawn in black) in ``color``, plus an
    optional colour for the selected state. Rendered at 3x for Retina screens."""
    from importlib import resources

    from PySide6.QtCore import QByteArray, Qt
    from PySide6.QtGui import QIcon, QPainter, QPixmap
    from PySide6.QtSvg import QSvgRenderer
    source = resources.files("xsptune.gui").joinpath("resources", f"{name}.svg").read_text(encoding="utf-8")
    icon = QIcon()
    for mode, c in ((QIcon.Normal, color), (QIcon.Selected, selected or color)):
        ratio = 3
        pix = QPixmap(size * ratio, size * ratio)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        QSvgRenderer(QByteArray(source.replace("#000000", QColor(c).name()).encode())).render(painter)
        painter.end()
        pix.setDevicePixelRatio(ratio)
        icon.addPixmap(pix, mode)
    return icon


_UI_DIR: str | None = None


def ui_image(svg: str) -> str:
    """Path of a small SVG drawn at run time for the style sheet (it depends on the accent colour), kept in a
    private temporary folder that is removed when XSPtune quits."""
    import atexit
    import hashlib
    import os
    import shutil
    import tempfile
    global _UI_DIR
    if _UI_DIR is None:
        _UI_DIR = tempfile.mkdtemp(prefix="xsptune-ui-")                # mode 700
        atexit.register(shutil.rmtree, _UI_DIR, True)
    path = os.path.join(_UI_DIR, hashlib.sha256(svg.encode()).hexdigest()[:16] + ".svg")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(svg)
    return path.replace("\\", "/")


def radio_images(accent_name: str, dark: bool) -> dict:
    """Radio buttons in the current macOS look: a flat grey disc, or the accent colour with a white dot;
    keyboard focus adds a ring (not colour alone)."""
    off = '<circle cx="8" cy="8" r="7.5" fill="%s" fill-opacity="%s"/>' % (("#ffffff", "0.16") if dark else ("#000000", "0.1"))
    on = f'<circle cx="8" cy="8" r="7.5" fill="{accent_name}"/><circle cx="8" cy="8" r="3" fill="#ffffff"/>'
    ring = f'<circle cx="8" cy="8" r="6.9" fill="none" stroke="{accent_name}" stroke-width="1.4"/>'
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">%s</svg>'
    return {"radio_off": ui_image(svg % off), "radio_on": ui_image(svg % on),
            "radio_off_focus": ui_image(svg % (off + ring)),
            "radio_on_focus": ui_image(svg % (on + ring.replace(accent_name, "#ffffff").replace('r="6.9"', 'r="5.6"')))}
