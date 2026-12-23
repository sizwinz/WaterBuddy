"""Water Buddy v2.0 — Modern PySide6 Control Center."""
from __future__ import annotations

import datetime as dt
import os
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QSize, Qt, QTime, QTimer
from PySide6.QtGui import QColor, QCloseEvent
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QTextBrowser,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from water_buddy import __version__
from water_buddy.graphics import character
from water_buddy.graphics.sprite_loader import CORE_STATES, inspect_custom_sprites
from water_buddy.services import sound as soundmod
from water_buddy.ui.theme import ThemePalette, build_palette, build_stylesheet
from water_buddy.ui.widgets import (
    ColorSwatchButton,
    DripsyStageWidget,
    HistoryBarChartWidget,
    HydrationRingWidget,
)

if TYPE_CHECKING:
    from water_buddy.main import WaterBuddyApp


def _make_card(class_name: str = "card") -> QFrame:
    card = QFrame()
    card.setProperty("class", class_name)
    return card


def _make_scroll_page() -> tuple[QScrollArea, QVBoxLayout]:
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    inner = QWidget()
    layout = QVBoxLayout(inner)
    layout.setContentsMargins(28, 24, 28, 28)
    layout.setSpacing(16)
    scroll.setWidget(inner)
    return scroll, layout


def _open_path_in_os(target: Path) -> None:
    try:
        if sys.platform == "win32":
            os.startfile(str(target))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(target)])
        else:
            subprocess.Popen(["xdg-open", str(target)])
    except Exception:
        pass


