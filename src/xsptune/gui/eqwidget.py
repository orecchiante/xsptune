"""Frequency-response plot for the equalizer page (QPainter, no extra dependencies)."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPalette, QPen
from PySide6.QtWidgets import QSizePolicy, QSlider, QWidget

from .. import eqcurve, effects
from .colors import accent as accent_color

GRID_HZ = [20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000]
LO, HI = 20.0, 20000.0


def hz_label(f: float) -> str:
    return f"{f / 1000:g}k" if f >= 1000 else f"{f:g}"


class CurveWidget(QWidget):
    """Draws up to three curves: the selected module (solid), its factory version (dashed) and the
    whole EQ chain (thin). Call :meth:`set_curves` with ``effects.read_eq`` dictionaries."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.freqs = eqcurve.log_frequencies(240, LO, HI)
        self.module: list[float] = []
        self.original: list[float] = []
        self.chain: list[float] = []
        self.markers: list[tuple[float, float]] = []    # (freq, gain) of editable bands
        self.highlight: int | None = None
        self.setMinimumHeight(120)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.setAccessibleName("EQ curve")
        self.setLayoutDirection(Qt.LeftToRight)       # charts read low → high frequency in every language

    def sizeHint(self) -> QSize:
        return QSize(640, 140)

    def set_curves(self, module: dict | None, original: dict | None, chain: list[dict]) -> None:
        f = self.freqs
        self.module = eqcurve.module_response(module, f) if module else []
        self.original = eqcurve.module_response(original, f) if original else []
        self.chain = eqcurve.chain_response(chain, f) if len(chain) > 1 else []
        bands = [b for b in (module or {}).get("bands", [])
                 if b.get("enabled") and b.get("type") in ("peak", "lowshelf", "highshelf", "lowshelf_q", "highshelf_q")]
        at = [b["freq_hz"] for b in bands]
        self.markers = list(zip(at, eqcurve.module_response(module, at))) if bands else []
        self.update()

    # ------------------------------------------------------------------------------- geometry
    def _range(self) -> float:
        """The band sliders' scale (±18 dB), so a band at the top of its slider is at the top of the chart;
        wider only if the selected equalizer goes beyond it. The combined line may run off the chart."""
        peak = max([abs(v) for c in (self.module, self.original) for v in c] + [effects.BAND_RANGE[1]])
        return float(min(30, 6 * math.ceil(peak / 6)))

    def _x(self, rect: QRectF, f: float) -> float:
        t = (math.log10(f) - math.log10(LO)) / (math.log10(HI) - math.log10(LO))
        return rect.left() + t * rect.width()

    def _y(self, rect: QRectF, db: float, rng: float) -> float:
        return rect.center().y() - db / rng * rect.height() / 2

    # ------------------------------------------------------------------------------- painting
    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pal = self.palette()
        text = pal.color(QPalette.WindowText)
        faint = QColor(text)
        faint.setAlphaF(0.12)
        mid = QColor(text)
        mid.setAlphaF(0.45)
        context = QColor(text)                       # factory and combined lines: context, not the focus
        context.setAlphaF(0.30)
        accent = accent_color(pal)
        font = QFont(self.font())
        font.setPointSizeF(max(7.0, font.pointSizeF() * 0.82))
        p.setFont(font)
        fm = p.fontMetrics()

        rect = QRectF(self.rect()).adjusted(fm.horizontalAdvance("-24 dB") + 10, 8, -10, -(fm.height() + 8))
        # no background: the chart sits on its card, in light and dark mode alike
        rng = self._range()

        # grid
        p.setPen(QPen(faint, 1))
        for f in GRID_HZ:
            x = self._x(rect, f)
            p.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
        step = 6 if rng <= 18 else 12
        ticks = sorted({k * step for k in range(-int(rng // step), int(rng // step) + 1)})
        for db in ticks:
            y = self._y(rect, db, rng)
            p.setPen(QPen(mid if db == 0 else faint, 1))
            p.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            p.setPen(mid)
            label = "\u200e" + (f"{db:+.0f} dB" if db else "0 dB")     # LRM: keep "+12 dB" order in RTL
            p.drawText(QRectF(0, y - fm.height() / 2, rect.left() - 6, fm.height()), Qt.AlignRight | Qt.AlignVCenter, label)
        p.setPen(mid)
        for f in GRID_HZ:
            x = self._x(rect, f)
            w = fm.horizontalAdvance(hz_label(f)) + 4
            p.drawText(QRectF(x - w / 2, rect.bottom() + 4, w, fm.height()), Qt.AlignCenter, hz_label(f))

        def curve(values, pen):
            if not values:
                return
            path = QPainterPath()
            for i, (f, v) in enumerate(zip(self.freqs, values)):
                pt = QPointF(self._x(rect, f), self._y(rect, max(-rng, min(rng, v)), rng))
                path.moveTo(pt) if i == 0 else path.lineTo(pt)
            p.setPen(pen)
            p.drawPath(path)

        p.save()
        p.setClipRect(rect.adjusted(-1, -1, 1, 1))
        curve(self.chain, QPen(context, 1.0))
        curve(self.original, QPen(context, 1.5, Qt.DashLine))
        curve(self.module, QPen(accent, 2.6))
        for i, (f, g) in enumerate(self.markers):
            pt = QPointF(self._x(rect, f), self._y(rect, max(-rng, min(rng, g)), rng))
            r = 5.5 if i == self.highlight else 3.5
            p.setPen(QPen(pal.color(QPalette.Base), 1.5))
            p.setBrush(accent)
            p.drawEllipse(pt, r, r)
        p.restore()
        p.end()


class LegendWidget(QWidget):
    """One line of line samples and labels under the curve (solid / dashed / thin), drawn like the curve."""

    def __init__(self, items: list[tuple[str, str]], parent=None):
        super().__init__(parent)
        self.items = items
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def sizeHint(self) -> QSize:
        return QSize(400, self.fontMetrics().height() + 6)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pal = self.palette()
        text = pal.color(QPalette.WindowText)
        muted = QColor(text)
        muted.setAlphaF(0.62)
        context = QColor(text)
        context.setAlphaF(0.30)
        pens = {"solid": QPen(accent_color(pal), 2.6), "dashed": QPen(context, 1.5, Qt.DashLine),
                "thin": QPen(context, 1.0)}
        fm = self.fontMetrics()
        rtl = self.layoutDirection() == Qt.RightToLeft
        x, y = (self.width() - 2.0 if rtl else 2.0), self.height() / 2
        for kind, label in self.items:
            w = fm.horizontalAdvance(label)
            x0, x1 = (x - 22, x) if rtl else (x, x + 22)
            p.setPen(pens[kind])
            p.drawLine(QPointF(x0, y), QPointF(x1, y))
            tx = x1 + 6 if not rtl else x0 - 6 - w
            p.setPen(muted)
            p.drawText(QRectF(tx, 0, w + 2, self.height()), Qt.AlignVCenter | Qt.AlignLeft, label)
            x = tx + w + 20 if not rtl else tx - 20
        p.end()


class BandSlider(QSlider):
    """Slider whose fill starts at 0 dB, so a flat band shows no colour at all (vertical for the bands,
    horizontal for the overall level).

    Painting and mouse handling are custom (the native slider always fills from the minimum, which made
    every band look boosted); keyboard, wheel and accessibility come from QSlider.
    """
    HANDLE = 7

    def __init__(self, orientation=Qt.Vertical, parent=None):
        super().__init__(orientation, parent)
        self.setFocusPolicy(Qt.StrongFocus)
        if orientation == Qt.Vertical:
            self.setMinimumWidth(28)
        else:
            self.setLayoutDirection(Qt.LeftToRight)   # low → high, like the chart
            self.setMinimumHeight(28)

    def _vertical(self) -> bool:
        return self.orientation() == Qt.Vertical

    def _track(self) -> QRectF:
        r = self.HANDLE + 4
        if self._vertical():
            return QRectF(self.width() / 2 - 2, r, 4, max(1.0, self.height() - 2 * r))
        return QRectF(r, self.height() / 2 - 2, max(1.0, self.width() - 2 * r), 4)

    def _pos(self, value: int) -> float:
        t = self._track()
        frac = (value - self.minimum()) / ((self.maximum() - self.minimum()) or 1)
        return t.bottom() - frac * t.height() if self._vertical() else t.left() + frac * t.width()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pal = self.palette()
        text = pal.color(QPalette.WindowText)
        track = QColor(text)
        track.setAlphaF(0.18)
        accent = accent_color(pal)
        if not self.isEnabled():
            accent = track
        t = self._track()
        p.setPen(Qt.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(t, 2, 2)
        zero, here = self._pos(0), self._pos(self.value())
        p.setBrush(accent)
        mark = QColor(text)
        mark.setAlphaF(0.45)
        c = t.center()
        if self._vertical():
            p.drawRoundedRect(QRectF(t.left(), min(zero, here), t.width(), abs(zero - here)), 2, 2)
            p.setPen(QPen(mark, 1.5))
            p.drawLine(QPointF(c.x() - 8, zero), QPointF(c.x() + 8, zero))
            centre = QPointF(c.x(), here)
        else:
            p.drawRoundedRect(QRectF(min(zero, here), t.top(), abs(zero - here), t.height()), 2, 2)
            p.setPen(QPen(mark, 1.5))
            p.drawLine(QPointF(zero, c.y() - 8), QPointF(zero, c.y() + 8))
            centre = QPointF(here, c.y())
        if self.hasFocus():                          # keyboard focus: a clear ring in the accent colour
            ring = QColor(accent)
            ring.setAlphaF(0.45)
            p.setPen(QPen(ring, 3.5))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(centre, self.HANDLE + 2, self.HANDLE + 2)
        p.setPen(QPen(accent if self.hasFocus() else QColor(0, 0, 0, 70), 1.2))
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(centre, self.HANDLE, self.HANDLE)
        p.end()

    def _value_at(self, pos) -> int:
        t = self._track()
        if self._vertical():
            frac = (t.bottom() - pos.y()) / (t.height() or 1)
        else:
            frac = (pos.x() - t.left()) / (t.width() or 1)
        return round(self.minimum() + max(0.0, min(1.0, frac)) * (self.maximum() - self.minimum()))

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.setFocus(Qt.MouseFocusReason)
            self.setSliderDown(True)
            self.setValue(self._value_at(event.position()))
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self.isSliderDown():
            self.setValue(self._value_at(event.position()))
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        if self.isSliderDown():
            self.setSliderDown(False)
            event.accept()
