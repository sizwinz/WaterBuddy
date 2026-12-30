"""Reusable PySide6 components for Water Buddy v2."""
from __future__ import annotations

import datetime as dt
import math
from typing import Any, Callable

from PIL import Image
from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QTimeEdit,
    QToolTip,
    QWidget,
)

from water_buddy.graphics import character
from water_buddy.graphics.sprite_loader import AnimationBank
from water_buddy.ui.theme import ThemePalette, apply_tabular_figures, resolve_ui_font


def pil_to_qpixmap(img: Image.Image) -> QPixmap:
    """Convert an RGBA PIL Image safely into an owning QPixmap."""
    rgba = img.convert("RGBA")
    data = rgba.tobytes("raw", "RGBA")
    qimg = QImage(data, rgba.width, rgba.height, rgba.width * 4, QImage.Format_RGBA8888).copy()
    return QPixmap.fromImage(qimg)


def _draw_chevron(painter: QPainter, cx: float, cy: float, half_w: float, height: float, down: bool, color: QColor) -> None:
    pen = QPen(color, 1.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    if down:
        painter.drawLine(QPointF(cx - half_w, cy - height / 2), QPointF(cx, cy + height / 2))
        painter.drawLine(QPointF(cx, cy + height / 2), QPointF(cx + half_w, cy - height / 2))
    else:
        painter.drawLine(QPointF(cx - half_w, cy + height / 2), QPointF(cx, cy - height / 2))
        painter.drawLine(QPointF(cx, cy - height / 2), QPointF(cx + half_w, cy + height / 2))


class ChevronComboBox(QComboBox):
    """QComboBox with a crisp DPI-independent vector chevron."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._chevron_color = QColor("#8B8B92")

    def set_chevron_color(self, hex_color: str) -> None:
        self._chevron_color = QColor(hex_color)
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        color = self._chevron_color if self.isEnabled() else QColor(self._chevron_color.red(), self._chevron_color.green(), self._chevron_color.blue(), 110)
        _draw_chevron(painter, self.width() - 13.0, self.height() / 2.0, 3.8, 3.6, down=True, color=color)


class StepperSpinBox(QSpinBox):
    """QSpinBox with crisp vector up/down chevrons visible in both dark and light themes."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._chevron_color = QColor("#8B8B92")

    def set_chevron_color(self, hex_color: str) -> None:
        self._chevron_color = QColor(hex_color)
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        color = self._chevron_color if self.isEnabled() else QColor(self._chevron_color.red(), self._chevron_color.green(), self._chevron_color.blue(), 110)
        cx = self.width() - 11.5
        mid = self.height() / 2.0
        _draw_chevron(painter, cx, mid - 4.2, 3.0, 2.8, down=False, color=color)
        _draw_chevron(painter, cx, mid + 4.2, 3.0, 2.8, down=True, color=color)


class StepperTimeEdit(QTimeEdit):
    """QTimeEdit with crisp vector up/down chevrons visible in both dark and light themes."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._chevron_color = QColor("#8B8B92")

    def set_chevron_color(self, hex_color: str) -> None:
        self._chevron_color = QColor(hex_color)
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        color = self._chevron_color if self.isEnabled() else QColor(self._chevron_color.red(), self._chevron_color.green(), self._chevron_color.blue(), 110)
        cx = self.width() - 11.5
        mid = self.height() / 2.0
        _draw_chevron(painter, cx, mid - 4.2, 3.0, 2.8, down=False, color=color)
        _draw_chevron(painter, cx, mid + 4.2, 3.0, 2.8, down=True, color=color)


class NavButton(QPushButton):
    """Sidebar navigation item with a crisp 16px outline vector icon."""

    def __init__(self, label: str, icon_name: str, parent: QWidget | None = None):
        super().__init__(label, parent)
        self._icon_name = icon_name
        self._active_color = QColor("#F4F4F5")
        self._inactive_color = QColor("#8B8B92")
        self._bg_fill = QColor("#0C0C0D")
        self._active_bg = QColor("#1D1D20")
        self.setCheckable(True)
        self.setProperty("role", "nav")
        self.setCursor(Qt.PointingHandCursor)

    def set_theme_colors(self, active: str, inactive: str, bg: str, active_bg: str) -> None:
        self._active_color = QColor(active)
        self._inactive_color = QColor(inactive)
        self._bg_fill = QColor(bg)
        self._active_bg = QColor(active_bg)
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        stroke = self._active_color if self.isChecked() else self._inactive_color
        p.setPen(QPen(stroke, 1.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        ox = 11.0
        oy = (self.height() - 16.0) / 2.0
        self._draw_icon(p, ox, oy)

    def _draw_icon(self, p: QPainter, x: float, y: float) -> None:
        if self._icon_name == "dashboard":
            p.drawRoundedRect(QRectF(x + 1.5, y + 1.5, 5.5, 5.5), 1, 1)
            p.drawRoundedRect(QRectF(x + 9.0, y + 1.5, 5.5, 5.5), 1, 1)
            p.drawRoundedRect(QRectF(x + 1.5, y + 9.0, 5.5, 5.5), 1, 1)
            p.drawRoundedRect(QRectF(x + 9.0, y + 9.0, 5.5, 5.5), 1, 1)
        elif self._icon_name == "schedule":
            p.drawEllipse(QRectF(x + 1.5, y + 1.5, 13.0, 13.0))
            p.drawLine(QPointF(x + 8.0, y + 4.5), QPointF(x + 8.0, y + 8.2))
            p.drawLine(QPointF(x + 8.0, y + 8.2), QPointF(x + 10.8, y + 9.8))
        elif self._icon_name == "mascot":
            drop = QPainterPath()
            drop.moveTo(x + 8, y + 1.5)
            drop.cubicTo(x + 12, y + 6, x + 13.5, y + 8.5, x + 13.5, y + 10.5)
            drop.cubicTo(x + 13.5, y + 13.2, x + 11.1, y + 14.5, x + 8, y + 14.5)
            drop.cubicTo(x + 4.9, y + 14.5, x + 2.5, y + 13.2, x + 2.5, y + 10.5)
            drop.cubicTo(x + 2.5, y + 8.5, x + 4, y + 6, x + 8, y + 1.5)
            p.drawPath(drop)
        elif self._icon_name == "history":
            p.drawLine(QPointF(x + 2.5, y + 13.5), QPointF(x + 13.5, y + 13.5))
            p.drawLine(QPointF(x + 4.0, y + 13.5), QPointF(x + 4.0, y + 8.5))
            p.drawLine(QPointF(x + 8.0, y + 13.5), QPointF(x + 8.0, y + 4.0))
            p.drawLine(QPointF(x + 12.0, y + 13.5), QPointF(x + 12.0, y + 6.5))
        elif self._icon_name == "diagnostics":
            pts = [
                QPointF(x + 1.5, y + 8.5),
                QPointF(x + 4.5, y + 8.5),
                QPointF(x + 6.5, y + 3.0),
                QPointF(x + 9.5, y + 13.0),
                QPointF(x + 11.5, y + 8.5),
                QPointF(x + 14.5, y + 8.5),
            ]
            for i in range(len(pts) - 1):
                p.drawLine(pts[i], pts[i + 1])


class StatusPill(QLabel):
    """Compact semantic pill with WCAG AA contrast on dark and light themes."""

    def __init__(self, text: str = "", tone: str = "neutral", parent: QWidget | None = None):
        super().__init__(text, parent)
        self._tone = tone
        self.setAlignment(Qt.AlignCenter)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self._colors = {
            "positive": ("#12261B", "#3FC07A", "#204A33"),
            "warning": ("#282012", "#E5A93C", "#4A3A19"),
            "negative": ("#2A1517", "#E86B6B", "#4F2427"),
            "accent": ("#10282C", "#4CC3F7", "#1F4B57"),
            "neutral": ("#1D1D20", "#A8A8AE", "#34343B"),
        }
        self._apply()

    def apply_palette(self, pal: ThemePalette) -> None:
        self._colors = {
            "positive": (pal.success_soft, pal.success, pal.border_strong),
            "warning": (pal.warning_soft, pal.warning, pal.border_strong),
            "negative": (pal.danger_soft, pal.danger, pal.danger),
            "accent": (pal.accent_soft, pal.accent, pal.border_strong),
            "neutral": (pal.card_alt, pal.text_muted, pal.border_strong),
        }
        self._apply()

    def set_status(self, text: str, tone: str | None = None) -> None:
        if tone is not None:
            self._tone = tone
        self.setText(text)
        self._apply()

    def _apply(self) -> None:
        bg, fg, border = self._colors.get(self._tone, self._colors["neutral"])
        self.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border: 1px solid {border};"
            " border-radius: 4px; padding: 2px 8px; font-size: 11px; font-weight: 500;"
        )


class ToggleSwitch(QAbstractButton):
    """Crisp pill toggle switch compatible with QCheckBox API (isChecked/setChecked/stateChanged)."""

    stateChanged = Signal(int)

    def __init__(self, text: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(36, 20)
        self._on_color = QColor("#3FC07A")
        self._off_bg = QColor("#09090A")
        self._off_border = QColor("#34343B")
        self._thumb_off = QColor("#A8A8AE")
        self._thumb_on = QColor("#0C0C0D")
        self._focus_color = QColor("#4CC3F7")
        self._thumb_pos = 0.0
        self._anim = QPropertyAnimation(self, b"thumb_pos", self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self.toggled.connect(self._on_toggled)
        if text:
            self.setAccessibleName(text)

    def apply_palette(self, pal: ThemePalette) -> None:
        self._on_color = QColor(pal.success)
        self._off_bg = QColor(pal.input_bg)
        self._off_border = QColor(pal.border_strong)
        self._thumb_off = QColor(pal.text_muted)
        self._thumb_on = QColor("#FFFFFF" if pal.mode == "light" else "#0C0C0D")
        self._focus_color = QColor(pal.accent)
        self.update()

    def get_thumb_pos(self) -> float:
        return self._thumb_pos

    def set_thumb_pos(self, pos: float) -> None:
        self._thumb_pos = pos
        self.update()

    thumb_pos = Property(float, get_thumb_pos, set_thumb_pos)

    def _on_toggled(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._thumb_pos)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()
        self.stateChanged.emit(2 if checked else 0)

    def setChecked(self, checked: bool) -> None:
        super().setChecked(checked)
        self._anim.stop()
        self._thumb_pos = 1.0 if checked else 0.0
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(36, 20)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)

        if not self.isEnabled():
            track = QColor(self._off_bg)
            track.setAlpha(140)
            border = QColor(self._off_border)
            thumb = QColor(self._thumb_off)
            thumb.setAlpha(130)
        elif self.isChecked():
            track = self._on_color
            border = self._on_color
            thumb = self._thumb_on
        else:
            track = self._off_bg
            border = self._off_border
            thumb = self._thumb_off

        if self.hasFocus():
            border = self._focus_color

        p.setBrush(track)
        p.setPen(QPen(border, 1.0))
        p.drawRoundedRect(rect, 9.0, 9.0)

        diameter = 12.0
        tx = 4.0 + self._thumb_pos * (self.width() - diameter - 8.0)
        ty = (self.height() - diameter) / 2.0
        p.setPen(Qt.NoPen)
        p.setBrush(thumb)
        p.drawEllipse(QRectF(tx, ty, diameter, diameter))


class SegmentedControl(QFrame):
    """Flat track segmented control for range pickers and state chips."""

    currentIndexChanged = Signal(int)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("segmented_track")
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(3, 3, 3, 3)
        self._layout.setSpacing(2)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._group.idClicked.connect(self._on_clicked)
        self._items: list[tuple[str, Any, QPushButton]] = []
        self._current_index = -1

    def add_item(self, text: str, data: Any = None) -> QPushButton:
        idx = len(self._items)
        btn = QPushButton(text, self)
        btn.setCheckable(True)
        btn.setProperty("seg-btn", "true")
        btn.setCursor(Qt.PointingHandCursor)
        self._group.addButton(btn, idx)
        self._layout.addWidget(btn)
        self._items.append((text, data, btn))
        if idx == 0:
            btn.setChecked(True)
            self._current_index = 0
        return btn

    def buttons(self) -> list[QPushButton]:
        return [btn for _, _, btn in self._items]

    def current_data(self) -> Any:
        if 0 <= self._current_index < len(self._items):
            return self._items[self._current_index][1]
        return None

    def set_current_data(self, data: Any) -> None:
        for idx, (_txt, item_data, btn) in enumerate(self._items):
            if item_data == data:
                self._current_index = idx
                btn.setChecked(True)
                return

    def _on_clicked(self, idx: int) -> None:
        if idx != self._current_index:
            self._current_index = idx
            self.currentIndexChanged.emit(idx)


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
            self.setToolTip("Click to wave")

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
    """Thin flat circular hydration progress ring with crisp tabular figures."""

    def __init__(self, size: int = 152, parent: QWidget | None = None):
        super().__init__(parent)
        self._count = 0
        self._goal = 8
        self._ml = 0
        self._accent = QColor("#4CC3F7")
        self._success = QColor("#3FC07A")
        self._track = QColor("#232327")
        self._text = QColor("#F4F4F5")
        self._muted = QColor("#8B8B92")
        self._ui_font = resolve_ui_font()
        self.setFixedSize(size, size)

    def set_theme_colors(self, accent: str, track: str, text: str, muted: str, success: str = "#3FC07A") -> None:
        self._accent = QColor(accent)
        self._track = QColor(track)
        self._text = QColor(text)
        self._muted = QColor(muted)
        self._success = QColor(success)
        self._ui_font = resolve_ui_font()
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
        stroke = 9.0
        rect = QRectF(stroke, stroke, w - 2 * stroke, h - 2 * stroke)

        p.setPen(QPen(self._track, stroke, Qt.SolidLine, Qt.FlatCap))
        p.drawArc(rect, 0, 360 * 16)

        pct = min(1.0, self._count / float(self._goal))
        active_col = self._success if pct >= 1.0 else self._accent
        if pct > 0:
            p.setPen(QPen(active_col, stroke, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(rect, 90 * 16, int(-pct * 360 * 16))

        big_font = apply_tabular_figures(QFont(self._ui_font))
        big_font.setPixelSize(26)
        big_font.setWeight(QFont.DemiBold)
        p.setFont(big_font)
        p.setPen(self._text)
        p.drawText(QRectF(0, h * 0.28, w, 34), Qt.AlignCenter, f"{self._count} / {self._goal}")

        pct_font = apply_tabular_figures(QFont(self._ui_font))
        pct_font.setPixelSize(12)
        pct_font.setWeight(QFont.DemiBold)
        p.setFont(pct_font)
        p.setPen(active_col)
        p.drawText(QRectF(0, h * 0.54, w, 18), Qt.AlignCenter, f"{int(round(pct * 100))}% of goal")

        ml_font = apply_tabular_figures(QFont(self._ui_font))
        ml_font.setPixelSize(11)
        p.setFont(ml_font)
        p.setPen(self._muted)
        p.drawText(QRectF(0, h * 0.67, w, 16), Qt.AlignCenter, f"{self._ml:,} ml")


class HistoryBarChartWidget(QWidget):
    """Flat square-cornered hydration column chart with horizontal gridlines & dashed goal line."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._data: list[tuple[str, int]] = []
        self._goal = 8
        self._accent = QColor("#4CC3F7")
        self._goal_met = QColor("#3FC07A")
        self._below = QColor("#2B2B31")
        self._grid = QColor("#1E1E22")
        self._baseline = QColor("#34343B")
        self._text = QColor("#8B8B92")
        self._text_hi = QColor("#F4F4F5")
        self._goal_line = QColor("#565660")
        self._ui_font = resolve_ui_font()
        self._hover_idx = -1
        self._bar_rects: list[QRectF] = []
        self.setMinimumHeight(178)
        self.setMouseTracking(True)

    def set_theme_colors(
        self,
        accent: str,
        track: str,
        text: str,
        grid: str | None = None,
        text_hi: str | None = None,
        goal_met: str | None = None,
        baseline: str | None = None,
        goal_line: str | None = None,
    ) -> None:
        self._accent = QColor(accent)
        self._below = QColor(track)
        self._text = QColor(text)
        if grid:
            self._grid = QColor(grid)
        if text_hi:
            self._text_hi = QColor(text_hi)
        if goal_met:
            self._goal_met = QColor(goal_met)
        if baseline:
            self._baseline = QColor(baseline)
        if goal_line:
            self._goal_line = QColor(goal_line)
        self._ui_font = resolve_ui_font()
        self.update()

    def set_data(self, history: list[tuple[str, int]], goal: int) -> None:
        self._data = list(history)
        self._goal = max(1, int(goal))
        self.update()

    def _scale(self) -> tuple[int, int]:
        max_val = max([self._goal] + [v for _, v in self._data])
        raw_step = max(1, math.ceil(max_val / 4.0))
        if raw_step <= 2:
            step = 2
        elif raw_step <= 5:
            step = 5
        else:
            step = int(math.ceil(raw_step / 5.0) * 5)
        top = step * 4
        if top <= max_val:
            top += step
        return top, step

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        self._bar_rects = []

        if not self._data:
            p.setPen(self._text)
            p.drawText(self.rect(), Qt.AlignCenter, "No hydration history yet.")
            return

        w, h = self.width(), self.height()
        left_pad, right_pad, top_pad, bot_pad = 30.0, 10.0, 14.0, 26.0
        plot_w = max(10.0, w - left_pad - right_pad)
        plot_h = max(10.0, h - top_pad - bot_pad)
        base_y = top_pad + plot_h

        top_val, step = self._scale()
        lbl_font = apply_tabular_figures(QFont(self._ui_font))
        lbl_font.setPixelSize(11)
        p.setFont(lbl_font)
        fm = QFontMetrics(lbl_font)

        # Horizontal gridlines and round Y ticks
        val = 0
        while val <= top_val:
            y = base_y - (val / float(top_val)) * plot_h
            pen = QPen(self._baseline if val == 0 else self._grid, 1.0)
            p.setPen(pen)
            p.drawLine(QPointF(left_pad, y), QPointF(left_pad + plot_w, y))
            p.setPen(self._text)
            p.drawText(
                QRectF(0, y - fm.height() / 2.0, left_pad - 7.0, fm.height()),
                Qt.AlignRight | Qt.AlignVCenter,
                str(val),
            )
            val += step

        # Dashed goal reference line
        gy = base_y - (self._goal / float(top_val)) * plot_h
        g_pen = QPen(self._goal_line, 1.0, Qt.DashLine)
        g_pen.setDashPattern([4, 3])
        p.setPen(g_pen)
        p.drawLine(QPointF(left_pad, gy), QPointF(left_pad + plot_w, gy))

        n = len(self._data)
        slot_w = plot_w / float(n)
        bar_w = max(6.0, min(36.0, slot_w * 0.56))
        show_every = 1 if n <= 10 else (2 if n <= 16 else 4)
        today_iso = dt.date.today().isoformat()

        for idx, (day_iso, val) in enumerate(self._data):
            cx = left_pad + slot_w * (idx + 0.5)
            bx = cx - bar_w / 2.0
            hit_rect = QRectF(bx, top_pad, bar_w, plot_h)
            self._bar_rects.append(hit_rect)
            is_today = day_iso == today_iso
            is_hover = idx == self._hover_idx

            if val > 0:
                bh = max(3.0, (min(val, top_val) / float(top_val)) * plot_h)
                bar_rect = QRectF(bx, base_y - bh, bar_w, bh)
                if is_today:
                    col = QColor(self._accent)
                elif val >= self._goal:
                    col = QColor(self._goal_met)
                else:
                    col = QColor(self._below)
                if is_hover:
                    col = col.lighter(118)
                p.setPen(Qt.NoPen)
                p.setBrush(col)
                p.drawRect(bar_rect)
            else:
                p.setPen(Qt.NoPen)
                p.setBrush(self._grid)
                p.drawRect(QRectF(bx, base_y - 2.0, bar_w, 2.0))

            if is_hover or idx % show_every == 0 or idx == n - 1:
                try:
                    d_obj = dt.date.fromisoformat(day_iso)
                    short = d_obj.strftime("%a") if n <= 7 else d_obj.strftime("%d")
                except ValueError:
                    short = day_iso[-2:]
                p.setPen(self._text_hi if (is_today or is_hover) else self._text)
                p.drawText(QRectF(cx - 20, base_y + 7, 40, 16), Qt.AlignCenter, short)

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
            status = "goal met" if val >= self._goal else f"{self._goal - val} to go"
            QToolTip.showText(event.globalPosition().toPoint(), f"{day_iso}: {val}/{self._goal} glasses ({status})", self)
        else:
            QToolTip.hideText()
        super().mouseMoveEvent(event)

    def leaveEvent(self, _event) -> None:
        if self._hover_idx != -1:
            self._hover_idx = -1
            self.update()
        super().leaveEvent(_event)


class ColorSwatchButton(QPushButton):
    """Crisp palette swatch button with theme-aware high-contrast selection ring."""

    def __init__(self, hex_color: str, tooltip: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.hex_color = hex_color
        self._selected = False
        self._ring_color = QColor("#F4F4F5")
        self.setFixedSize(28, 28)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tooltip or hex_color)

    def set_ring_color(self, hex_color: str) -> None:
        self._ring_color = QColor(hex_color)
        self.update()

    def set_selected(self, selected: bool) -> None:
        self._selected = selected
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self._selected:
            p.setPen(QPen(self._ring_color, 2.0))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(1.5, 1.5, 25, 25), 6, 6)
        p.setPen(QPen(QColor(0, 0, 0, 48), 1.0))
        p.setBrush(QColor(self.hex_color))
        p.drawRoundedRect(QRectF(4.5, 4.5, 19, 19), 4, 4)
