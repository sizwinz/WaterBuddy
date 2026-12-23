"""Reusable high-craft PySide6 widgets for Water Buddy v2."""
from __future__ import annotations

import datetime as dt
import math
from typing import Callable

from PIL import Image
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QImage,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QPushButton, QToolTip, QWidget

from water_buddy.graphics import character
from water_buddy.graphics.sprite_loader import AnimationBank


def pil_to_qpixmap(img: Image.Image) -> QPixmap:
    """Convert an RGBA PIL Image safely into an owning QPixmap."""
    rgba = img.convert("RGBA")
    data = rgba.tobytes("raw", "RGBA")
    qimg = QImage(data, rgba.width, rgba.height, rgba.width * 4, QImage.Format_RGBA8888).copy()
    return QPixmap.fromImage(qimg)


class DripsyStageWidget(QWidget):
    """Animated live mascot stage supporting procedural Dripsy 2.0 and custom sprite banks."""

    clicked = Signal()

    def __init__(
        self,
        size: int = 160,
        color: str = "#4CC3F7",
        accessory: str = "leaf",
        hydration_ratio: float = 0.55,
        show_water_fill: bool = True,
        interactive_poke: bool = True,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._display_size = size
        self._color = color
        self._accessory = accessory
        self._hydration = max(0.0, min(1.0, hydration_ratio))
        self._show_water_fill = show_water_fill
        self._interactive_poke = interactive_poke
        self._state = "idle"
        self._base_state = "idle"
        self._frame_idx = 0
        self._custom_bank: AnimationBank | None = None
        self._pixmap_cache: dict[tuple[str, int], QPixmap] = {}
        self._proc_cache: dict[tuple[str, int, str, str, int, bool], QPixmap] = {}
        self._on_once_done: Callable[[], None] | None = None
        self._once_loops_left = 0

        self.setFixedSize(size, size)
        self.setAttribute(Qt.WA_TranslucentBackground)
        if interactive_poke:
            self.setCursor(Qt.PointingHandCursor)
            self.setToolTip("Click to wave!")

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._advance_frame)
        self._timer.start(self._current_interval_ms())

    def set_appearance(
        self,
        color: str | None = None,
        accessory: str | None = None,
        hydration_ratio: float | None = None,
        show_water_fill: bool | None = None,
    ) -> None:
        changed = False
        if color is not None and color != self._color:
            self._color = color
            changed = True
        if accessory is not None and accessory != self._accessory:
            self._accessory = accessory
            changed = True
        if hydration_ratio is not None:
            bucketed = max(0.0, min(1.0, hydration_ratio))
            if abs(bucketed - self._hydration) > 0.02:
                self._hydration = bucketed
                changed = True
        if show_water_fill is not None and show_water_fill != self._show_water_fill:
            self._show_water_fill = show_water_fill
            changed = True
        if changed:
            self._proc_cache.clear()
            self.update()

    def set_custom_bank(self, bank: AnimationBank | None) -> None:
        self._custom_bank = bank
        self._pixmap_cache.clear()
        self._frame_idx = 0
        self._timer.setInterval(self._current_interval_ms())
        self.update()

    def set_state(self, state: str, loops: int = 0, then_state: str | None = None, on_done: Callable[[], None] | None = None) -> None:
        self._state = state
        self._frame_idx = 0
        self._once_loops_left = loops
        self._base_state = then_state if then_state else state
        self._on_once_done = on_done
        self._timer.setInterval(self._current_interval_ms())
        self.update()

    def state(self) -> str:
        return self._state

    def _is_custom(self) -> bool:
        return bool(self._custom_bank and self._custom_bank.source == "custom")

    def _frame_count(self, state: str) -> int:
        if self._is_custom() and self._custom_bank:
            seq = self._custom_bank.frames.get(state) or self._custom_bank.frames.get("idle") or []
            return max(1, len(seq))
        return max(1, character.STATE_FRAME_COUNTS.get(state, 16))

    def _current_interval_ms(self) -> int:
        if self._is_custom() and self._custom_bank:
            durs = self._custom_bank.durations_ms.get(self._state)
            if durs:
                return max(25, min(250, durs[self._frame_idx % len(durs)]))
        fps = character.STATE_FPS.get(self._state, 14)
        return max(30, int(round(1000.0 / max(1, fps))))

    def _advance_frame(self) -> None:
        count = self._frame_count(self._state)
        self._frame_idx += 1
        if self._frame_idx >= count:
            self._frame_idx = 0
            if self._once_loops_left > 0:
                self._once_loops_left -= 1
                if self._once_loops_left == 0:
                    cb = self._on_once_done
                    self._on_once_done = None
                    if self._base_state != self._state:
                        self._state = self._base_state
                    if cb:
                        cb()
        self._timer.setInterval(self._current_interval_ms())
        self.update()

    def _get_pixmap(self) -> QPixmap:
        if self._is_custom() and self._custom_bank:
            seq = self._custom_bank.frames.get(self._state) or self._custom_bank.frames.get("idle")
            if seq:
                idx = self._frame_idx % len(seq)
                key = (self._state, idx)
                pm = self._pixmap_cache.get(key)
                if pm is None:
                    pm = pil_to_qpixmap(seq[idx])
                    self._pixmap_cache[key] = pm
                return pm

        count = self._frame_count(self._state)
        idx = self._frame_idx % count
        fill_bucket = int(round(self._hydration * 10))
        pkey = (self._state, idx, self._color, self._accessory, fill_bucket, self._show_water_fill)
        pm = self._proc_cache.get(pkey)
        if pm is None:
            phase = idx / float(max(1, count))
            pose = character.compute_pose(self._state, phase, hydration_ratio=fill_bucket / 10.0)
            dpr = max(1.0, min(2.0, self.devicePixelRatioF()))
            render_sz = int(round(self._display_size * dpr))
            img = character.render_character(
                size=render_sz,
                color=self._color,
                pose=pose,
                accessory=self._accessory,
                show_shadow=True,
                show_water_fill=self._show_water_fill,
                supersample=2,
            )
            pm = pil_to_qpixmap(img)
            pm.setDevicePixelRatio(dpr)
            if len(self._proc_cache) > 220:
                self._proc_cache.clear()
            self._proc_cache[pkey] = pm
        return pm

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        pm = self._get_pixmap()
        target = QRectF(0, 0, self.width(), self.height())
        painter.drawPixmap(target.toRect(), pm)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self._interactive_poke and event.button() == Qt.LeftButton:
            self.set_state("happy", loops=1, then_state="idle")
            self.clicked.emit()
        super().mousePressEvent(event)

    def pause(self) -> None:
        self._timer.stop()

    def resume(self) -> None:
        if not self._timer.isActive():
            self._timer.start(self._current_interval_ms())