class ControlCenterWindow(QMainWindow):
    def __init__(self, app_instance: WaterBuddyApp):
        super().__init__()
        self.app = app_instance
        self._allow_close = False
        self.selected_color = character.normalize_hex_color(
            self.app.cfg.get("character_color", "#4CC3F7")
        )
        self.selected_accessory = self.app.cfg.get("character_accessory", "leaf")
        self._theme_mode = self.app.cfg.get("theme_mode", "dark")
        self.pal: ThemePalette = build_palette(self._theme_mode, self.selected_color)
        self._history_days = 7

        self.setWindowTitle(f"Water Buddy v{__version__} — Control Center")
        self.setMinimumSize(880, 620)
        self.resize(940, 670)

        self._setup_ui()
        self._apply_theme()
        self.load_data()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_countdown)
        self.timer.start(1000)

        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self._hide_toast)

    # ------------------------------------------------------------------
    # Helpers for injected stores (fallback cleanly to legacy mock shape)
    # ------------------------------------------------------------------
    def _stats(self):
        return getattr(self.app, "stats", None)

    def _today_count(self) -> int:
        st = self._stats()
        if st is not None:
            return st.get_today_count()
        from water_buddy.services import data as datamod
        return datamod.get_today_count()

    def _active_streak(self, goal: int) -> int:
        st = self._stats()
        if st is not None and hasattr(st, "get_active_streak"):
            return st.get_active_streak(goal)
        from water_buddy.services import data as datamod
        return datamod.get_streak(goal)

    def _best_streak(self, goal: int) -> int:
        st = self._stats()
        if st is not None and hasattr(st, "get_best_streak"):
            return st.get_best_streak(goal)
        return self._active_streak(goal)

    def _history(self, days: int) -> list[tuple[str, int]]:
        st = self._stats()
        if st is not None:
            return st.get_history(days)
        from water_buddy.services import data as datamod
        return datamod.get_history(days)

    def _dispatch(self, fn) -> None:
        if hasattr(self.app, "root") and self.app.root is not None:
            self.app.root.after(0, fn)
        else:
            fn()

    def _show_toast(self, message: str, is_error: bool = False) -> None:
        self.toast_label.setObjectName("error_banner" if is_error else "toast_banner")
        self.toast_label.style().unpolish(self.toast_label)
        self.toast_label.style().polish(self.toast_label)
        self.toast_label.setText(message)
        self.toast_label.setVisible(True)
        self._toast_timer.start(3600)

    def _hide_toast(self) -> None:
        self.toast_label.setVisible(False)

    def _apply_theme(self) -> None:
        self.pal = build_palette(self._theme_mode, self.selected_color)
        self.setStyleSheet(build_stylesheet(self.pal))
        if hasattr(self, "ring"):
            self.ring.set_theme_colors(self.pal.accent, self.pal.border, self.pal.text, self.pal.text_muted)
        if hasattr(self, "dash_chart"):
            self.dash_chart.set_theme_colors(self.pal.accent, self.pal.border, self.pal.text_muted)
        if hasattr(self, "full_chart"):
            self.full_chart.set_theme_colors(self.pal.accent, self.pal.border, self.pal.text_muted)
        if hasattr(self, "btn_theme"):
            self.btn_theme.setText("Light Mode" if self._theme_mode == "dark" else "Dark Mode")

    # ------------------------------------------------------------------
    # Layout setup
    # ------------------------------------------------------------------
    def _setup_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # ---- Sidebar ----
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(210)
        sl = QVBoxLayout(sidebar)
        sl.setContentsMargins(10, 18, 10, 14)
        sl.setSpacing(8)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(8)
        brand_row.setContentsMargins(6, 0, 4, 8)
        self.sidebar_mascot = DripsyStageWidget(
            size=44,
            color=self.selected_color,
            accessory=self.selected_accessory,
            hydration_ratio=0.65,
            show_water_fill=False,
            interactive_poke=True,
        )
        brand_row.addWidget(self.sidebar_mascot)
        brand_txt = QVBoxLayout()
        brand_txt.setSpacing(0)
        lbl_brand = QLabel("Water Buddy")
        lbl_brand.setObjectName("brand_title")
        lbl_ver = QLabel(f"v{__version__} · {self.app.cfg.get('character_name', 'Dripsy')}")
        lbl_ver.setObjectName("brand_sub")
        self.lbl_brand_sub = lbl_ver
        brand_txt.addWidget(lbl_brand)
        brand_txt.addWidget(lbl_ver)
        brand_row.addLayout(brand_txt)
        brand_row.addStretch()
        sl.addLayout(brand_row)

        self.nav_list = QListWidget()
        self.nav_list.setObjectName("nav_list")
        self.nav_list.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.nav_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.nav_list.addItems([
            "Dashboard",
            "Schedule",
            "Mascot Studio",
            "History",
            "Diagnostics",
        ])
        self.nav_list.setMinimumHeight(315)
        self.nav_list.setCurrentRow(0)
        self.nav_list.currentRowChanged.connect(self.switch_tab)
        sl.addWidget(self.nav_list)

        sl.addStretch()

        self.btn_theme = QPushButton("Light Mode")
        self.btn_theme.setProperty("class", "secondary-btn")
        self.btn_theme.setCursor(Qt.PointingHandCursor)
        self.btn_theme.clicked.connect(self._toggle_theme)
        sl.addWidget(self.btn_theme)

        btn_quit = QPushButton("Quit App")
        btn_quit.setProperty("class", "ghost-btn")
        btn_quit.setCursor(Qt.PointingHandCursor)
        btn_quit.clicked.connect(self._confirm_quit)
        sl.addWidget(btn_quit)

        root_layout.addWidget(sidebar)

        # ---- Main content pane with toast bar ----
        right_col = QWidget()
        right_col.setObjectName("content_pane")
        rl = QVBoxLayout(right_col)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)

        self.toast_label = QLabel("")
        self.toast_label.setObjectName("toast_banner")
        self.toast_label.setVisible(False)
        toast_wrap = QHBoxLayout()
        toast_wrap.setContentsMargins(28, 12, 28, 0)
        toast_wrap.addWidget(self.toast_label)
        rl.addLayout(toast_wrap)

        self.stack = QStackedWidget()
        self.stack.setObjectName("content_pane")
        self.stack.addWidget(self._create_dashboard_tab())
        self.stack.addWidget(self._create_settings_tab())
        self.stack.addWidget(self._create_mascot_tab())
        self.stack.addWidget(self._create_history_tab())
        self.stack.addWidget(self._create_diagnostics_tab())
        rl.addWidget(self.stack, 1)

        root_layout.addWidget(right_col, 1)

    def switch_tab(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        if index == 0:
            self.update_dashboard()
        elif index == 2:
            self._refresh_sprite_checklist()
        elif index == 3:
            self._refresh_history_tab()
        elif index == 4:
            self.refresh_diagnostics()

    # ------------------------------------------------------------------
    # Tab 1: Dashboard
    # ------------------------------------------------------------------
    def _create_dashboard_tab(self) -> QWidget:
        scroll, layout = _make_scroll_page()

        # Header row
        hdr = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        t = QLabel("Hydration Overview")
        t.setObjectName("page_title")
        self.lbl_dash_subtitle = QLabel("Stay fresh and keep your streak alive.")
        self.lbl_dash_subtitle.setObjectName("page_subtitle")
        title_col.addWidget(t)
        title_col.addWidget(self.lbl_dash_subtitle)
        hdr.addLayout(title_col)
        hdr.addStretch()

        self.lbl_countdown = QLabel("Next Reminder: ...")
        self.lbl_countdown.setObjectName("status_pill")
        hdr.addWidget(self.lbl_countdown)
        layout.addLayout(hdr)

        # Hero Card: Ring + Interactive Mascot + Metrics
        hero = _make_card("card")
        hl = QHBoxLayout(hero)
        hl.setContentsMargins(24, 20, 24, 20)
        hl.setSpacing(22)

        self.ring = HydrationRingWidget(size=164)
        hl.addWidget(self.ring)

        metrics_col = QVBoxLayout()
        metrics_col.setSpacing(10)

        self.lbl_glasses = QLabel("0 / 8 Glasses today")
        self.lbl_glasses.setStyleSheet("font-size: 16pt; font-weight: 800;")
        metrics_col.addWidget(self.lbl_glasses)

        self.lbl_pace = QLabel("Right on track")
        self.lbl_pace.setObjectName("status_pill")
        self.lbl_pace.setMaximumWidth(220)
        metrics_col.addWidget(self.lbl_pace)

        stat_row = QHBoxLayout()
        stat_row.setSpacing(24)

        s1 = QVBoxLayout()
        s1.setSpacing(1)
        self.lbl_streak = QLabel("0 days")
        self.lbl_streak.setObjectName("metric_value")
        lbl_s1 = QLabel("ACTIVE STREAK")
        lbl_s1.setObjectName("metric_label")
        s1.addWidget(self.lbl_streak)
        s1.addWidget(lbl_s1)
        stat_row.addLayout(s1)

        s2 = QVBoxLayout()
        s2.setSpacing(1)
        self.lbl_best_streak = QLabel("0 days")
        self.lbl_best_streak.setObjectName("metric_value")
        lbl_s2 = QLabel("BEST STREAK")
        lbl_s2.setObjectName("metric_label")
        s2.addWidget(self.lbl_best_streak)
        s2.addWidget(lbl_s2)
        stat_row.addLayout(s2)

        stat_row.addStretch()
        metrics_col.addLayout(stat_row)
        metrics_col.addStretch()
        hl.addLayout(metrics_col, 1)

        # Live interactive mascot stage
        stage_box = _make_card("stage_card")
        stage_l = QVBoxLayout(stage_box)
        stage_l.setContentsMargins(14, 10, 14, 10)
        stage_l.setAlignment(Qt.AlignCenter)
        self.dash_mascot = DripsyStageWidget(
            size=132,
            color=self.selected_color,
            accessory=self.selected_accessory,
            hydration_ratio=0.55,
            interactive_poke=True,
        )
        stage_l.addWidget(self.dash_mascot)
        self.lbl_mascot_caption = QLabel("Dripsy · Click to wave")
        self.lbl_mascot_caption.setObjectName("metric_label")
        self.lbl_mascot_caption.setAlignment(Qt.AlignCenter)
        stage_l.addWidget(self.lbl_mascot_caption)
        hl.addWidget(stage_box)

        layout.addWidget(hero)

        # Quick Actions Card
        actions_card = _make_card("card")
        al = QVBoxLayout(actions_card)
        al.setContentsMargins(20, 16, 20, 16)
        al.setSpacing(12)

        at = QLabel("Quick Actions")
        at.setObjectName("card_title")
        al.addWidget(at)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self.btn_drink1 = QPushButton("+1 Glass (250 ml)")
        self.btn_drink1.setProperty("class", "primary-btn")
        self.btn_drink1.setCursor(Qt.PointingHandCursor)
        self.btn_drink1.clicked.connect(lambda: self.log_drink(1))
        btn_row.addWidget(self.btn_drink1, 2)

        self.btn_drink2 = QPushButton("+1 Bottle (500 ml)")
        self.btn_drink2.setProperty("class", "primary-btn")
        self.btn_drink2.setCursor(Qt.PointingHandCursor)
        self.btn_drink2.clicked.connect(lambda: self.log_drink(self._bottle_glasses()))
        btn_row.addWidget(self.btn_drink2, 2)

        self.btn_undo = QPushButton("Undo")
        self.btn_undo.setProperty("class", "secondary-btn")
        self.btn_undo.setCursor(Qt.PointingHandCursor)
        self.btn_undo.clicked.connect(self.undo_drink)
        btn_row.addWidget(self.btn_undo, 1)

        self.btn_snooze = QPushButton("Snooze")
        self.btn_snooze.setProperty("class", "secondary-btn")
        self.btn_snooze.setCursor(Qt.PointingHandCursor)
        self.btn_snooze.clicked.connect(self.snooze_reminder)
        btn_row.addWidget(self.btn_snooze, 1)

        self.btn_pause = QPushButton("Pause Today")
        self.btn_pause.setProperty("class", "secondary-btn")
        self.btn_pause.setCursor(Qt.PointingHandCursor)
        self.btn_pause.clicked.connect(self.toggle_pause)
        btn_row.addWidget(self.btn_pause, 1)

        btn_test = QPushButton("Test")
        btn_test.setProperty("class", "secondary-btn")
        btn_test.setCursor(Qt.PointingHandCursor)
        btn_test.clicked.connect(self.test_reminder)
        btn_row.addWidget(btn_test, 1)

        al.addLayout(btn_row)
        layout.addWidget(actions_card)

        # Bottom split: 7-day chart + Today's drink log
        split = QHBoxLayout()
        split.setSpacing(16)

        chart_card = _make_card("card")
        cl = QVBoxLayout(chart_card)
        cl.setContentsMargins(20, 16, 20, 14)
        ct = QLabel("Last 7 Days")
        ct.setObjectName("card_title")
        cl.addWidget(ct)
        self.dash_chart = HistoryBarChartWidget()
        cl.addWidget(self.dash_chart)
        split.addWidget(chart_card, 4)

        log_card = _make_card("card")
        ll = QVBoxLayout(log_card)
        ll.setContentsMargins(18, 16, 18, 14)
        lt = QLabel("Today's Log")
        lt.setObjectName("card_title")
        ll.addWidget(lt)
        self.today_events_list = QListWidget()
        self.today_events_list.setObjectName("events_list")
        self.today_events_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.today_events_list.setMinimumHeight(165)
        ll.addWidget(self.today_events_list)
        split.addWidget(log_card, 3)

        layout.addLayout(split)
        layout.addStretch()
        return scroll

    # ------------------------------------------------------------------
    # Tab 2: Schedule & Reminders
    # ------------------------------------------------------------------
    def _create_settings_tab(self) -> QWidget:
        scroll, layout = _make_scroll_page()

        t = QLabel("Schedule & Reminders")
        t.setObjectName("page_title")
        sub = QLabel("Fine-tune reminder cadence, hydration goals, quiet hours, and notification sounds.")
        sub.setObjectName("page_subtitle")
        layout.addWidget(t)
        layout.addWidget(sub)

        # Timing & Goals grid card
        timing_card = _make_card("card")
        tg = QGridLayout(timing_card)
        tg.setContentsMargins(22, 18, 22, 18)
        tg.setHorizontalSpacing(18)
        tg.setVerticalSpacing(12)

        lbl_sec1 = QLabel("Timing & Hydration Targets")
        lbl_sec1.setObjectName("card_title")
        tg.addWidget(lbl_sec1, 0, 0, 1, 2)

        l_int = QLabel("Reminder interval (minutes)")
        l_int.setObjectName("field_label")
        self.spin_interval = QSpinBox()
        self.spin_interval.setRange(1, 240)
        tg.addWidget(l_int, 1, 0)
        tg.addWidget(self.spin_interval, 2, 0)

        l_snz = QLabel("Snooze duration (minutes)")
        l_snz.setObjectName("field_label")
        self.spin_snooze = QSpinBox()
        self.spin_snooze.setRange(1, 60)
        tg.addWidget(l_snz, 1, 1)
        tg.addWidget(self.spin_snooze, 2, 1)

        l_goal = QLabel("Daily goal (glasses)")
        l_goal.setObjectName("field_label")
        self.spin_goal = QSpinBox()
        self.spin_goal.setRange(1, 50)
        tg.addWidget(l_goal, 3, 0)
        tg.addWidget(self.spin_goal, 4, 0)

        l_auto = QLabel("Auto-snooze popup after (seconds)")
        l_auto.setObjectName("field_label")
        self.spin_auto_snooze = QSpinBox()
        self.spin_auto_snooze.setRange(15, 600)
        self.spin_auto_snooze.setSingleStep(15)
        tg.addWidget(l_auto, 3, 1)
        tg.addWidget(self.spin_auto_snooze, 4, 1)

        l_gml = QLabel("Glass volume (ml)")
        l_gml.setObjectName("field_label")
        self.spin_glass_ml = QSpinBox()
        self.spin_glass_ml.setRange(50, 1000)
        self.spin_glass_ml.setSingleStep(25)
        tg.addWidget(l_gml, 5, 0)
        tg.addWidget(self.spin_glass_ml, 6, 0)

        l_bml = QLabel("Bottle volume (ml)")
        l_bml.setObjectName("field_label")
        self.spin_bottle_ml = QSpinBox()
        self.spin_bottle_ml.setRange(100, 2000)
        self.spin_bottle_ml.setSingleStep(50)
        tg.addWidget(l_bml, 5, 1)
        tg.addWidget(self.spin_bottle_ml, 6, 1)

        layout.addWidget(timing_card)

        # Quiet hours card
        qh_card = _make_card("card")
        ql = QVBoxLayout(qh_card)
        ql.setContentsMargins(22, 18, 22, 18)
        ql.setSpacing(12)

        q_title = QLabel("Quiet Hours")
        q_title.setObjectName("card_title")
        ql.addWidget(q_title)

        self.chk_quiet = QCheckBox("Pause reminders automatically during quiet hours")
        self.chk_quiet.stateChanged.connect(self.toggle_quiet_fields)
        ql.addWidget(self.chk_quiet)

        self.qh_container = QWidget()
        qhr = QHBoxLayout(self.qh_container)
        qhr.setContentsMargins(0, 0, 0, 0)
        qhr.setSpacing(12)
        qhr.addWidget(QLabel("From"))
        self.time_quiet_start = QTimeEdit()
        self.time_quiet_start.setDisplayFormat("HH:mm")
        self.time_quiet_start.timeChanged.connect(
            lambda tval: self.txt_quiet_start.setText(tval.toString("HH:mm"))
        )
        qhr.addWidget(self.time_quiet_start)

        qhr.addWidget(QLabel("To"))
        self.time_quiet_end = QTimeEdit()
        self.time_quiet_end.setDisplayFormat("HH:mm")
        self.time_quiet_end.timeChanged.connect(
            lambda tval: self.txt_quiet_end.setText(tval.toString("HH:mm"))
        )
        qhr.addWidget(self.time_quiet_end)
        qhr.addStretch()

        # Hidden-compatible string fields kept synchronized with QTimeEdit (for API/test compatibility)
        self.txt_quiet_start = QLineEdit()
        self.txt_quiet_start.setVisible(False)
        self.txt_quiet_end = QLineEdit()
        self.txt_quiet_end.setVisible(False)

        ql.addWidget(self.qh_container)
        layout.addWidget(qh_card)

        # Notifications & System card
        sys_card = _make_card("card")
        syl = QVBoxLayout(sys_card)
        syl.setContentsMargins(22, 18, 22, 18)
        syl.setSpacing(12)

        st_title = QLabel("Notifications & Startup")
        st_title.setObjectName("card_title")
        syl.addWidget(st_title)

        self.chk_sound = QCheckBox("Play sound when a reminder arrives")
        syl.addWidget(self.chk_sound)

        snd_row = QHBoxLayout()
        snd_row.addWidget(QLabel("Sound style:"))
        self.combo_sound = QComboBox()
        self.combo_sound.addItem("Water Droplet", "droplet")
        self.combo_sound.addItem("Crystalline Chime", "chime")
        self.combo_sound.addItem("Gentle Chord", "gentle")
        self.combo_sound.addItem("System Default", "system")
        snd_row.addWidget(self.combo_sound)
        btn_prev_snd = QPushButton("Preview Sound")
        btn_prev_snd.setProperty("class", "secondary-btn")
        btn_prev_snd.clicked.connect(self._preview_sound)
        snd_row.addWidget(btn_prev_snd)
        snd_row.addStretch()
        syl.addLayout(snd_row)

        self.chk_startup = QCheckBox("Launch Water Buddy automatically when Windows starts")
        syl.addWidget(self.chk_startup)

        self.chk_bubble = QCheckBox("Show speech-bubble popup alongside character reminder")
        syl.addWidget(self.chk_bubble)

        layout.addWidget(sys_card)

        # Action buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_test = QPushButton("Test Reminder")
        btn_test.setProperty("class", "secondary-btn")
        btn_test.clicked.connect(self.test_reminder)
        btn_row.addWidget(btn_test)

        btn_save = QPushButton("Save Schedule Settings")
        btn_save.setProperty("class", "primary-btn")
        btn_save.clicked.connect(self.save_settings)
        btn_row.addWidget(btn_save)
        layout.addLayout(btn_row)

        layout.addStretch()
        return scroll

    # ------------------------------------------------------------------
    # Tab 3: Mascot Studio
    # ------------------------------------------------------------------
    def _create_mascot_tab(self) -> QWidget:
        scroll, layout = _make_scroll_page()

        t = QLabel("Mascot Studio")
        t.setObjectName("page_title")
        sub = QLabel("Customize Dripsy 2.0's palette, accessory, animations, or plug in custom AI sprites.")
        sub.setObjectName("page_subtitle")
        layout.addWidget(t)
        layout.addWidget(sub)

        # Live interactive stage
        stage_card = _make_card("stage_card")
        sl = QVBoxLayout(stage_card)
        sl.setContentsMargins(20, 18, 20, 16)
        sl.setSpacing(12)

        stage_top = QHBoxLayout()
        self.studio_mascot = DripsyStageWidget(
            size=196,
            color=self.selected_color,
            accessory=self.selected_accessory,
            hydration_ratio=0.62,
            interactive_poke=True,
        )
        stage_top.addStretch()
        stage_top.addWidget(self.studio_mascot)
        stage_top.addStretch()
        sl.addLayout(stage_top)

        # State preview chips
        chip_row = QHBoxLayout()
        chip_row.setSpacing(6)
        chip_row.addStretch()
        self._state_chips: list[QPushButton] = []
        for st_id, st_label in [
            ("idle", "Idle"),
            ("happy", "Happy"),
            ("drink", "Drink"),
            ("reminder", "Reminder"),
            ("sleepy", "Sleepy"),
            ("goal_reached", "Goal!"),
            ("in", "Enter"),
            ("out", "Exit"),
        ]:
            chip = QPushButton(st_label)
            chip.setProperty("class", "chip-btn")
            chip.setCheckable(True)
            chip.setChecked(st_id == "idle")
            chip.setCursor(Qt.PointingHandCursor)
            chip.clicked.connect(lambda _checked, sid=st_id: self._select_studio_state(sid))
            chip_row.addWidget(chip)
            self._state_chips.append(chip)
        chip_row.addStretch()
        sl.addLayout(chip_row)

        # Preview hydration water-fill slider
        fill_row = QHBoxLayout()
        fill_row.addWidget(QLabel("Preview tummy water fill:"))
        self.slider_preview_fill = QSlider(Qt.Horizontal)
        self.slider_preview_fill.setRange(10, 96)
        self.slider_preview_fill.setValue(62)
        self.slider_preview_fill.valueChanged.connect(
            lambda val: self.studio_mascot.set_appearance(hydration_ratio=val / 100.0)
        )
        fill_row.addWidget(self.slider_preview_fill, 1)
        sl.addLayout(fill_row)

        layout.addWidget(stage_card)

        # Customization controls card
        cust_card = _make_card("card")
        cl = QVBoxLayout(cust_card)
        cl.setContentsMargins(22, 18, 22, 18)
        cl.setSpacing(14)

        row_top = QGridLayout()
        row_top.setHorizontalSpacing(18)
        row_top.setVerticalSpacing(10)

        ln = QLabel("Companion name")
        ln.setObjectName("field_label")
        self.txt_char_name = QLineEdit()
        self.txt_char_name.setMaxLength(24)
        row_top.addWidget(ln, 0, 0)
        row_top.addWidget(self.txt_char_name, 1, 0)

        lm = QLabel("Overlay display mode")
        lm.setObjectName("field_label")
        self.combo_mode = QComboBox()
        self.combo_mode.addItem("Slide-in on reminder only", "slide_in_overlay")
        self.combo_mode.addItem("Always-on-top desktop pet", "desktop_pet")
        row_top.addWidget(lm, 0, 1)
        row_top.addWidget(self.combo_mode, 1, 1)

        ls = QLabel("Graphics source")
        ls.setObjectName("field_label")
        self.combo_src = QComboBox()
        self.combo_src.addItem("Dripsy 2.0 (Procedural Vector Rig)", "default")
        self.combo_src.addItem("Custom AI Sprites / GIFs", "custom")
        self.combo_src.currentIndexChanged.connect(self.toggle_source_fields)
        row_top.addWidget(ls, 2, 0)
        row_top.addWidget(self.combo_src, 3, 0)

        la = QLabel("Accessory")
        la.setObjectName("field_label")
        self.combo_accessory = QComboBox()
        for acc_id, acc_label in character.ACCESSORIES:
            self.combo_accessory.addItem(acc_label, acc_id)
        self.combo_accessory.currentIndexChanged.connect(self._on_accessory_changed)
        row_top.addWidget(la, 2, 1)
        row_top.addWidget(self.combo_accessory, 3, 1)

        cl.addLayout(row_top)

        # Palette swatches (procedural mode)
        self.color_container = QWidget()
        col_v = QVBoxLayout(self.color_container)
        col_v.setContentsMargins(0, 0, 0, 0)
        col_v.setSpacing(8)
        lp = QLabel("Color palette")
        lp.setObjectName("field_label")
        col_v.addWidget(lp)

        sw_row = QHBoxLayout()
        sw_row.setSpacing(8)
        self._swatch_buttons: list[ColorSwatchButton] = []
        for pname, pinfo in character.PALETTES.items():
            sw = ColorSwatchButton(pinfo["hex"], f"{pname} — {pinfo['desc']}")
            sw.clicked.connect(lambda _checked, hx=pinfo["hex"]: self._select_color(hx))
            sw_row.addWidget(sw)
            self._swatch_buttons.append(sw)

        btn_pick = QPushButton("Custom...")
        btn_pick.setProperty("class", "secondary-btn")
        btn_pick.clicked.connect(self.pick_color)
        sw_row.addWidget(btn_pick)
        sw_row.addStretch()
        col_v.addLayout(sw_row)

        self.chk_water_fill = QCheckBox("Show live internal hydration level inside mascot body")
        self.chk_water_fill.toggled.connect(
            lambda checked: self.studio_mascot.set_appearance(show_water_fill=checked)
        )
        col_v.addWidget(self.chk_water_fill)
        cl.addWidget(self.color_container)

        # Custom sprites path + live checklist (custom mode)
        self.path_container = QWidget()
        pv = QVBoxLayout(self.path_container)
        pv.setContentsMargins(0, 0, 0, 0)
        pv.setSpacing(8)
        lcp = QLabel("Custom sprites directory")
        lcp.setObjectName("field_label")
        pv.addWidget(lcp)
        pr = QHBoxLayout()
        self.txt_sprite_path = QLineEdit()
        self.txt_sprite_path.textChanged.connect(lambda _t: self._refresh_sprite_checklist())
        pr.addWidget(self.txt_sprite_path)
        btn_browse = QPushButton("Browse...")
        btn_browse.setProperty("class", "secondary-btn")
        btn_browse.clicked.connect(self.browse_sprite_folder)
        pr.addWidget(btn_browse)
        pv.addLayout(pr)

        self.lbl_sprite_checklist = QLabel("")
        self.lbl_sprite_checklist.setWordWrap(True)
        self.lbl_sprite_checklist.setObjectName("muted_label")
        pv.addWidget(self.lbl_sprite_checklist)
        cl.addWidget(self.path_container)

        # Scale & slide speed
        sc_row = QHBoxLayout()
        sc_row.setSpacing(18)
        sc_col = QVBoxLayout()
        lsc = QLabel("Overlay scale")
        lsc.setObjectName("field_label")
        self.lbl_scale_val = QLabel("100%")
        self.slider_scale = QSlider(Qt.Horizontal)
        self.slider_scale.setRange(60, 180)
        self.slider_scale.setValue(100)
        self.slider_scale.valueChanged.connect(lambda v: self.lbl_scale_val.setText(f"{v}%"))
        sc_hdr = QHBoxLayout()
        sc_hdr.addWidget(lsc)
        sc_hdr.addStretch()
        sc_hdr.addWidget(self.lbl_scale_val)
        sc_col.addLayout(sc_hdr)
        sc_col.addWidget(self.slider_scale)
        sc_row.addLayout(sc_col, 1)

        sp_col = QVBoxLayout()
        lsp = QLabel("Slide transition speed")
        lsp.setObjectName("field_label")
        self.spin_speed = QSpinBox()
        self.spin_speed.setRange(5, 60)
        sp_col.addWidget(lsp)
        sp_col.addWidget(self.spin_speed)
        sc_row.addLayout(sp_col, 1)
        cl.addLayout(sc_row)

        layout.addWidget(cust_card)

        btn_row = QHBoxLayout()
        btn_export_gif = QPushButton("Export Dripsy GIFs...")
        btn_export_gif.setProperty("class", "secondary-btn")
        btn_export_gif.clicked.connect(self._export_gifs)
        btn_row.addWidget(btn_export_gif)

        btn_reset_pos = QPushButton("Reset Position")
        btn_reset_pos.setProperty("class", "secondary-btn")
        btn_reset_pos.clicked.connect(self._reset_position)
        btn_row.addWidget(btn_reset_pos)
        btn_row.addStretch()

        btn_apply = QPushButton("Apply Mascot Settings")
        btn_apply.setProperty("class", "primary-btn")
        btn_apply.clicked.connect(self.save_settings)
        btn_row.addWidget(btn_apply)
        layout.addLayout(btn_row)

        layout.addStretch()
        return scroll

    # ------------------------------------------------------------------
    # Tab 4: History & Stats
    # ------------------------------------------------------------------
    def _create_history_tab(self) -> QWidget:
        scroll, layout = _make_scroll_page()

        hdr = QHBoxLayout()
        tc = QVBoxLayout()
        t = QLabel("History & Analytics")
        t.setObjectName("page_title")
        sub = QLabel("Track daily consistency, weekly averages, and goal completion.")
        sub.setObjectName("page_subtitle")
        tc.addWidget(t)
        tc.addWidget(sub)
        hdr.addLayout(tc)
        hdr.addStretch()

        self._range_btns: list[QPushButton] = []
        for days in (7, 14, 30):
            b = QPushButton(f"{days}D")
            b.setProperty("class", "chip-btn")
            b.setCheckable(True)
            b.setChecked(days == 7)
            b.clicked.connect(lambda _c, d=days: self._set_history_range(d))
            hdr.addWidget(b)
            self._range_btns.append(b)
        layout.addLayout(hdr)

        # Metric tiles
        tiles = QHBoxLayout()
        tiles.setSpacing(12)
        self.tile_avg = self._build_metric_tile("0.0", "7-DAY AVG / DAY")
        self.tile_rate = self._build_metric_tile("0%", "30-DAY GOAL RATE")
        self.tile_total = self._build_metric_tile("0", "ALL-TIME GLASSES")
        self.tile_best = self._build_metric_tile("0d", "BEST STREAK")
        for tile, _ in (self.tile_avg, self.tile_rate, self.tile_total, self.tile_best):
            tiles.addWidget(tile, 1)
        layout.addLayout(tiles)

        # Chart card
        cc = _make_card("card")
        cl = QVBoxLayout(cc)
        cl.setContentsMargins(20, 18, 20, 16)
        self.lbl_chart_heading = QLabel("7-Day Hydration Trend")
        self.lbl_chart_heading.setObjectName("card_title")
        cl.addWidget(self.lbl_chart_heading)
        self.full_chart = HistoryBarChartWidget()
        self.full_chart.setMinimumHeight(260)
        cl.addWidget(self.full_chart)
        layout.addWidget(cc)

        # Actions
        ar = QHBoxLayout()
        ar.addStretch()
        btn_reset = QPushButton("Reset Today")
        btn_reset.setProperty("class", "danger-btn")
        btn_reset.clicked.connect(self._reset_today)
        ar.addWidget(btn_reset)
        btn_csv = QPushButton("Export CSV...")
        btn_csv.setProperty("class", "primary-btn")
        btn_csv.clicked.connect(self._export_csv)
        ar.addWidget(btn_csv)
        layout.addLayout(ar)

        layout.addStretch()
        return scroll

    def _build_metric_tile(self, val: str, label: str) -> tuple[QFrame, QLabel]:
        card = _make_card("card")
        vl = QVBoxLayout(card)
        vl.setContentsMargins(16, 14, 16, 14)
        vl.setSpacing(2)
        lv = QLabel(val)
        lv.setObjectName("metric_value")
        ll = QLabel(label)
        ll.setObjectName("metric_label")
        vl.addWidget(lv)
        vl.addWidget(ll)
        return card, lv

    # ------------------------------------------------------------------
    # Tab 5: Diagnostics
    # ------------------------------------------------------------------
    def _create_diagnostics_tab(self) -> QWidget:
        scroll, layout = _make_scroll_page()

        t = QLabel("System Diagnostics")
        t.setObjectName("page_title")
        sub = QLabel("Storage locations, active runtime backend, startup status, and event logs.")
        sub.setObjectName("page_subtitle")
        layout.addWidget(t)
        layout.addWidget(sub)

        info_card = _make_card("card")
        il = QVBoxLayout(info_card)
        il.setContentsMargins(20, 16, 20, 16)
        il.setSpacing(8)

        self.lbl_config_path = QLabel("Settings Location: ")
        self.lbl_stats_path = QLabel("Stats Location: ")
        self.lbl_log_path = QLabel("Log File: ")
        self.lbl_startup_status = QLabel("Startup Registration: ")
        self.lbl_runtime_info = QLabel("Runtime: ")
        for lbl in (
            self.lbl_config_path,
            self.lbl_stats_path,
            self.lbl_log_path,
            self.lbl_startup_status,
            self.lbl_runtime_info,
        ):
            lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
            lbl.setWordWrap(True)
            il.addWidget(lbl)
        layout.addWidget(info_card)

        btn_bar = QHBoxLayout()
        btn_open_dir = QPushButton("Open Data Folder")
        btn_open_dir.setProperty("class", "secondary-btn")
        btn_open_dir.clicked.connect(lambda: _open_path_in_os(self.app.paths.config_dir))
        btn_bar.addWidget(btn_open_dir)

        btn_open_log = QPushButton("Open Log File")
        btn_open_log.setProperty("class", "secondary-btn")
        btn_open_log.clicked.connect(lambda: _open_path_in_os(self.app.paths.log_path))
        btn_bar.addWidget(btn_open_log)

        btn_copy = QPushButton("Copy Diagnostics")
        btn_copy.setProperty("class", "secondary-btn")
        btn_copy.clicked.connect(self._copy_diagnostics)
        btn_bar.addWidget(btn_copy)

        btn_refresh = QPushButton("Refresh")
        btn_refresh.setProperty("class", "primary-btn")
        btn_refresh.clicked.connect(self.refresh_diagnostics)
        btn_bar.addWidget(btn_refresh)
        btn_bar.addStretch()
        layout.addLayout(btn_bar)

        lbl_ev = QLabel("Session Events & Log Tail")
        lbl_ev.setObjectName("card_title")
        layout.addWidget(lbl_ev)

        self.diagnostics_browser = QTextBrowser()
        self.diagnostics_browser.setMinimumHeight(260)
        layout.addWidget(self.diagnostics_browser)

        return scroll

    # ------------------------------------------------------------------
    # Data binding & actions
    # ------------------------------------------------------------------
    def _bottle_glasses(self) -> int:
        gml = max(1, int(self.app.cfg.get("glass_ml", 250)))
        bml = max(1, int(self.app.cfg.get("bottle_ml", 500)))
        return max(1, int(round(bml / gml)))

    def load_data(self) -> None:
        cfg = self.app.cfg

        self.spin_interval.setValue(int(cfg.get("interval_minutes", 45)))
        self.spin_snooze.setValue(int(cfg.get("snooze_minutes", 10)))
        self.spin_goal.setValue(int(cfg.get("daily_goal_glasses", 8)))
        self.spin_auto_snooze.setValue(int(cfg.get("auto_snooze_seconds", 120)))
        self.spin_glass_ml.setValue(int(cfg.get("glass_ml", 250)))
        self.spin_bottle_ml.setValue(int(cfg.get("bottle_ml", 500)))

        self.chk_sound.setChecked(bool(cfg.get("sound_enabled", True)))
        snd_idx = self.combo_sound.findData(cfg.get("sound_style", "droplet"))
        if snd_idx >= 0:
            self.combo_sound.setCurrentIndex(snd_idx)
        self.chk_startup.setChecked(bool(cfg.get("start_with_windows", True)))
        self.chk_quiet.setChecked(bool(cfg.get("quiet_hours_enabled", True)))
        self.chk_bubble.setChecked(bool(cfg.get("show_speech_bubble_in_overlay", True)))

        qstart = str(cfg.get("quiet_hours_start", "23:00"))
        qend = str(cfg.get("quiet_hours_end", "07:00"))
        self.txt_quiet_start.setText(qstart)
        self.txt_quiet_end.setText(qend)
        self.time_quiet_start.setTime(QTime.fromString(qstart, "HH:mm"))
        self.time_quiet_end.setTime(QTime.fromString(qend, "HH:mm"))
        self.toggle_quiet_fields()

        # Mascot settings
        self.txt_char_name.setText(str(cfg.get("character_name", "Dripsy")))
        mode_idx = self.combo_mode.findData(cfg.get("overlay_mode", "slide_in_overlay"))
        if mode_idx >= 0:
            self.combo_mode.setCurrentIndex(mode_idx)
        src_idx = self.combo_src.findData(cfg.get("character_source", "default"))
        if src_idx >= 0:
            self.combo_src.setCurrentIndex(src_idx)
        self.selected_accessory = cfg.get("character_accessory", "leaf")
        acc_idx = self.combo_accessory.findData(self.selected_accessory)
        if acc_idx >= 0:
            self.combo_accessory.setCurrentIndex(acc_idx)
        self.selected_color = character.normalize_hex_color(cfg.get("character_color", "#4CC3F7"))
        self._update_swatch_selection()
        self.chk_water_fill.setChecked(bool(cfg.get("show_hydration_in_mascot", True)))
        self.txt_sprite_path.setText(str(cfg.get("custom_sprites_path", "assets/custom")))
        self.slider_scale.setValue(int(round(float(cfg.get("character_scale", 1.0)) * 100)))
        self.spin_speed.setValue(int(cfg.get("slide_speed", 15)))
        self.toggle_source_fields()

        # Apply appearance to live mascot previews
        self._sync_mascot_previews()

        # Brand caption
        char_name = str(cfg.get("character_name", "Dripsy"))
        self.lbl_brand_sub.setText(f"v{__version__} · {char_name}")
        self.lbl_mascot_caption.setText(f"{char_name} · Click to wave")

        # Diagnostics paths
        self.lbl_config_path.setText(f"<b>Settings Location:</b> {self.app.paths.config_path}")
        self.lbl_stats_path.setText(f"<b>Stats Location:</b> {self.app.paths.stats_path}")
        self.lbl_log_path.setText(f"<b>Log File:</b> {self.app.paths.log_path}")
        self.lbl_startup_status.setText(f"<b>Startup Registration:</b> {self.app.startup_status.message}")
        backend = getattr(self.app, "ui_backend", "qt")
        self.lbl_runtime_info.setText(f"<b>Active Backend:</b> {backend.upper()}  ·  <b>Python:</b> {sys.version.split()[0]}")

        self.update_dashboard()
        self._refresh_history_tab()

    def _sync_mascot_previews(self) -> None:
        goal = max(1, int(self.app.cfg.get("daily_goal_glasses", 8)))
        ratio = min(1.0, self._today_count() / float(goal))
        show_fill = bool(self.app.cfg.get("show_hydration_in_mascot", True))
        for stage in (self.sidebar_mascot, self.dash_mascot):
            stage.set_appearance(
                color=self.selected_color,
                accessory=self.selected_accessory,
                hydration_ratio=ratio,
                show_water_fill=show_fill,
            )
        self.studio_mascot.set_appearance(
            color=self.selected_color,
            accessory=self.selected_accessory,
            hydration_ratio=self.slider_preview_fill.value() / 100.0,
            show_water_fill=self.chk_water_fill.isChecked(),
        )

    def update_dashboard(self) -> None:
        today_count = self._today_count()
        goal = max(1, int(self.app.cfg.get("daily_goal_glasses", 8)))
        glass_ml = int(self.app.cfg.get("glass_ml", 250))
        bottle_ml = int(self.app.cfg.get("bottle_ml", 500))

        self.ring.set_progress(today_count, goal, glass_ml)
        self.lbl_glasses.setText(f"{today_count} / {goal} glasses today")
        self.btn_drink1.setText(f"+1 Glass ({glass_ml} ml)")
        self.btn_drink2.setText(f"+1 Bottle ({bottle_ml} ml)")
        self.btn_undo.setEnabled(today_count > 0)

        active_streak = self._active_streak(goal)
        best_streak = self._best_streak(goal)
        self.lbl_streak.setText(f"{active_streak} day{'s' if active_streak != 1 else ''}")
        self.lbl_best_streak.setText(f"{best_streak} day{'s' if best_streak != 1 else ''}")

        if hasattr(self.app.reminders, "get_pace_status"):
            pace_text, _ = self.app.reminders.get_pace_status(dt.datetime.now(), today_count, goal)
            self.lbl_pace.setText(pace_text)

        paused = bool(getattr(self.app, "paused_today", False))
        if paused:
            self.btn_pause.setText("Resume")
        else:
            self.btn_pause.setText("Pause Today")

        in_quiet = bool(self.app._in_quiet_hours()) if hasattr(self.app, "_in_quiet_hours") else False
        self.btn_snooze.setEnabled(not paused and not in_quiet)

        # Update 7-day mini chart
        self.dash_chart.set_data(self._history(7), goal)

        # Update today's drink timeline
        self.today_events_list.clear()
        st = self._stats()
        events = st.get_today_events() if st is not None and hasattr(st, "get_today_events") else []
        if not events:
            self.today_events_list.addItem("No drinks logged yet today.")
        else:
            for ev in reversed(events[-20:]):
                ts = ev.get("time", "--:--")
                lbl = ev.get("label", "water")
                amt = int(ev.get("amount", 1))
                self.today_events_list.addItem(f"{ts}  +{amt} ({amt * glass_ml} ml) · {lbl}")

        # Sync mascot internal water fill
        self.dash_mascot.set_appearance(hydration_ratio=min(1.0, today_count / float(goal)))
        self.sidebar_mascot.set_appearance(hydration_ratio=min(1.0, today_count / float(goal)))
        self.update_countdown()

    def update_countdown(self) -> None:
        text = self.app.reminders.status_label(
            dt.datetime.now(),
            getattr(self.app, "_next_reminder_time", None),
            paused_today=bool(getattr(self.app, "paused_today", False)),
        )
        self.lbl_countdown.setText(text)

    def log_drink(self, glasses: int) -> None:
        def _act():
            self.app.handle_drink(glasses)
            self.update_dashboard()
            self._refresh_history_tab()

        self.dash_mascot.set_state(
            "goal_reached" if (self._today_count() + glasses) >= int(self.app.cfg.get("daily_goal_glasses", 8)) else "drink",
            loops=1,
            then_state="idle",
        )
        self._dispatch(_act)

    def undo_drink(self) -> None:
        if hasattr(self.app, "handle_undo_drink"):
            self._dispatch(lambda: (self.app.handle_undo_drink(), self.update_dashboard(), self._refresh_history_tab()))
            self._show_toast("Removed last logged drink.")

    def snooze_reminder(self) -> None:
        self._dispatch(lambda: (self.app.handle_snooze(), self.update_dashboard()))
        self.dash_mascot.set_state("sleepy", loops=1, then_state="idle")
        self._show_toast(f"Snoozed for {self.app.cfg.get('snooze_minutes', 10)} minutes.")

    def toggle_pause(self) -> None:
        if hasattr(self.app, "_toggle_pause"):
            self.app._toggle_pause()
        else:
            self.app.paused_today = not self.app.paused_today
        self.update_dashboard()
        if hasattr(self.app, "_update_tray_title"):
            self.app._update_tray_title()

    def toggle_quiet_fields(self) -> None:
        self.qh_container.setEnabled(self.chk_quiet.isChecked())

    def toggle_source_fields(self) -> None:
        custom_selected = self.combo_src.currentData() == "custom"
        self.color_container.setVisible(not custom_selected)
        self.path_container.setVisible(custom_selected)
        if custom_selected:
            self._refresh_sprite_checklist()

    def _select_studio_state(self, state_id: str) -> None:
        for chip in self._state_chips:
            chip.setChecked(chip.text().lower().replace("!", "") == state_id.replace("_reached", "") or (state_id == "in" and chip.text() == "Enter") or (state_id == "out" and chip.text() == "Exit"))
        self.studio_mascot.set_state(state_id)

    def _on_accessory_changed(self) -> None:
        self.selected_accessory = self.combo_accessory.currentData() or "leaf"
        self.studio_mascot.set_appearance(accessory=self.selected_accessory)

    def _select_color(self, hex_color: str) -> None:
        self.selected_color = character.normalize_hex_color(hex_color)
        self._update_swatch_selection()
        self.studio_mascot.set_appearance(color=self.selected_color)
        self._apply_theme()

    def _update_swatch_selection(self) -> None:
        for sw in self._swatch_buttons:
            sw.set_selected(character.normalize_hex_color(sw.hex_color) == self.selected_color)

    def pick_color(self) -> None:
        col = QColorDialog.getColor(QColor(self.selected_color), self, "Select Mascot Color")
        if col.isValid():
            self._select_color(col.name())

    def browse_sprite_folder(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Select Custom Sprites Folder", self.txt_sprite_path.text())
        if d:
            self.txt_sprite_path.setText(d)

    def _refresh_sprite_checklist(self) -> None:
        report = inspect_custom_sprites(self.txt_sprite_path.text().strip())
        if not report.exists:
            self.lbl_sprite_checklist.setText(
                f"Folder not found: {report.directory}\nAll states will seamlessly fall back to Dripsy 2.0."
            )
            return
        lines: list[str] = []
        for st in CORE_STATES:
            rep = report.states.get(st)
            if rep and not rep.fallback_used:
                extra = f" (skipped {len(rep.invalid_files)} bad)" if rep.invalid_files else ""
                lines.append(f"[OK] {st}: {rep.frame_count} frame(s){extra}")
            else:
                lines.append(f"[FALLBACK] {st}: will use Dripsy 2.0")
        self.lbl_sprite_checklist.setText("  |  ".join(lines[:3]) + "\n" + "  |  ".join(lines[3:]))

    def _preview_sound(self) -> None:
        style = self.combo_sound.currentData() or "droplet"
        played = soundmod.play_reminder_sound(self.app.paths.cache_dir, style)
        if not played:
            QApplication.beep()
            self._show_toast("Audio preview triggered (system fallback).")

    def _toggle_theme(self) -> None:
        self._theme_mode = "light" if self._theme_mode == "dark" else "dark"
        self._apply_theme()
        new_cfg = dict(self.app.cfg)
        new_cfg["theme_mode"] = self._theme_mode
        self._dispatch(lambda: self.app._apply_settings(new_cfg))

    def test_reminder(self) -> None:
        self._dispatch(self.app.test_reminder)

    def _reset_position(self) -> None:
        new_cfg = dict(self.app.cfg)
        new_cfg["character_x"] = None
        new_cfg["character_y"] = None
        self._dispatch(lambda: self.app._apply_settings(new_cfg))
        self._show_toast("Companion position reset to bottom-right corner.")

    def _export_gifs(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Choose Folder to Export Dripsy 2.0 GIFs")
        if not folder:
            return
        try:
            for st in ("idle", "happy", "drink", "reminder", "sleepy", "in", "out", "goal_reached"):
                character.export_state_gif(
                    st,
                    Path(folder) / st / f"{st}.gif",
                    color=self.selected_color,
                    accessory=self.selected_accessory,
                    size=200,
                )
            self._show_toast(f"Exported 8 animated Dripsy GIFs to {folder}")
        except Exception as exc:
            self._show_toast(f"GIF export failed: {exc}", is_error=True)

    def _set_history_range(self, days: int) -> None:
        self._history_days = days
        for b in self._range_btns:
            b.setChecked(b.text() == f"{days}D")
        self._refresh_history_tab()

    def _refresh_history_tab(self) -> None:
        goal = max(1, int(self.app.cfg.get("daily_goal_glasses", 8)))
        hist = self._history(self._history_days)
        self.lbl_chart_heading.setText(f"{self._history_days}-Day Hydration Trend")
        self.full_chart.set_data(hist, goal)

        st = self._stats()
        if st is not None:
            self.tile_avg[1].setText(f"{st.get_weekly_average(7):.1f}")
            self.tile_rate[1].setText(f"{st.get_goal_completion_rate(goal, 30):.0f}%")
            self.tile_total[1].setText(f"{st.get_total_glasses():,}")
            self.tile_best[1].setText(f"{st.get_best_streak(goal)}d")

    def _export_csv(self) -> None:
        st = self._stats()
        if st is None:
            return
        default_file = str(self.app.paths.exports_dir / "waterbuddy_history.csv")
        target, _ = QFileDialog.getSaveFileName(self, "Export Hydration History", default_file, "CSV Files (*.csv)")
        if not target:
            return
        try:
            st.export_csv(target, int(self.app.cfg.get("glass_ml", 250)))
            self._show_toast(f"Exported history to {target}")
        except OSError as exc:
            self._show_toast(f"Export failed: {exc}", is_error=True)

    def _reset_today(self) -> None:
        reply = QMessageBox.question(
            self,
            "Reset Today's Count",
            "Clear all logged glasses for today?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            st = self._stats()
            if st is not None:
                st.reset_today()
            self.update_dashboard()
            self._refresh_history_tab()
            if hasattr(self.app, "_update_tray_title"):
                self.app._update_tray_title()
            self._show_toast("Today's count cleared.")

    def save_settings(self) -> None:
        start_time = self.time_quiet_start.time().toString("HH:mm")
        end_time = self.time_quiet_end.time().toString("HH:mm")
        self.txt_quiet_start.setText(start_time)
        self.txt_quiet_end.setText(end_time)

        new_cfg = dict(self.app.cfg)
        new_cfg["interval_minutes"] = self.spin_interval.value()
        new_cfg["snooze_minutes"] = self.spin_snooze.value()
        new_cfg["daily_goal_glasses"] = self.spin_goal.value()
        new_cfg["auto_snooze_seconds"] = self.spin_auto_snooze.value()
        new_cfg["glass_ml"] = self.spin_glass_ml.value()
        new_cfg["bottle_ml"] = self.spin_bottle_ml.value()
        new_cfg["sound_enabled"] = self.chk_sound.isChecked()
        new_cfg["sound_style"] = self.combo_sound.currentData() or "droplet"
        new_cfg["start_with_windows"] = self.chk_startup.isChecked()
        new_cfg["quiet_hours_enabled"] = self.chk_quiet.isChecked()
        new_cfg["quiet_hours_start"] = start_time
        new_cfg["quiet_hours_end"] = end_time
        new_cfg["show_speech_bubble_in_overlay"] = self.chk_bubble.isChecked()

        new_cfg["character_name"] = self.txt_char_name.text().strip() or "Dripsy"
        new_cfg["overlay_mode"] = self.combo_mode.currentData() or "slide_in_overlay"
        new_cfg["character_source"] = self.combo_src.currentData() or "default"
        new_cfg["character_accessory"] = self.combo_accessory.currentData() or "leaf"
        new_cfg["character_color"] = self.selected_color
        new_cfg["show_hydration_in_mascot"] = self.chk_water_fill.isChecked()
        new_cfg["custom_sprites_path"] = self.txt_sprite_path.text().strip() or "assets/custom"
        new_cfg["character_scale"] = round(self.slider_scale.value() / 100.0, 2)
        new_cfg["slide_speed"] = self.spin_speed.value()
        new_cfg["theme_mode"] = self._theme_mode

        def _apply() -> None:
            self.app._apply_settings(new_cfg)
            self._apply_theme()
            self.load_data()
            self._show_toast("Settings saved and applied.")

        self._dispatch(_apply)

    def refresh_diagnostics(self) -> None:
        self.lbl_startup_status.setText(f"<b>Startup Registration:</b> {self.app.startup_status.message}")
        self.diagnostics_browser.clear()

        cfg_store = getattr(self.app, "config_store", None)
        if cfg_store and getattr(cfg_store, "last_recovery_message", None):
            self.diagnostics_browser.append(
                f"<span style='color:{self.pal.warning};'>[RECOVERY]</span> {cfg_store.last_recovery_message}"
            )

        events = self.app.diagnostics.recent_events()
        if not events:
            self.diagnostics_browser.append("No warnings or errors recorded in this session.")
        else:
            for ev in events:
                col = self.pal.danger if ev.level == "error" else self.pal.warning
                ts = getattr(ev, "timestamp", "")
                prefix = f"{ts} " if ts else ""
                self.diagnostics_browser.append(
                    f"<span style='color:{col};'>{prefix}[{ev.level.upper()}]</span> {ev.message}"
                )

        if hasattr(self.app.diagnostics, "read_log_tail"):
            tail = self.app.diagnostics.read_log_tail(40)
            if tail:
                self.diagnostics_browser.append("\n--- Log File Tail ---")
                for line in tail:
                    self.diagnostics_browser.append(line)
        else:
            log_path = Path(self.app.paths.log_path)
            if log_path.exists():
                self.diagnostics_browser.append("\n--- Log File Tail ---")
                try:
                    lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-20:]
                    for line in lines:
                        self.diagnostics_browser.append(line)
                except OSError as exc:
                    self.diagnostics_browser.append(f"Could not read log file: {exc}")

    def _copy_diagnostics(self) -> None:
        lines = [
            f"Water Buddy v{__version__}",
            f"Config: {self.app.paths.config_path}",
            f"Stats: {self.app.paths.stats_path}",
            f"Log: {self.app.paths.log_path}",
            f"Startup: {self.app.startup_status.message}",
            f"Backend: {getattr(self.app, 'ui_backend', 'unknown')}",
            "",
            self.diagnostics_browser.toPlainText(),
        ]
        cb = QApplication.clipboard()
        if cb:
            cb.setText("\n".join(lines))
            self._show_toast("Diagnostics copied to clipboard.")

    def _confirm_quit(self) -> None:
        self._allow_close = True
        self._dispatch(self.app.quit_app)

    def force_close(self) -> None:
        self._allow_close = True
        self.timer.stop()
        self.dash_mascot.pause()
        self.studio_mascot.pause()
        self.sidebar_mascot.pause()
        self.close()

    def closeEvent(self, event: QCloseEvent) -> None:
        # Keep WaterBuddy running quietly in the system tray when the window is closed
        if not self._allow_close and getattr(self.app, "tray_available", False):
            event.ignore()
            self.hide()
            return
        self.timer.stop()
        self.dash_mascot.pause()
        self.studio_mascot.pause()
        self.sidebar_mascot.pause()
        super().closeEvent(event)
