"""True 32-bit RGBA translucent PySide6 desktop companion overlay & reminder popup."""
from __future__ import annotations

import math
from typing import Any, Callable

from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, QRect, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QFont, QGuiApplication, QMouseEvent, QPainter
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QMenu,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from water_buddy.graphics.sprite_loader import AnimationBank, load_animation_bank_async
from water_buddy.ui.theme import build_palette, build_stylesheet
from water_buddy.ui.widgets import DripsyStageWidget


def clamp_to_screens(x: int, y: int, w: int, h: int) -> tuple[int, int]:
    """Clamp window position into the nearest active monitor's available geometry."""
    screens = QGuiApplication.screens()
    if not screens:
        return (max(0, x), max(0, y))
    center = QPoint(x + w // 2, y + h // 2)
    target = QGuiApplication.screenAt(center) or QGuiApplication.primaryScreen() or screens[0]
    geom: QRect = target.availableGeometry()
    clamped_x = max(geom.left(), min(x, geom.right() - w + 1))
    clamped_y = max(geom.top(), min(y, geom.bottom() - h + 1))
    return (clamped_x, clamped_y)


class QtCharacterOverlay(QWidget):
    """Frameless always-on-top translucent companion with true alpha anti-aliasing."""

    def __init__(
        self,
        cfg: dict[str, Any],
        on_drink: Callable[[int], None],
        on_snooze: Callable[[], None],
        on_undo: Callable[[], None],
        on_toggle_pause: Callable[[], None],
        on_open_settings: Callable[[], None],
        on_quit: Callable[[], None],
        on_position_changed: Callable[[int, int], None],
        get_status: Callable[[], str],
        get_hydration_ratio: Callable[[], float],
        is_paused: Callable[[], bool],
    ):
        super().__init__(None)
        self.cfg = cfg
        self.on_drink = on_drink
        self.on_snooze = on_snooze
        self.on_undo = on_undo
        self.on_toggle_pause = on_toggle_pause
        self.on_open_settings = on_open_settings
        self.on_quit = on_quit
        self.on_position_changed = on_position_changed
        self.get_status = get_status
        self.get_hydration_ratio = get_hydration_ratio
        self.is_paused = is_paused

        self.mode = cfg.get("overlay_mode", "slide_in_overlay")
        self.size_px = int(148 * float(cfg.get("character_scale", 1.0)))
        self._dragging = False
        self._drag_offset = QPoint(0, 0)
        self._press_pos = QPoint(0, 0)
        self._moved_during_press = False
        self._slide_anim: QPropertyAnimation | None = None
        self._active_custom_bank: AnimationBank | None = None
        self._on_in_done: Callable[[], None] | None = None
        self._settle_timer = QTimer(self)
        self._settle_timer.setSingleShot(True)
        self._settle_timer.timeout.connect(self._after_reaction_settle)
        self._pending_state_after_reaction = "idle"
        self.last_sprite_report = None

        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(self.size_px, self.size_px)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.stage = DripsyStageWidget(
            size=self.size_px,
            color=cfg.get("character_color", "#4CC3F7"),
            accessory=cfg.get("character_accessory", "leaf"),
            hydration_ratio=self.get_hydration_ratio(),
            show_water_fill=bool(cfg.get("show_hydration_in_mascot", True)),
            interactive_poke=False,  # overlay manages drag vs click itself
            parent=self,
        )
        layout.addWidget(self.stage)

        self._place_initial()
        self._apply_theme_to_menu()

        if cfg.get("character_source") == "custom":
            self._load_custom_async()

        if self.mode == "slide_in_overlay":
            self.hide()
            self.stage.pause()
        else:
            self.show()
            self.raise_()
            self.stage.resume()

    def _apply_theme_to_menu(self) -> None:
        pal = build_palette(self.cfg.get("theme_mode", "dark"), self.cfg.get("character_color", "#4CC3F7"))
        self.setStyleSheet(build_stylesheet(pal))

    def _load_custom_async(self) -> None:
        def _done(bank: AnimationBank) -> None:
            # Schedule back on Qt main thread safely
            QTimer.singleShot(0, self, lambda: self._apply_loaded_bank(bank))

        load_animation_bank_async(
            self.cfg,
            size=self.size_px,
            on_done=_done,
            binary_alpha=False,
            hydration_ratio=self.get_hydration_ratio(),
        )

    def _apply_loaded_bank(self, bank: AnimationBank) -> None:
        self._active_custom_bank = bank
        self.last_sprite_report = bank.report
        if bank.source == "custom":
            self.stage.set_custom_bank(bank)

    def _place_initial(self) -> None:
        screen = QGuiApplication.primaryScreen()
        geom = screen.availableGeometry() if screen else QRect(0, 0, 1280, 720)
        x = self.cfg.get("character_x")
        y = self.cfg.get("character_y")
        if x is None or y is None:
            x = geom.right() - self.size_px - 36
            y = geom.bottom() - self.size_px - 32
        cx, cy = clamp_to_screens(int(x), int(y), self.size_px, self.size_px)
        self.target_x = cx
        self.target_y = cy
        self.move(cx, cy)

    def current_anchor_rect(self) -> QRect:
        return QRect(self.target_x, self.target_y, self.size_px, self.size_px)

    def refresh_hydration(self) -> None:
        self.stage.set_appearance(hydration_ratio=self.get_hydration_ratio())

    def set_state(self, state: str, auto_settle: bool = False) -> None:
        self._settle_timer.stop()
        self.refresh_hydration()
        if state in ("happy", "drink", "goal_reached"):
            self._pending_state_after_reaction = "idle"
            self.stage.set_state(state, loops=2 if state != "goal_reached" else 3, then_state="idle")
            if self.mode == "slide_in_overlay":
                self._settle_timer.start(2600 if state != "goal_reached" else 3600)
        elif state == "sleepy":
            self.stage.set_state("sleepy")
            if self.mode == "slide_in_overlay" and auto_settle:
                self._settle_timer.start(2400)
        else:
            self.stage.set_state(state)

    def _after_reaction_settle(self) -> None:
        if self.mode == "slide_in_overlay":
            self.trigger_slide_out()
        else:
            self.stage.set_state(self._pending_state_after_reaction)

    def _animate_move(self, start: QPoint, end: QPoint, duration_ms: int, easing: QEasingCurve.Type, on_finished: Callable[[], None] | None = None) -> None:
        if self._slide_anim is not None:
            self._slide_anim.stop()
        anim = QPropertyAnimation(self, b"pos", self)
        anim.setDuration(max(120, duration_ms))
        anim.setStartValue(start)
        anim.setEndValue(end)
        anim.setEasingCurve(easing)
        if on_finished:
            anim.finished.connect(on_finished)
        self._slide_anim = anim
        anim.start()

    def trigger_slide_in(self, on_ready_callback: Callable[[], None] | None = None) -> None:
        self._settle_timer.stop()
        self.refresh_hydration()
        self.stage.resume()
        if self.mode != "slide_in_overlay":
            self.show()
            self.raise_()
            self.stage.set_state("reminder")
            if on_ready_callback:
                on_ready_callback()
            return

        screen = QGuiApplication.screenAt(QPoint(self.target_x, self.target_y)) or QGuiApplication.primaryScreen()
        geom = screen.availableGeometry() if screen else QRect(0, 0, 1280, 720)
        speed = max(5, int(self.cfg.get("slide_speed", 15)))
        dur = max(240, min(620, int(420 * (15.0 / speed))))

        start_pt = QPoint(geom.right() + 24, self.target_y)
        end_pt = QPoint(self.target_x, self.target_y)
        self.move(start_pt)
        self.show()
        self.raise_()
        self.stage.set_state("in")

        def _arrived() -> None:
            self.stage.set_state("reminder")
            if on_ready_callback:
                on_ready_callback()

        self._animate_move(start_pt, end_pt, dur, QEasingCurve.OutBack, _arrived)

    def trigger_slide_out(self, on_complete_callback: Callable[[], None] | None = None) -> None:
        if self.mode != "slide_in_overlay":
            self.stage.set_state("idle")
            if on_complete_callback:
                on_complete_callback()
            return

        screen = QGuiApplication.screenAt(QPoint(self.target_x, self.target_y)) or QGuiApplication.primaryScreen()
        geom = screen.availableGeometry() if screen else QRect(0, 0, 1280, 720)
        start_pt = self.pos()
        end_pt = QPoint(geom.right() + 32, self.target_y)
        self.stage.set_state("out")

        def _gone() -> None:
            self.hide()
            self.stage.pause()
            self.stage.set_state("idle")
            if on_complete_callback:
                on_complete_callback()

        self._animate_move(start_pt, end_pt, 360, QEasingCurve.InCubic, _gone)

    # ---------------- mouse interactions ----------------
    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self._moved_during_press = False
            self._press_pos = event.globalPosition().toPoint()
            self._drag_offset = self._press_pos - self.frameGeometry().topLeft()
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
            return
        if event.button() == Qt.RightButton:
            self._show_context_menu(event.globalPosition().toPoint())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging and (event.buttons() & Qt.LeftButton):
            gp = event.globalPosition().toPoint()
            if (gp - self._press_pos).manhattanLength() > 4:
                self._moved_during_press = True
            new_pos = gp - self._drag_offset
            cx, cy = clamp_to_screens(new_pos.x(), new_pos.y(), self.width(), self.height())
            self.move(cx, cy)
            self.target_x = cx
            self.target_y = cy
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            self.setCursor(Qt.ArrowCursor)
            if self._moved_during_press:
                self.on_position_changed(self.target_x, self.target_y)
            else:
                # Playful poke wave!
                self.stage.set_state("happy", loops=1, then_state="idle")
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton:
            self.on_open_settings()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def _show_context_menu(self, global_pos: QPoint) -> None:
        self._apply_theme_to_menu()
        menu = QMenu(self)

        status_act = QAction(self.get_status(), menu)
        status_act.setEnabled(False)
        menu.addAction(status_act)
        menu.addSeparator()

        glass_ml = int(self.cfg.get("glass_ml", 250))
        bottle_ml = int(self.cfg.get("bottle_ml", 500))
        bottle_glasses = max(1, int(round(bottle_ml / max(1, glass_ml))))
        menu.addAction(f"Log 1 Glass ({glass_ml} ml)", lambda: self.on_drink(1))
        menu.addAction(f"Log 1 Bottle ({bottle_ml} ml)", lambda: self.on_drink(bottle_glasses))
        menu.addAction("Undo Last Drink", self.on_undo)
        menu.addSeparator()
        menu.addAction(f"Snooze {self.cfg.get('snooze_minutes', 10)} min", self.on_snooze)
        pause_label = "Resume Reminders" if self.is_paused() else "Pause Today"
        menu.addAction(pause_label, self.on_toggle_pause)
        menu.addSeparator()
        menu.addAction("Open Control Center", self.on_open_settings)
        menu.addAction("Quit Water Buddy", self.on_quit)
        menu.exec(global_pos)

    def destroy_overlay(self) -> None:
        self._settle_timer.stop()
        if self._slide_anim:
            self._slide_anim.stop()
        self.stage.pause()
        self.close()
        self.deleteLater()


class _DropletBadge(QWidget):
    """Crisp vector droplet icon for reminder popup header (zero emoji tofu boxes)."""

    def __init__(self, accent_hex: str, size: int = 20, parent: QWidget | None = None):
        super().__init__(parent)
        self._color = QColor(accent_hex)
        self.setFixedSize(size, size)

    def paintEvent(self, _event) -> None:
        from PySide6.QtGui import QPainterPath

        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        path = QPainterPath()
        path.moveTo(w * 0.5, h * 0.08)
        path.cubicTo(w * 0.88, h * 0.50, w * 0.90, h * 0.90, w * 0.50, h * 0.92)
        path.cubicTo(w * 0.10, h * 0.90, w * 0.12, h * 0.50, w * 0.50, h * 0.08)
        p.setPen(Qt.NoPen)
        p.setBrush(self._color)
        p.drawPath(path)
        p.setBrush(QColor(255, 255, 255, 175))
        p.drawEllipse(int(w * 0.30), int(h * 0.48), int(w * 0.14), int(h * 0.20))


class QtReminderPopup(QWidget):
    """Modern floating reminder speech-bubble card with auto-snooze countdown bar."""

    def __init__(
        self,
        cfg: dict[str, Any],
        anchor_rect: QRect,
        headline: str,
        message: str,
        today_count: int,
        goal: int,
        streak: int,
        on_drink: Callable[[int], None],
        on_snooze: Callable[[], None],
        on_closed: Callable[[], None] | None = None,
    ):
        super().__init__(None)
        self.cfg = cfg
        self._on_drink = on_drink
        self._on_snooze = on_snooze
        self._on_closed = on_closed
        self._handled = False
        self._auto_total_ms = max(15, int(cfg.get("auto_snooze_seconds", 120))) * 1000
        self._auto_left_ms = self._auto_total_ms

        accent = cfg.get("character_color", "#4CC3F7")
        pal = build_palette(cfg.get("theme_mode", "dark"), accent)
        self.setStyleSheet(build_stylesheet(pal))

        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedWidth(328)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)

        card = QFrame()
        card.setObjectName("popup_card")
        card.setStyleSheet(
            f"QFrame#popup_card {{"
            f"  background-color: {pal.card_bg};"
            f"  border: 1px solid {pal.border_strong};"
            f"  border-radius: 10px;"
            f"}}"
        )
        shadow = QGraphicsDropShadowEffect(card)
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 140 if pal.mode == "dark" else 48))
        card.setGraphicsEffect(shadow)

        cl = QVBoxLayout(card)
        cl.setContentsMargins(16, 14, 16, 12)
        cl.setSpacing(10)

        # Header row
        hdr = QHBoxLayout()
        hdr.setSpacing(8)
        hdr.addWidget(_DropletBadge(pal.accent, 18))
        lbl_head = QLabel(headline)
        lbl_head.setStyleSheet(f"color: {pal.text_muted}; font-weight: 600; font-size: 12px;")
        hdr.addWidget(lbl_head)
        hdr.addStretch()
        if streak > 0:
            pill = QLabel(f"{streak}d streak")
            pill.setStyleSheet(
                f"background-color: {pal.success_soft}; color: {pal.success};"
                f"border: 1px solid {pal.border_strong}; border-radius: 4px;"
                f"padding: 2px 7px; font-size: 11px; font-weight: 500;"
            )
            hdr.addWidget(pill)
        cl.addLayout(hdr)

        # Message
        lbl_msg = QLabel(message)
        lbl_msg.setWordWrap(True)
        lbl_msg.setStyleSheet(f"color: {pal.text}; font-size: 14px; font-weight: 600;")
        cl.addWidget(lbl_msg)

        # Hydration progress bar + stats
        goal = max(1, int(goal))
        pct = min(100, int(round((today_count / float(goal)) * 100)))
        glass_ml = int(cfg.get("glass_ml", 250))
        bottle_ml = int(cfg.get("bottle_ml", 500))
        bottle_glasses = max(1, int(round(bottle_ml / max(1, glass_ml))))

        prog_meta = QHBoxLayout()
        lbl_cnt = QLabel(f"{today_count} of {goal} glasses ({today_count * glass_ml:,} ml)")
        lbl_cnt.setStyleSheet(f"color: {pal.text_muted}; font-size: 12px;")
        prog_meta.addWidget(lbl_cnt)
        prog_meta.addStretch()
        lbl_pct = QLabel(f"{pct}%")
        lbl_pct.setStyleSheet(f"color: {pal.success if pct >= 100 else pal.accent}; font-size: 12px; font-weight: 600;")
        prog_meta.addWidget(lbl_pct)
        cl.addLayout(prog_meta)

        pbar = QProgressBar()
        pbar.setRange(0, 100)
        pbar.setValue(pct)
        pbar.setTextVisible(False)
        pbar.setFixedHeight(6)
        if pct >= 100:
            pbar.setStyleSheet(
                f"QProgressBar {{ background-color: {pal.card_alt}; border: none; border-radius: 3px; }}"
                f"QProgressBar::chunk {{ background-color: {pal.success}; border-radius: 3px; }}"
            )
        cl.addWidget(pbar)

        # Buttons
        btns = QHBoxLayout()
        btns.setSpacing(8)
        b_glass = QPushButton("+1 Glass")
        b_glass.setProperty("class", "primary-btn")
        b_glass.setCursor(Qt.PointingHandCursor)
        b_glass.clicked.connect(lambda: self._finish(lambda: self._on_drink(1)))
        btns.addWidget(b_glass, 1)

        b_bottle = QPushButton(f"+{bottle_glasses} Bottle")
        b_bottle.setProperty("class", "secondary-btn")
        b_bottle.setCursor(Qt.PointingHandCursor)
        b_bottle.clicked.connect(lambda: self._finish(lambda: self._on_drink(bottle_glasses)))
        btns.addWidget(b_bottle, 1)

        b_snooze = QPushButton("Snooze")
        b_snooze.setProperty("class", "ghost-btn")
        b_snooze.setCursor(Qt.PointingHandCursor)
        b_snooze.clicked.connect(lambda: self._finish(self._on_snooze))
        btns.addWidget(b_snooze)
        cl.addLayout(btns)

        # Subtle auto-snooze depletion bar
        self._auto_bar = QProgressBar()
        self._auto_bar.setRange(0, self._auto_total_ms)
        self._auto_bar.setValue(self._auto_left_ms)
        self._auto_bar.setTextVisible(False)
        self._auto_bar.setFixedHeight(3)
        self._auto_bar.setStyleSheet(
            f"QProgressBar {{ background: transparent; border: none; }}"
            f"QProgressBar::chunk {{ background: {pal.border_strong}; border-radius: 1px; }}"
        )
        cl.addWidget(self._auto_bar)

        outer.addWidget(card)
        self.adjustSize()

        # Smart positioning relative to companion window
        px = anchor_rect.center().x() - self.width() + 72
        py = anchor_rect.top() - self.height() + 4
        screen = QGuiApplication.screenAt(anchor_rect.center()) or QGuiApplication.primaryScreen()
        if screen:
            geom = screen.availableGeometry()
            if py < geom.top():
                py = anchor_rect.bottom() - 4
        cx, cy = clamp_to_screens(px, py, self.width(), self.height())
        self.move(cx, cy)

        # Smooth fade-in
        self.setWindowOpacity(0.0)
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(220)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.start()

        # Auto-snooze countdown tick
        self._tick_timer = QTimer(self)
        self._tick_timer.timeout.connect(self._tick)
        self._tick_timer.start(250)

    def _tick(self) -> None:
        self._auto_left_ms -= 250
        self._auto_bar.setValue(max(0, self._auto_left_ms))
        if self._auto_left_ms <= 0:
            self._finish(self._on_snooze)

    def _finish(self, callback: Callable[[], None]) -> None:
        if self._handled:
            return
        self._handled = True
        self._tick_timer.stop()
        self.close()
        self.deleteLater()
        if self._on_closed:
            self._on_closed()
        callback()

    def dismiss(self) -> None:
        if self._handled:
            return
        self._handled = True
        self._tick_timer.stop()
        self.close()
        self.deleteLater()
        if self._on_closed:
            self._on_closed()
