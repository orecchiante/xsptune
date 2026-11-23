"""Regenerate the application icons from the SVG sources (no extra dependencies: PySide6's QtSvg).

    python tools/make_icons.py

* ``src/xsptune/gui/resources/xsptune.svg``: the icon (64 px and up).
* ``src/xsptune/gui/resources/xsptune-small.svg``: simplified drawing used at 16 and 32 px (and 24, 48 in
  the Windows icon), where the full drawing's details turn into noise.

Writes ``src/xsptune/gui/resources/xsptune.png`` (512 px, window and Dock icon), ``packaging/xsptune.ico``
(PNG entries 16–256) and, on macOS, ``packaging/xsptune.icns`` (via ``iconutil``).
"""
from __future__ import annotations

import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage, QPainter  # noqa: E402
from PySide6.QtSvg import QSvgRenderer  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "src" / "xsptune" / "gui" / "resources"
PACK = ROOT / "packaging"
SMALL_UP_TO = 48          # pixel sizes up to this use the simplified drawing


def render(size: int) -> bytes:
    svg = RES / ("xsptune-small.svg" if size <= SMALL_UP_TO else "xsptune.svg")
    renderer = QSvgRenderer(str(svg))
    if not renderer.isValid():
        raise SystemExit(f"cannot read {svg}")
    img = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    renderer.render(p)
    p.end()
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(data)


def write_ico(path: Path, sizes=(16, 24, 32, 48, 64, 128, 256)) -> None:
    """ICO with PNG entries (Windows Vista and later)."""
    images = [render(s) for s in sizes]
    head = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = b""
    for s, png in zip(sizes, images):
        entries += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(png), offset)
        offset += len(png)
    path.write_bytes(head + entries + b"".join(images))


def write_icns(path: Path) -> None:
    if sys.platform != "darwin" or not shutil.which("iconutil"):
        print("iconutil not available (macOS only): xsptune.icns left as it is")
        return
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / "xsptune.iconset"
        iconset.mkdir()
        for base in (16, 32, 128, 256, 512):
            (iconset / f"icon_{base}x{base}.png").write_bytes(render(base))
            (iconset / f"icon_{base}x{base}@2x.png").write_bytes(render(base * 2))
        subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(path)], check=True)


def main() -> None:
    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841 - QPainter needs it
    (RES / "xsptune.png").write_bytes(render(512))
    write_ico(PACK / "xsptune.ico")
    write_icns(PACK / "xsptune.icns")
    print("icons written:", RES / "xsptune.png", PACK / "xsptune.ico", PACK / "xsptune.icns")


if __name__ == "__main__":
    main()
