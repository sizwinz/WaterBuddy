"""Water Buddy v2.0 - PySide6 Control Center."""
from __future__ import annotations

import datetime as dt
import html
import os
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import Qt, QTime, QTimer
from PySide6.QtGui import QCloseEvent, QColor, QFont, QIcon, QPixmap, QShowEvent
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QColorDialog,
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
    QStackedWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from water_buddy import __version__
from water_buddy.graphics import character
from water_buddy.graphics.sprite_loader import CORE_STATES, inspect_custom_sprites
from water_buddy.services import sound as soundmod
from water_buddy.ui.theme import ThemePalette, apply_tabular_figures, build_palette, build_stylesheet
from water_buddy.ui.win32_window import apply_window_icon_win32, apply_window_titlebar_theme
from water_buddy.ui.widgets import (
    ChevronComboBox,
    ColorSwatchButton,
    DripsyStageWidget,
    HistoryBarChartWidget,
    HydrationRingWidget,
    NavButton,
    SegmentedControl,
    StatusPill,
    StepperSpinBox,
    StepperTimeEdit,
    ToggleSwitch,
)

if TYPE_CHECKING:
    from water_buddy.main import WaterBuddyApp


def _make_card(class_name: str = "card") -> QFrame:
    card = QFrame()
    card.setProperty("class", class_name)
    return card


def _h_rule() -> QFrame:
    line = QFrame()
    line.setObjectName("h_rule")
    line.setFrameShape(QFrame.HLine)
    return line


def _v_rule() -> QFrame:
    line = QFrame()
    line.setObjectName("v_rule")
    line.setFrameShape(QFrame.VLine)
    return line