class HydrationRingWidget(QWidget):
    """Circular QPainter hydration progress ring with crisp centered numbers."""

    def __init__(self, size: int = 164, parent: QWidget | None = None):
        super().__init__(parent)
        self._count = 0
        self._goal = 8
        self._ml = 0
        self._accent = QColor("#4CC3F7")
        self._track = QColor("#24324F")
        self._text = QColor("#F1F5F9")
        self._muted = QColor("#94A3B8")
        self.setFixedSize(size, size)

    def set_theme_colors(self, accent: str, track: str, text: str, muted: str) -> None:
        self._accent = QColor(accent)
        self._track = QColor(track)
        self._text = QColor(text)
        self._muted = QColor(muted)
        self.update()

    def set_progress(self, count: int, goal: int, glass_ml: int = 250) -> None:
        self._count = max(0, int(count))
        self._goal = max(1, int(goal))
        self._ml = self._count * max(1, int(glass_ml))
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        w, h = self.width(), self.height()
        stroke = 13
        rect = QRectF(stroke, stroke, w - 2 * stroke, h - 2 * stroke)

        # Background track
        track_pen = QPen(self._track, stroke, Qt.SolidLine, Qt.RoundCap)
        p.setPen(track_pen)
        p.drawArc(rect, 0, 360 * 16)

        pct = min(1.0, self._count / float(self._goal))
        if pct > 0:
            arc_color = QColor("#34D399") if pct >= 1.0 else self._accent
            arc_pen = QPen(arc_color, stroke, Qt.SolidLine, Qt.RoundCap)
            p.setPen(arc_pen)
            p.drawArc(rect, 90 * 16, int(-pct * 360 * 16))

        # Centered stats text
        p.setPen(self._text)
        big_font = QFont()
        big_font.setPointSize(20)
        big_font.setBold(True)
        p.setFont(big_font)
        p.drawText(QRectF(0, h * 0.28, w, 38), Qt.AlignCenter, f"{self._count} / {self._goal}")

        pct_font = QFont()
        pct_font.setPointSize(9)
        pct_font.setBold(True)
        p.setFont(pct_font)
        p.setPen(QColor("#34D399") if pct >= 1.0 else self._accent)
        p.drawText(QRectF(0, h * 0.52, w, 20), Qt.AlignCenter, f"{int(round(pct * 100))}% goal")

        ml_font = QFont()
        ml_font.setPointSize(8)
        p.setFont(ml_font)
        p.setPen(self._muted)
        p.drawText(QRectF(0, h * 0.65, w, 18), Qt.AlignCenter, f"{self._ml:,} ml today")


class HistoryBarChartWidget(QWidget):
    """Interactive rounded-bar hydration history chart with dashed goal line & hover tooltips."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._data: list[tuple[str, int]] = []
        self._goal = 8
        self._accent = QColor("#4CC3F7")
        self._goal_met = QColor("#34D399")
        self._track = QColor("#24324F")
        self._text = QColor("#94A3B8")
        self._goal_line = QColor("#FBBF24")
        self._hover_idx = -1
        self._bar_rects: list[QRectF] = []
        self.setMinimumHeight(170)
        self.setMouseTracking(True)

    def set_theme_colors(self, accent: str, track: str, text: str) -> None:
        self._accent = QColor(accent)
        self._track = QColor(track)
        self._text = QColor(text)
        self.update()

    def set_data(self, history: list[tuple[str, int]], goal: int) -> None:
        self._data = list(history)
        self._goal = max(1, int(goal))
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        self._bar_rects = []

        if not self._data:
            p.setPen(self._text)
            p.drawText(self.rect(), Qt.AlignCenter, "No hydration history yet")
            return

        w, h = self.width(), self.height()
        left_pad, right_pad, top_pad, bot_pad = 32, 14, 18, 28
        plot_w = max(10, w - left_pad - right_pad)
        plot_h = max(10, h - top_pad - bot_pad)

        max_val = max(self._goal + 1, max((v for _, v in self._data), default=self._goal))
        n = len(self._data)
        slot_w = plot_w / float(n)
        bar_w = max(6.0, min(36.0, slot_w * 0.58))

        # Horizontal goal dashed line
        gy = top_pad + plot_h * (1.0 - self._goal / float(max_val))
        pen = QPen(self._goal_line, 1.3, Qt.DashLine)
        p.setPen(pen)
        p.drawLine(QPointF(left_pad, gy), QPointF(w - right_pad, gy))

        # Goal label
        sm = QFont()
        sm.setPointSize(7)
        sm.setBold(True)
        p.setFont(sm)
        p.setPen(self._goal_line)
        p.drawText(QRectF(2, gy - 8, left_pad - 6, 16), Qt.AlignRight | Qt.AlignVCenter, str(self._goal))

        lbl_font = QFont()
        lbl_font.setPointSize(7)
        p.setFont(lbl_font)

        show_every = 1 if n <= 10 else (2 if n <= 16 else 4)
        for idx, (day_iso, val) in enumerate(self._data):
            cx = left_pad + slot_w * (idx + 0.5)
            bx = cx - bar_w / 2.0

            # Subtle background track pill
            track_rect = QRectF(bx, top_pad, bar_w, plot_h)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(self._track.red(), self._track.green(), self._track.blue(), 80))
            p.drawRoundedRect(track_rect, 5, 5)

            bh = max(4.0 if val > 0 else 0.0, plot_h * (min(val, max_val) / float(max_val)))
            bar_rect = QRectF(bx, top_pad + plot_h - bh, bar_w, bh)
            self._bar_rects.append(track_rect)

            if val > 0:
                base_col = self._goal_met if val >= self._goal else self._accent
                grad = QLinearGradient(bar_rect.topLeft(), bar_rect.bottomLeft())
                grad.setColorAt(0.0, base_col.lighter(118 if idx == self._hover_idx else 105))
                grad.setColorAt(1.0, base_col.darker(115))
                p.setBrush(grad)
                p.drawRoundedRect(bar_rect, 5, 5)

            if idx == self._hover_idx or (idx % show_every == 0 or idx == n - 1):
                try:
                    d_obj = dt.date.fromisoformat(day_iso)
                    short = d_obj.strftime("%a") if n <= 7 else d_obj.strftime("%d")
                except ValueError:
                    short = day_iso[-2:]
                p.setPen(self._accent if idx == n - 1 else self._text)
                p.drawText(QRectF(cx - 18, h - bot_pad + 6, 36, 18), Qt.AlignCenter, short)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos = event.position()
        hit = -1
        for idx, rect in enumerate(self._bar_rects):
            if rect.contains(pos):
                hit = idx
                break
        if hit != self._hover_idx:
            self._hover_idx = hit
            self.update()
        if hit >= 0:
            day_iso, val = self._data[hit]
            status = "Goal met!" if val >= self._goal else f"{self._goal - val} to go"
            QToolTip.showText(event.globalPosition().toPoint(), f"{day_iso}: {val}/{self._goal} ({status})", self)
        super().mouseMoveEvent(event)

    def leaveEvent(self, _event) -> None:
        if self._hover_idx != -1:
            self._hover_idx = -1
            self.update()
        super().leaveEvent(_event)


class ColorSwatchButton(QPushButton):
    """Circular color palette swatch button."""

    def __init__(self, hex_color: str, tooltip: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.hex_color = hex_color
        self._selected = False
        self.setFixedSize(30, 30)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tooltip or hex_color)

    def set_selected(self, selected: bool) -> None:
        self._selected = selected
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self._selected:
            p.setPen(QPen(QColor("#FFFFFF"), 2.4))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QRectF(2, 2, 26, 26))
        p.setPen(QPen(QColor(0, 0, 0, 70), 1))
        p.setBrush(QColor(self.hex_color))
        p.drawEllipse(QRectF(5, 5, 20, 20))