def _make_scroll_page() -> tuple[QScrollArea, QVBoxLayout]:
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    inner = QWidget()
    layout = QVBoxLayout(inner)
    layout.setContentsMargins(28, 24, 28, 24)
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

        self._nav_buttons: list[NavButton] = []
        self._toggles: list[ToggleSwitch] = []
        self._pills: list[StatusPill] = []
        self._chevron_controls: list[Any] = []
        self._swatch_buttons: list[ColorSwatchButton] = []
        self._sprite_pills: dict[str, StatusPill] = {}

        self.setWindowTitle(f"Water Buddy v{__version__} - Control Center")
        self.setMinimumSize(900, 620)
        self.resize(960, 680)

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

    def _tabular_font(self, pixel_size: int, weight: QFont.Weight = QFont.DemiBold) -> QFont:
        font = apply_tabular_figures(QFont(self.pal.ui_font))
        font.setPixelSize(pixel_size)
        font.setWeight(weight)
        return font

    def _register_toggle(self, text: str) -> ToggleSwitch:
        toggle = ToggleSwitch(text)
        self._toggles.append(toggle)
        return toggle

    def _register_pill(self, text: str = "", tone: str = "neutral") -> StatusPill:
        pill = StatusPill(text, tone)
        self._pills.append(pill)
        return pill

    def _make_spinbox(self, low: int, high: int, suffix: str = "", step: int = 1) -> StepperSpinBox:
        box = StepperSpinBox()
        box.setRange(low, high)
        box.setSingleStep(step)
        if suffix:
            box.setSuffix(suffix)
        self._chevron_controls.append(box)
        return box

    def _make_combobox(self) -> ChevronComboBox:
        combo = ChevronComboBox()
        self._chevron_controls.append(combo)
        return combo

    def _make_time_edit(self) -> StepperTimeEdit:
        te = StepperTimeEdit()
        te.setDisplayFormat("HH:mm")
        self._chevron_controls.append(te)
        return te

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

        for btn in self._nav_buttons:
            btn.set_theme_colors(self.pal.text, self.pal.text_dim, self.pal.sidebar_bg, self.pal.card_alt)
        for toggle in self._toggles:
            toggle.apply_palette(self.pal)
        for pill in self._pills:
            pill.apply_palette(self.pal)
        for ctrl in self._chevron_controls:
            ctrl.set_chevron_color(self.pal.text_muted)
        for sw in self._swatch_buttons:
            sw.set_ring_color(self.pal.text)

        if hasattr(self, "ring"):
            self.ring.set_theme_colors(
                self.pal.accent,
                self.pal.card_alt,
                self.pal.text,
                self.pal.text_dim,
                self.pal.success,
            )
        chart_grid = "#EAEAEF" if self.pal.mode == "light" else "#1E1E22"
        chart_below = "#D8D8DF" if self.pal.mode == "light" else "#2B2B31"
        chart_goal_line = "#A1A1AA" if self.pal.mode == "light" else "#565660"
        for chart_attr in ("dash_chart", "full_chart"):
            chart = getattr(self, chart_attr, None)
            if chart is not None:
                chart.set_theme_colors(
                    accent=self.pal.accent,
                    track=chart_below,
                    text=self.pal.text_dim,
                    grid=chart_grid,
                    text_hi=self.pal.text,
                    goal_met=self.pal.success,
                    baseline=self.pal.border_strong,
                    goal_line=chart_goal_line,
                )
        if hasattr(self, "btn_theme"):
            self.btn_theme.setText("Light mode" if self._theme_mode == "dark" else "Dark mode")
        self._sync_native_window_chrome()

    def _sync_native_window_chrome(self) -> None:
        if not self.isVisible():
            return
        caption_hex = self.pal.sidebar_bg if self.pal.mode == "light" else self.pal.bg
        apply_window_titlebar_theme(
            self,
            caption_hex=caption_hex,
            text_hex=self.pal.text,
            border_hex=self.pal.border,
            is_dark=(self.pal.mode == "dark"),
        )
        icon_candidate = getattr(self.app.paths, "icon_path", None)
        if isinstance(icon_candidate, (str, Path)):
            apply_window_icon_win32(self, icon_candidate)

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
        sidebar.setFixedWidth(212)
        sl = QVBoxLayout(sidebar)
        sl.setContentsMargins(12, 16, 12, 14)
        sl.setSpacing(4)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        brand_row.setContentsMargins(2, 0, 2, 14)
        self.sidebar_mascot: DripsyStageWidget | None = None
        logo_candidate = getattr(self.app.paths, "logo_path", None)
        logo_file = Path(logo_candidate) if isinstance(logo_candidate, (str, Path)) else None
        if logo_file is not None and logo_file.exists():
            icon_candidate = getattr(self.app.paths, "icon_path", None)
            if isinstance(icon_candidate, (str, Path)) and Path(icon_candidate).exists():
                self.setWindowIcon(QIcon(str(icon_candidate)))
            else:
                self.setWindowIcon(QIcon(str(logo_file)))
            self.sidebar_logo = QLabel()
            dpr = max(1.0, min(2.0, self.devicePixelRatioF()))
            px = int(round(36 * dpr))
            pm = QPixmap(str(logo_file)).scaled(px, px, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            pm.setDevicePixelRatio(dpr)
            self.sidebar_logo.setPixmap(pm)
            self.sidebar_logo.setFixedSize(36, 36)
            self.sidebar_logo.setAlignment(Qt.AlignCenter)
            brand_row.addWidget(self.sidebar_logo)
        else:
            self.sidebar_logo = None
            self.sidebar_mascot = DripsyStageWidget(
                size=40,
                color=self.selected_color,
                accessory=self.selected_accessory,
                hydration_ratio=0.65,
                show_water_fill=False,
                interactive_poke=True,
            )
            brand_row.addWidget(self.sidebar_mascot)
        brand_txt = QVBoxLayout()
        brand_txt.setSpacing(1)
        lbl_brand = QLabel("Water Buddy")
        lbl_brand.setObjectName("brand_title")
        self.lbl_brand_sub = QLabel(f"v{__version__} / {self.app.cfg.get('character_name', 'Dripsy')}")
        self.lbl_brand_sub.setObjectName("brand_sub")
        brand_txt.addWidget(lbl_brand)
        brand_txt.addWidget(self.lbl_brand_sub)
        brand_row.addLayout(brand_txt)
        brand_row.addStretch()
        sl.addLayout(brand_row)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        nav_items = [
            ("Dashboard", "dashboard"),
            ("Schedule", "schedule"),
            ("Mascot Studio", "mascot"),
            ("History", "history"),
            ("Diagnostics", "diagnostics"),
        ]
        for idx, (label, icon_name) in enumerate(nav_items):
            btn = NavButton(label, icon_name)
            self.nav_group.addButton(btn, idx)
            self._nav_buttons.append(btn)
            sl.addWidget(btn)

        self._nav_buttons[0].setChecked(True)
        self.nav_group.idClicked.connect(self.switch_tab)

        sl.addStretch()
        sl.addWidget(_h_rule())
        sl.addSpacing(8)

        self.btn_theme = QPushButton("Light mode")
        self.btn_theme.setProperty("class", "secondary-btn")
        self.btn_theme.setCursor(Qt.PointingHandCursor)
        self.btn_theme.clicked.connect(self._toggle_theme)
        sl.addWidget(self.btn_theme)

        btn_quit = QPushButton("Quit app")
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
        if 0 <= index < len(self._nav_buttons):
            self._nav_buttons[index].setChecked(True)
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

        hdr = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        t = QLabel("Overview")
        t.setObjectName("page_title")
        self.lbl_dash_subtitle = QLabel("Track daily intake, streaks, and reminder schedule.")
        self.lbl_dash_subtitle.setObjectName("page_subtitle")
        title_col.addWidget(t)
        title_col.addWidget(self.lbl_dash_subtitle)
        hdr.addLayout(title_col)
        hdr.addStretch()

        self.lbl_countdown = QLabel("Next Reminder: ...")
        self.lbl_countdown.setObjectName("status_pill")
        hdr.addWidget(self.lbl_countdown, alignment=Qt.AlignVCenter)
        layout.addLayout(hdr)

        # Hero Card: Ring + Stats + Interactive Dripsy Stage
        hero = _make_card("card")
        hl = QHBoxLayout(hero)
        hl.setContentsMargins(24, 18, 20, 18)
        hl.setSpacing(22)

        self.ring = HydrationRingWidget(size=152)
        hl.addWidget(self.ring)

        metrics_col = QVBoxLayout()
        metrics_col.setSpacing(10)

        top_meta = QHBoxLayout()
        top_meta.setSpacing(10)
        self.lbl_glasses = QLabel("0 / 8 glasses today")
        self.lbl_glasses.setFont(self._tabular_font(18, QFont.DemiBold))
        top_meta.addWidget(self.lbl_glasses)
        self.lbl_pace = self._register_pill("Right on track", "accent")
        top_meta.addWidget(self.lbl_pace, alignment=Qt.AlignVCenter)
        top_meta.addStretch()
        metrics_col.addLayout(top_meta)

        metrics_col.addWidget(_h_rule())

        stat_row = QHBoxLayout()
        stat_row.setSpacing(28)

        s1 = QVBoxLayout()
        s1.setSpacing(2)
        lbl_s1 = QLabel("Active streak")
        lbl_s1.setObjectName("metric_label")
        self.lbl_streak = QLabel("0 days")
        self.lbl_streak.setObjectName("metric_value")
        self.lbl_streak.setFont(self._tabular_font(22, QFont.DemiBold))
        s1.addWidget(lbl_s1)
        s1.addWidget(self.lbl_streak)
        stat_row.addLayout(s1)

        stat_row.addWidget(_v_rule())

        s2 = QVBoxLayout()
        s2.setSpacing(2)
        lbl_s2 = QLabel("Best streak")
        lbl_s2.setObjectName("metric_label")
        self.lbl_best_streak = QLabel("0 days")
        self.lbl_best_streak.setObjectName("metric_value")
        self.lbl_best_streak.setFont(self._tabular_font(22, QFont.DemiBold))
        s2.addWidget(lbl_s2)
        s2.addWidget(self.lbl_best_streak)
        stat_row.addLayout(s2)

        stat_row.addStretch()
        metrics_col.addLayout(stat_row)
        metrics_col.addStretch()
        hl.addLayout(metrics_col, 1)

        stage_box = _make_card("stage_card")
        stage_l = QVBoxLayout(stage_box)
        stage_l.setContentsMargins(12, 8, 12, 8)
        stage_l.setSpacing(2)
        stage_l.setAlignment(Qt.AlignCenter)
        self.dash_mascot = DripsyStageWidget(
            size=122,
            color=self.selected_color,
            accessory=self.selected_accessory,
            hydration_ratio=0.55,
            interactive_poke=True,
        )
        stage_l.addWidget(self.dash_mascot)
        self.lbl_mascot_caption = QLabel("Dripsy / Click to wave")
        self.lbl_mascot_caption.setObjectName("brand_sub")
        self.lbl_mascot_caption.setAlignment(Qt.AlignCenter)
        stage_l.addWidget(self.lbl_mascot_caption)
        hl.addWidget(stage_box)

        layout.addWidget(hero)

        # Quick Actions (compact natural widths, one primary action!)
        actions_card = _make_card("card")
        al = QHBoxLayout(actions_card)
        al.setContentsMargins(18, 12, 18, 12)
        al.setSpacing(8)

        at = QLabel("Quick actions")
        at.setObjectName("field_label")
        al.addWidget(at)
        al.addSpacing(8)

        self.btn_drink1 = QPushButton("+1 Glass (250 ml)")
        self.btn_drink1.setProperty("class", "primary-btn")
        self.btn_drink1.setCursor(Qt.PointingHandCursor)
        self.btn_drink1.clicked.connect(lambda: self.log_drink(1))
        al.addWidget(self.btn_drink1)

        self.btn_drink2 = QPushButton("+1 Bottle (500 ml)")
        self.btn_drink2.setProperty("class", "secondary-btn")
        self.btn_drink2.setCursor(Qt.PointingHandCursor)
        self.btn_drink2.clicked.connect(lambda: self.log_drink(self._bottle_glasses()))
        al.addWidget(self.btn_drink2)

        al.addStretch()

        self.btn_undo = QPushButton("Undo")
        self.btn_undo.setProperty("class", "secondary-btn")
        self.btn_undo.setCursor(Qt.PointingHandCursor)
        self.btn_undo.clicked.connect(self.undo_drink)
        al.addWidget(self.btn_undo)

        self.btn_snooze = QPushButton("Snooze")
        self.btn_snooze.setProperty("class", "secondary-btn")
        self.btn_snooze.setCursor(Qt.PointingHandCursor)
        self.btn_snooze.clicked.connect(self.snooze_reminder)
        al.addWidget(self.btn_snooze)

        self.btn_pause = QPushButton("Pause today")
        self.btn_pause.setProperty("class", "secondary-btn")
        self.btn_pause.setCursor(Qt.PointingHandCursor)
        self.btn_pause.clicked.connect(self.toggle_pause)
        al.addWidget(self.btn_pause)

        btn_test = QPushButton("Test")
        btn_test.setProperty("class", "ghost-btn")
        btn_test.setCursor(Qt.PointingHandCursor)
        btn_test.clicked.connect(self.test_reminder)
        al.addWidget(btn_test)

        layout.addWidget(actions_card)

        # Bottom split: Last 7 days + Today's log
        split = QHBoxLayout()
        split.setSpacing(16)

        chart_card = _make_card("card")
        cl = QVBoxLayout(chart_card)
        cl.setContentsMargins(20, 16, 20, 14)
        cl.setSpacing(10)
        chart_hdr = QHBoxLayout()
        ct = QLabel("Last 7 days")
        ct.setObjectName("card_title")
        chart_hdr.addWidget(ct)
        chart_hdr.addStretch()
        self.lbl_chart_goal = QLabel("Goal: 8 / day")
        self.lbl_chart_goal.setObjectName("metric_label")
        chart_hdr.addWidget(self.lbl_chart_goal)
        cl.addLayout(chart_hdr)
        self.dash_chart = HistoryBarChartWidget()
        cl.addWidget(self.dash_chart, 1)
        split.addWidget(chart_card, 3)

        log_card = _make_card("card")
        ll = QVBoxLayout(log_card)
        ll.setContentsMargins(20, 16, 20, 14)
        ll.setSpacing(8)
        lt = QLabel("Today's log")
        lt.setObjectName("card_title")
        ll.addWidget(lt)
        self.today_events_list = QListWidget()
        self.today_events_list.setObjectName("events_list")
        self.today_events_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.today_events_list.setMinimumHeight(178)
        ll.addWidget(self.today_events_list, 1)
        split.addWidget(log_card, 2)

        layout.addLayout(split)
        layout.addStretch()
        return scroll

    # ------------------------------------------------------------------
    # Tab 2: Schedule & Reminders
    # ------------------------------------------------------------------
    def _create_settings_tab(self) -> QWidget:
        scroll, layout = _make_scroll_page()

        t = QLabel("Schedule")
        t.setObjectName("page_title")
        sub = QLabel("Configure reminder cadence, hydration targets, quiet hours, and sounds.")
        sub.setObjectName("page_subtitle")
        layout.addWidget(t)
        layout.addWidget(sub)

        # Timing & Goals
        timing_card = _make_card("card")
        tg = QGridLayout(timing_card)
        tg.setContentsMargins(22, 18, 22, 18)
        tg.setHorizontalSpacing(18)
        tg.setVerticalSpacing(10)

        lbl_sec1 = QLabel("Timing and targets")
        lbl_sec1.setObjectName("card_title")
        tg.addWidget(lbl_sec1, 0, 0, 1, 2)

        l_int = QLabel("Reminder interval")
        l_int.setObjectName("field_label")
        self.spin_interval = self._make_spinbox(1, 240, " min")
        tg.addWidget(l_int, 1, 0)
        tg.addWidget(self.spin_interval, 2, 0)

        l_snz = QLabel("Snooze duration")
        l_snz.setObjectName("field_label")
        self.spin_snooze = self._make_spinbox(1, 60, " min")
        tg.addWidget(l_snz, 1, 1)
        tg.addWidget(self.spin_snooze, 2, 1)

        l_goal = QLabel("Daily goal")
        l_goal.setObjectName("field_label")
        self.spin_goal = self._make_spinbox(1, 50, " glasses")
        tg.addWidget(l_goal, 3, 0)
        tg.addWidget(self.spin_goal, 4, 0)

        l_auto = QLabel("Auto-snooze popup after")
        l_auto.setObjectName("field_label")
        self.spin_auto_snooze = self._make_spinbox(15, 600, " sec", step=15)
        tg.addWidget(l_auto, 3, 1)
        tg.addWidget(self.spin_auto_snooze, 4, 1)

        l_gml = QLabel("Glass volume")
        l_gml.setObjectName("field_label")
        self.spin_glass_ml = self._make_spinbox(50, 1000, " ml", step=25)
        tg.addWidget(l_gml, 5, 0)
        tg.addWidget(self.spin_glass_ml, 6, 0)

        l_bml = QLabel("Bottle volume")
        l_bml.setObjectName("field_label")
        self.spin_bottle_ml = self._make_spinbox(100, 2000, " ml", step=50)
        tg.addWidget(l_bml, 5, 1)
        tg.addWidget(self.spin_bottle_ml, 6, 1)

        layout.addWidget(timing_card)

        # Quiet hours
        qh_card = _make_card("card")
        ql = QVBoxLayout(qh_card)
        ql.setContentsMargins(22, 18, 22, 18)
        ql.setSpacing(12)

        q_title = QLabel("Quiet hours")
        q_title.setObjectName("card_title")
        ql.addWidget(q_title)

        self.chk_quiet = self._register_toggle("Pause reminders automatically during quiet hours")
        self.chk_quiet.stateChanged.connect(self.toggle_quiet_fields)
        ql.addLayout(self._make_toggle_row(
            "Enable quiet hours",
            "Pause reminders automatically overnight or during focus windows.",
            self.chk_quiet,
        ))

        self.qh_container = QWidget()
        qhr = QHBoxLayout(self.qh_container)
        qhr.setContentsMargins(0, 0, 0, 0)
        qhr.setSpacing(10)
        lbl_from = QLabel("From")
        lbl_from.setObjectName("field_label")
        qhr.addWidget(lbl_from)
        self.time_quiet_start = self._make_time_edit()
        self.time_quiet_start.timeChanged.connect(
            lambda tval: self.txt_quiet_start.setText(tval.toString("HH:mm"))
        )
        qhr.addWidget(self.time_quiet_start)

        lbl_to = QLabel("to")
        lbl_to.setObjectName("field_label")
        qhr.addWidget(lbl_to)
        self.time_quiet_end = self._make_time_edit()
        self.time_quiet_end.timeChanged.connect(
            lambda tval: self.txt_quiet_end.setText(tval.toString("HH:mm"))
        )
        qhr.addWidget(self.time_quiet_end)
        qhr.addStretch()

        self.txt_quiet_start = QLineEdit()
        self.txt_quiet_start.setVisible(False)
        self.txt_quiet_end = QLineEdit()
        self.txt_quiet_end.setVisible(False)

        ql.addWidget(self.qh_container)
        layout.addWidget(qh_card)

        # Notifications & Startup
        sys_card = _make_card("card")
        syl = QVBoxLayout(sys_card)
        syl.setContentsMargins(22, 18, 22, 18)
        syl.setSpacing(14)

        st_title = QLabel("Notifications and startup")
        st_title.setObjectName("card_title")
        syl.addWidget(st_title)

        self.chk_sound = self._register_toggle("Play sound when a reminder arrives")
        syl.addLayout(self._make_toggle_row(
            "Notification sound",
            "Play a subtle chime when a reminder fires.",
            self.chk_sound,
        ))

        snd_row = QHBoxLayout()
        snd_row.setSpacing(10)
        lbl_style = QLabel("Sound style")
        lbl_style.setObjectName("field_label")
        snd_row.addWidget(lbl_style)
        self.combo_sound = self._make_combobox()
        self.combo_sound.addItem("Water Droplet", "droplet")
        self.combo_sound.addItem("Crystalline Chime", "chime")
        self.combo_sound.addItem("Gentle Chord", "gentle")
        self.combo_sound.addItem("System Default", "system")
        snd_row.addWidget(self.combo_sound)
        btn_prev_snd = QPushButton("Preview")
        btn_prev_snd.setProperty("class", "secondary-btn")
        btn_prev_snd.setCursor(Qt.PointingHandCursor)
        btn_prev_snd.clicked.connect(self._preview_sound)
        snd_row.addWidget(btn_prev_snd)
        snd_row.addStretch()
        syl.addLayout(snd_row)

        syl.addWidget(_h_rule())

        self.chk_startup = self._register_toggle("Launch Water Buddy automatically when Windows starts")
        syl.addLayout(self._make_toggle_row(
            "Start with Windows",
            "Launch silently into the system tray on sign-in.",
            self.chk_startup,
        ))

        syl.addWidget(_h_rule())

        self.chk_bubble = self._register_toggle("Show speech-bubble popup alongside character reminder")
        syl.addLayout(self._make_toggle_row(
            "Speech-bubble popup",
            "Show quick action buttons beside the companion on reminders.",
            self.chk_bubble,
        ))

        layout.addWidget(sys_card)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()
        btn_test = QPushButton("Test reminder")
        btn_test.setProperty("class", "secondary-btn")
        btn_test.setCursor(Qt.PointingHandCursor)
        btn_test.clicked.connect(self.test_reminder)
        btn_row.addWidget(btn_test)

        btn_save = QPushButton("Save schedule settings")
        btn_save.setProperty("class", "primary-btn")
        btn_save.setCursor(Qt.PointingHandCursor)
        btn_save.clicked.connect(self.save_settings)
        btn_row.addWidget(btn_save)
        layout.addLayout(btn_row)

        layout.addStretch()
        return scroll

    def _make_toggle_row(self, title: str, description: str, toggle: ToggleSwitch) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(12)
        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        lbl_t = QLabel(title)
        lbl_t.setStyleSheet("font-size: 13px; font-weight: 500;")
        lbl_d = QLabel(description)
        lbl_d.setObjectName("muted_label")
        lbl_d.setWordWrap(True)
        text_col.addWidget(lbl_t)
        text_col.addWidget(lbl_d)
        row.addLayout(text_col, 1)
        row.addWidget(toggle, alignment=Qt.AlignVCenter)
        return row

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

        stage_card = _make_card("stage_card")
        sl = QVBoxLayout(stage_card)
        sl.setContentsMargins(20, 18, 20, 16)
        sl.setSpacing(12)

        stage_top = QHBoxLayout()
        self.studio_mascot = DripsyStageWidget(
            size=184,
            color=self.selected_color,
            accessory=self.selected_accessory,
            hydration_ratio=0.62,
            interactive_poke=True,
        )
        stage_top.addStretch()
        stage_top.addWidget(self.studio_mascot)
        stage_top.addStretch()
        sl.addLayout(stage_top)

        self.state_segmented = SegmentedControl()
        state_items = [
            ("idle", "Idle"),
            ("happy", "Happy"),
            ("drink", "Drink"),
            ("reminder", "Reminder"),
            ("sleepy", "Sleepy"),
            ("goal_reached", "Goal"),
            ("in", "Enter"),
            ("out", "Exit"),
        ]
        self._state_chips: list[QPushButton] = []
        for st_id, st_label in state_items:
            chip = self.state_segmented.add_item(st_label, st_id)
            self._state_chips.append(chip)
        self.state_segmented.currentIndexChanged.connect(
            lambda _idx: self._select_studio_state(self.state_segmented.current_data() or "idle")
        )
        seg_row = QHBoxLayout()
        seg_row.addStretch()
        seg_row.addWidget(self.state_segmented)
        seg_row.addStretch()
        sl.addLayout(seg_row)

        fill_row = QHBoxLayout()
        fill_row.setSpacing(12)
        fill_lbl = QLabel("Preview water fill")
        fill_lbl.setObjectName("field_label")
        fill_row.addWidget(fill_lbl)
        self.slider_preview_fill = QSlider(Qt.Horizontal)
        self.slider_preview_fill.setRange(10, 96)
        self.slider_preview_fill.setValue(62)
        self.slider_preview_fill.valueChanged.connect(
            lambda val: self.studio_mascot.set_appearance(hydration_ratio=val / 100.0)
        )
        fill_row.addWidget(self.slider_preview_fill, 1)
        sl.addLayout(fill_row)

        layout.addWidget(stage_card)

        cust_card = _make_card("card")
        cl = QVBoxLayout(cust_card)
        cl.setContentsMargins(22, 18, 22, 18)
        cl.setSpacing(16)

        row_top = QGridLayout()
        row_top.setHorizontalSpacing(18)
        row_top.setVerticalSpacing(8)

        ln = QLabel("Companion name")
        ln.setObjectName("field_label")
        self.txt_char_name = QLineEdit()
        self.txt_char_name.setMaxLength(24)
        row_top.addWidget(ln, 0, 0)
        row_top.addWidget(self.txt_char_name, 1, 0)

        lm = QLabel("Overlay display mode")
        lm.setObjectName("field_label")
        self.combo_mode = self._make_combobox()
        self.combo_mode.addItem("Slide-in on reminder only", "slide_in_overlay")
        self.combo_mode.addItem("Always-on-top desktop pet", "desktop_pet")
        row_top.addWidget(lm, 0, 1)
        row_top.addWidget(self.combo_mode, 1, 1)

        ls = QLabel("Graphics source")
        ls.setObjectName("field_label")
        self.combo_src = self._make_combobox()
        self.combo_src.addItem("Dripsy 2.0 (Procedural Vector Rig)", "default")
        self.combo_src.addItem("Custom AI Sprites / GIFs", "custom")
        self.combo_src.currentIndexChanged.connect(self.toggle_source_fields)
        row_top.addWidget(ls, 2, 0)
        row_top.addWidget(self.combo_src, 3, 0)

        la = QLabel("Accessory")
        la.setObjectName("field_label")
        self.combo_accessory = self._make_combobox()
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
        col_v.setSpacing(10)
        lp = QLabel("Color palette")
        lp.setObjectName("field_label")
        col_v.addWidget(lp)

        sw_row = QHBoxLayout()
        sw_row.setSpacing(8)
        for pname, pinfo in character.PALETTES.items():
            sw = ColorSwatchButton(pinfo["hex"], f"{pname} - {pinfo['desc']}")
            sw.clicked.connect(lambda _checked, hx=pinfo["hex"]: self._select_color(hx))
            sw_row.addWidget(sw)
            self._swatch_buttons.append(sw)

        btn_pick = QPushButton("Custom")
        btn_pick.setProperty("class", "secondary-btn")
        btn_pick.setCursor(Qt.PointingHandCursor)
        btn_pick.clicked.connect(self.pick_color)
        sw_row.addWidget(btn_pick)
        sw_row.addStretch()
        col_v.addLayout(sw_row)

        self.chk_water_fill = self._register_toggle("Show live internal hydration level inside mascot body")
        self.chk_water_fill.toggled.connect(
            lambda checked: self.studio_mascot.set_appearance(show_water_fill=checked)
        )
        col_v.addLayout(self._make_toggle_row(
            "Internal water fill",
            "Show today's hydration progress sloshing inside Dripsy's body.",
            self.chk_water_fill,
        ))
        cl.addWidget(self.color_container)

        # Custom sprites path + semantic status grid
        self.path_container = QWidget()
        pv = QVBoxLayout(self.path_container)
        pv.setContentsMargins(0, 0, 0, 0)
        pv.setSpacing(10)
        lcp = QLabel("Custom sprites directory")
        lcp.setObjectName("field_label")
        pv.addWidget(lcp)
        pr = QHBoxLayout()
        pr.setSpacing(0)
        self.txt_sprite_path = QLineEdit()
        self.txt_sprite_path.setProperty("class", "join-left")
        self.txt_sprite_path.textChanged.connect(lambda _t: self._refresh_sprite_checklist())
        pr.addWidget(self.txt_sprite_path, 1)
        btn_browse = QPushButton("Browse")
        btn_browse.setProperty("class", "join-right")
        btn_browse.setCursor(Qt.PointingHandCursor)
        btn_browse.clicked.connect(self.browse_sprite_folder)
        pr.addWidget(btn_browse)
        pv.addLayout(pr)

        self.lbl_sprite_checklist = QLabel("")
        self.lbl_sprite_checklist.setWordWrap(True)
        self.lbl_sprite_checklist.setObjectName("muted_label")
        pv.addWidget(self.lbl_sprite_checklist)

        states_grid = QGridLayout()
        states_grid.setHorizontalSpacing(14)
        states_grid.setVerticalSpacing(8)
        for idx, st_key in enumerate(CORE_STATES):
            row, col = divmod(idx, 3)
            item_row = QHBoxLayout()
            item_row.setSpacing(6)
            name_lbl = QLabel(st_key)
            name_lbl.setObjectName("mono_value")
            pill = self._register_pill("Default", "neutral")
            self._sprite_pills[st_key] = pill
            item_row.addWidget(name_lbl)
            item_row.addStretch()
            item_row.addWidget(pill)
            wrap = QWidget()
            wrap.setLayout(item_row)
            states_grid.addWidget(wrap, row, col)
        pv.addLayout(states_grid)
        cl.addWidget(self.path_container)

        # Scale & slide speed
        sc_row = QHBoxLayout()
        sc_row.setSpacing(18)
        sc_col = QVBoxLayout()
        lsc = QLabel("Overlay scale")
        lsc.setObjectName("field_label")
        self.lbl_scale_val = QLabel("100%")
        self.lbl_scale_val.setObjectName("mono_value")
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
        self.spin_speed = self._make_spinbox(5, 60, " px/step")
        sp_col.addWidget(lsp)
        sp_col.addWidget(self.spin_speed)
        sc_row.addLayout(sp_col, 1)
        cl.addLayout(sc_row)

        layout.addWidget(cust_card)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_export_gif = QPushButton("Export Dripsy GIFs")
        btn_export_gif.setProperty("class", "secondary-btn")
        btn_export_gif.setCursor(Qt.PointingHandCursor)
        btn_export_gif.clicked.connect(self._export_gifs)
        btn_row.addWidget(btn_export_gif)

        btn_reset_pos = QPushButton("Reset position")
        btn_reset_pos.setProperty("class", "secondary-btn")
        btn_reset_pos.setCursor(Qt.PointingHandCursor)
        btn_reset_pos.clicked.connect(self._reset_position)
        btn_row.addWidget(btn_reset_pos)
        btn_row.addStretch()

        btn_apply = QPushButton("Apply mascot settings")
        btn_apply.setProperty("class", "primary-btn")
        btn_apply.setCursor(Qt.PointingHandCursor)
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
        tc.setSpacing(2)
        t = QLabel("History")
        t.setObjectName("page_title")
        sub = QLabel("Track daily consistency, weekly averages, and goal completion.")
        sub.setObjectName("page_subtitle")
        tc.addWidget(t)
        tc.addWidget(sub)
        hdr.addLayout(tc)
        hdr.addStretch()

        self.range_segmented = SegmentedControl()
        self._range_btns: list[QPushButton] = []
        for days in (7, 14, 30):
            b = self.range_segmented.add_item(f"{days}D", days)
            self._range_btns.append(b)
        self.range_segmented.currentIndexChanged.connect(
            lambda _idx: self._set_history_range(int(self.range_segmented.current_data() or 7))
        )
        hdr.addWidget(self.range_segmented, alignment=Qt.AlignVCenter)
        layout.addLayout(hdr)

        # Single divided KPI strip (no 4 boxed tile cards!)
        strip = _make_card("card")
        strip_l = QHBoxLayout(strip)
        strip_l.setContentsMargins(0, 0, 0, 0)
        strip_l.setSpacing(0)

        self.tile_avg = self._build_strip_metric("7-day average", "0.0")
        self.tile_rate = self._build_strip_metric("30-day goal rate", "0%")
        self.tile_total = self._build_strip_metric("All-time glasses", "0")
        self.tile_best = self._build_strip_metric("Best streak", "0d")
        tiles = (self.tile_avg, self.tile_rate, self.tile_total, self.tile_best)
        for idx, (cell, _) in enumerate(tiles):
            strip_l.addWidget(cell, 1)
            if idx < len(tiles) - 1:
                strip_l.addWidget(_v_rule())
        layout.addWidget(strip)

        cc = _make_card("card")
        cl = QVBoxLayout(cc)
        cl.setContentsMargins(20, 18, 20, 16)
        cl.setSpacing(10)
        self.lbl_chart_heading = QLabel("7-day hydration trend")
        self.lbl_chart_heading.setObjectName("card_title")
        cl.addWidget(self.lbl_chart_heading)
        self.full_chart = HistoryBarChartWidget()
        self.full_chart.setMinimumHeight(260)
        cl.addWidget(self.full_chart)
        layout.addWidget(cc)

        ar = QHBoxLayout()
        ar.setSpacing(8)
        ar.addStretch()
        btn_reset = QPushButton("Reset today")
        btn_reset.setProperty("class", "danger-btn")
        btn_reset.setCursor(Qt.PointingHandCursor)
        btn_reset.clicked.connect(self._reset_today)
        ar.addWidget(btn_reset)
        btn_csv = QPushButton("Export CSV")
        btn_csv.setProperty("class", "primary-btn")
        btn_csv.setCursor(Qt.PointingHandCursor)
        btn_csv.clicked.connect(self._export_csv)
        ar.addWidget(btn_csv)
        layout.addLayout(ar)

        layout.addStretch()
        return scroll

    def _build_strip_metric(self, label: str, val: str) -> tuple[QWidget, QLabel]:
        cell = QWidget()
        vl = QVBoxLayout(cell)
        vl.setContentsMargins(20, 16, 20, 16)
        vl.setSpacing(4)
        ll = QLabel(label)
        ll.setObjectName("metric_label")
        lv = QLabel(val)
        lv.setObjectName("metric_value")
        lv.setFont(self._tabular_font(22, QFont.DemiBold))
        vl.addWidget(ll)
        vl.addWidget(lv)
        return cell, lv

    # ------------------------------------------------------------------
    # Tab 5: Diagnostics
    # ------------------------------------------------------------------
    def _create_diagnostics_tab(self) -> QWidget:
        scroll, layout = _make_scroll_page()

        hdr = QHBoxLayout()
        tc = QVBoxLayout()
        tc.setSpacing(2)
        t = QLabel("Diagnostics")
        t.setObjectName("page_title")
        sub = QLabel("Storage locations, active runtime backend, startup status, and event logs.")
        sub.setObjectName("page_subtitle")
        tc.addWidget(t)
        tc.addWidget(sub)
        hdr.addLayout(tc)
        hdr.addStretch()

        btn_refresh = QPushButton("Refresh")
        btn_refresh.setProperty("class", "primary-btn")
        btn_refresh.setCursor(Qt.PointingHandCursor)
        btn_refresh.clicked.connect(self.refresh_diagnostics)
        hdr.addWidget(btn_refresh, alignment=Qt.AlignVCenter)
        layout.addLayout(hdr)

        info_card = _make_card("card")
        il = QVBoxLayout(info_card)
        il.setContentsMargins(20, 14, 20, 14)
        il.setSpacing(10)

        self.lbl_config_path = self._add_kv_row(il, "Settings file")
        il.addWidget(_h_rule())
        self.lbl_stats_path = self._add_kv_row(il, "Stats file")
        il.addWidget(_h_rule())
        self.lbl_log_path = self._add_kv_row(il, "Log file")
        il.addWidget(_h_rule())

        startup_row = QHBoxLayout()
        startup_row.setSpacing(10)
        sk = QLabel("Startup")
        sk.setObjectName("field_label")
        sk.setFixedWidth(120)
        self.pill_startup = self._register_pill("Unknown", "neutral")
        self.lbl_startup_status = QLabel("-")
        self.lbl_startup_status.setObjectName("muted_label")
        self.lbl_startup_status.setWordWrap(True)
        startup_row.addWidget(sk)
        startup_row.addWidget(self.pill_startup)
        startup_row.addWidget(self.lbl_startup_status, 1)
        il.addLayout(startup_row)

        il.addWidget(_h_rule())

        self.lbl_runtime_info = self._add_kv_row(il, "Runtime")
        layout.addWidget(info_card)

        btn_bar = QHBoxLayout()
        btn_bar.setSpacing(8)
        btn_open_dir = QPushButton("Open data folder")
        btn_open_dir.setProperty("class", "secondary-btn")
        btn_open_dir.setCursor(Qt.PointingHandCursor)
        btn_open_dir.clicked.connect(lambda: _open_path_in_os(self.app.paths.config_dir))
        btn_bar.addWidget(btn_open_dir)

        btn_open_log = QPushButton("Open log file")
        btn_open_log.setProperty("class", "secondary-btn")
        btn_open_log.setCursor(Qt.PointingHandCursor)
        btn_open_log.clicked.connect(lambda: _open_path_in_os(self.app.paths.log_path))
        btn_bar.addWidget(btn_open_log)

        btn_copy = QPushButton("Copy diagnostics")
        btn_copy.setProperty("class", "secondary-btn")
        btn_copy.setCursor(Qt.PointingHandCursor)
        btn_copy.clicked.connect(self._copy_diagnostics)
        btn_bar.addWidget(btn_copy)
        btn_bar.addStretch()
        layout.addLayout(btn_bar)

        lbl_ev = QLabel("Session events and log tail")
        lbl_ev.setObjectName("card_title")
        layout.addWidget(lbl_ev)

        self.diagnostics_browser = QTextBrowser()
        self.diagnostics_browser.setObjectName("diagnostics_log")
        self.diagnostics_browser.setMinimumHeight(250)
        layout.addWidget(self.diagnostics_browser, 1)

        return scroll

    def _add_kv_row(self, parent_layout: QVBoxLayout, key_text: str) -> QLabel:
        row = QHBoxLayout()
        row.setSpacing(10)
        key_lbl = QLabel(key_text)
        key_lbl.setObjectName("field_label")
        key_lbl.setFixedWidth(120)
        val_lbl = QLabel("-")
        val_lbl.setObjectName("mono_value")
        val_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        val_lbl.setWordWrap(True)
        row.addWidget(key_lbl)
        row.addWidget(val_lbl, 1)
        parent_layout.addLayout(row)
        return val_lbl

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

        self._sync_mascot_previews()

        char_name = str(cfg.get("character_name", "Dripsy"))
        self.lbl_brand_sub.setText(f"v{__version__} / {char_name}")
        self.lbl_mascot_caption.setText(f"{char_name} / Click to wave")

        self.lbl_config_path.setText(str(self.app.paths.config_path))
        self.lbl_stats_path.setText(str(self.app.paths.stats_path))
        self.lbl_log_path.setText(str(self.app.paths.log_path))
        self._update_startup_status()
        backend = getattr(self.app, "ui_backend", "qt")
        self.lbl_runtime_info.setText(f"{backend.upper()}  |  Python {sys.version.split()[0]}")

        self.update_dashboard()
        self._refresh_history_tab()

    def _update_startup_status(self) -> None:
        status = self.app.startup_status
        state = getattr(status, "state", "unknown")
        tone_map = {
            "enabled": ("Enabled", "positive"),
            "disabled": ("Disabled", "neutral"),
            "unsupported": ("Unsupported", "warning"),
            "error": ("Error", "negative"),
        }
        pill_text, tone = tone_map.get(state, ("Unknown", "neutral"))
        self.pill_startup.set_status(pill_text, tone)
        self.lbl_startup_status.setText(str(status.message))

    def _sync_mascot_previews(self) -> None:
        goal = max(1, int(self.app.cfg.get("daily_goal_glasses", 8)))
        ratio = min(1.0, self._today_count() / float(goal))
        show_fill = bool(self.app.cfg.get("show_hydration_in_mascot", True))
        stages = [self.dash_mascot]
        if self.sidebar_mascot is not None:
            stages.append(self.sidebar_mascot)
        for stage in stages:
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
        self.lbl_chart_goal.setText(f"Goal: {goal} / day")
        self.btn_drink1.setText(f"+1 Glass ({glass_ml} ml)")
        self.btn_drink2.setText(f"+1 Bottle ({bottle_ml} ml)")
        self.btn_undo.setEnabled(today_count > 0)

        active_streak = self._active_streak(goal)
        best_streak = self._best_streak(goal)
        self.lbl_streak.setText(f"{active_streak} day{'s' if active_streak != 1 else ''}")
        self.lbl_best_streak.setText(f"{best_streak} day{'s' if best_streak != 1 else ''}")

        if hasattr(self.app.reminders, "get_pace_status"):
            pace_text, pace_kind = self.app.reminders.get_pace_status(dt.datetime.now(), today_count, goal)
            tone = {"done": "positive", "ahead": "positive", "track": "accent", "behind": "warning"}.get(pace_kind, "neutral")
            self.lbl_pace.set_status(pace_text, tone)

        paused = bool(getattr(self.app, "paused_today", False))
        self.btn_pause.setText("Resume" if paused else "Pause today")
        self.btn_pause.setProperty("paused", paused)
        self.btn_pause.style().unpolish(self.btn_pause)
        self.btn_pause.style().polish(self.btn_pause)

        in_quiet = bool(self.app._in_quiet_hours()) if hasattr(self.app, "_in_quiet_hours") else False
        self.btn_snooze.setEnabled(not paused and not in_quiet)

        self.dash_chart.set_data(self._history(7), goal)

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
                self.today_events_list.addItem(f"{ts}   +{amt} ({amt * glass_ml} ml)   {lbl}")

        self.dash_mascot.set_appearance(hydration_ratio=min(1.0, today_count / float(goal)))
        if self.sidebar_mascot is not None:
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
        self.state_segmented.set_current_data(state_id)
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
                f"Folder not found: {report.directory}. All states fall back to Dripsy 2.0."
            )
            for pill in self._sprite_pills.values():
                pill.set_status("Fallback", "warning")
            return

        self.lbl_sprite_checklist.setText("Sprite state status for selected directory:")
        for st in CORE_STATES:
            rep = report.states.get(st)
            pill = self._sprite_pills.get(st)
            if pill is None:
                continue
            if rep and not rep.fallback_used:
                suffix = f", {len(rep.invalid_files)} skipped" if rep.invalid_files else ""
                pill.set_status(f"{rep.frame_count} frame(s){suffix}", "positive")
            else:
                pill.set_status("Fallback", "neutral")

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
        self.range_segmented.set_current_data(days)
        self._refresh_history_tab()

    def _refresh_history_tab(self) -> None:
        goal = max(1, int(self.app.cfg.get("daily_goal_glasses", 8)))
        hist = self._history(self._history_days)
        self.lbl_chart_heading.setText(f"{self._history_days}-day hydration trend")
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
        self._update_startup_status()
        self.diagnostics_browser.clear()

        cfg_store = getattr(self.app, "config_store", None)
        if cfg_store and getattr(cfg_store, "last_recovery_message", None):
            msg = html.escape(str(cfg_store.last_recovery_message), quote=True)
            self.diagnostics_browser.append(
                f"<span style='color:{self.pal.warning};'>[RECOVERY]</span> {msg}"
            )

        events = self.app.diagnostics.recent_events()
        if not events:
            self.diagnostics_browser.append("No warnings or errors recorded in this session.")
        else:
            for ev in events:
                col = self.pal.danger if ev.level == "error" else self.pal.warning
                ts = html.escape(str(getattr(ev, "timestamp", "")), quote=True)
                prefix = f"{ts} " if ts else ""
                level = html.escape(str(ev.level).upper(), quote=True)
                message = html.escape(str(ev.message), quote=True)
                self.diagnostics_browser.append(
                    f"<span style='color:{col};'>{prefix}[{level}]</span> {message}"
                )

        if hasattr(self.app.diagnostics, "read_log_tail"):
            tail = self.app.diagnostics.read_log_tail(40)
            if tail:
                self.diagnostics_browser.append("")
                self.diagnostics_browser.append("--- Log File Tail ---")
                for line in tail:
                    self.diagnostics_browser.append(html.escape(line, quote=True))
        else:
            log_path = Path(self.app.paths.log_path)
            if log_path.exists():
                self.diagnostics_browser.append("")
                self.diagnostics_browser.append("--- Log File Tail ---")
                try:
                    lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-20:]
                    for line in lines:
                        self.diagnostics_browser.append(html.escape(line, quote=True))
                except OSError as exc:
                    self.diagnostics_browser.append(html.escape(f"Could not read log file: {exc}", quote=True))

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
        if self.sidebar_mascot is not None:
            self.sidebar_mascot.pause()
        self.close()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self._sync_native_window_chrome()

    def closeEvent(self, event: QCloseEvent) -> None:
        if not self._allow_close and getattr(self.app, "tray_available", False):
            event.ignore()
            self.hide()
            return
        self.timer.stop()
        self.dash_mascot.pause()
        self.studio_mascot.pause()
        if self.sidebar_mascot is not None:
            self.sidebar_mascot.pause()
        super().closeEvent(event)
