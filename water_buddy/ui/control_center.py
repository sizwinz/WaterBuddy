"""PySide6 Control Center dashboard, settings, customization, and diagnostics."""
from __future__ import annotations

import datetime as dt
import os
from pathlib import Path
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from water_buddy.services import data as datamod

if TYPE_CHECKING:
    from water_buddy.main import WaterBuddyApp


STYLE_SHEET = """
QMainWindow {
    background-color: #0F0F13;
}

QWidget#content_pane {
    background-color: #0F0F13;
}

/* Sidebar Frame */
QFrame#sidebar {
    background-color: #16161B;
    border-right: 1px solid #272730;
}

QListWidget#nav_list {
    background-color: transparent;
    border: none;
    outline: none;
}

QListWidget#nav_list::item {
    color: #9CA3AF;
    padding: 12px 16px;
    margin: 4px 12px;
    border-radius: 8px;
    font-weight: 500;
    font-size: 11pt;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
}

QListWidget#nav_list::item:hover {
    background-color: #272730;
    color: #E5E7EB;
}

QListWidget#nav_list::item:selected {
    background-color: #1E293B;
    color: #38BDF8;
    border-left: 3px solid #38BDF8;
}

/* Titles and Headers */
QLabel#title_label {
    font-size: 15pt;
    font-weight: bold;
    color: #38BDF8;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
}

QLabel#heading_label {
    font-size: 18pt;
    font-weight: bold;
    color: #F8FAFC;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
}

QLabel#section_heading {
    font-size: 13pt;
    font-weight: 600;
    color: #E2E8F0;
}

/* Card Styling */
QFrame.card {
    background-color: #1E1E24;
    border: 1px solid #334155;
    border-radius: 12px;
}

/* Progress Bar */
QProgressBar {
    border: 1px solid #334155;
    border-radius: 10px;
    background-color: #0F0F13;
    text-align: center;
    color: #ffffff;
    font-weight: bold;
    height: 20px;
}

QProgressBar::chunk {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284C7, stop:1 #38BDF8);
    border-radius: 9px;
}

/* Buttons */
QPushButton {
    border-radius: 6px;
    font-weight: 600;
    font-size: 10.5pt;
    padding: 9px 14px;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
}

QPushButton.primary-btn {
    background-color: #0284C7;
    color: #FFFFFF;
    border: none;
}

QPushButton.primary-btn:hover {
    background-color: #0EA5E9;
}

QPushButton.primary-btn:pressed {
    background-color: #0369A1;
}

QPushButton.secondary-btn {
    background-color: #1E293B;
    color: #F8FAFC;
    border: 1px solid #475569;
}

QPushButton.secondary-btn:hover {
    background-color: #334155;
    border-color: #64748B;
}

QPushButton.secondary-btn:pressed {
    background-color: #0F172A;
}

QPushButton.accent-btn {
    background-color: #F59E0B;
    color: #ffffff;
    border: none;
}

QPushButton.accent-btn:hover {
    background-color: #FBBF24;
}

QPushButton.accent-btn:pressed {
    background-color: #D97706;
}

/* Inputs and Forms */
QSpinBox, QLineEdit, QComboBox {
    background-color: #0F0F13;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 7px 10px;
    color: #F1F5F9;
    font-size: 10pt;
}

QSpinBox:focus, QLineEdit:focus, QComboBox:focus {
    border-color: #38BDF8;
}

/* Diagnostic Text Browser */
QTextBrowser {
    background-color: #0B0B0E;
    border: 1px solid #334155;
    border-radius: 8px;
    color: #94A3B8;
    font-family: 'Consolas', 'Courier New', monospace;
    font-size: 9.5pt;
}
"""


class ControlCenterWindow(QMainWindow):
    def __init__(self, app_instance: WaterBuddyApp):
        super().__init__()
        self.app = app_instance
        self.setWindowTitle("Water Buddy — Control Center")
        self.setMinimumSize(780, 560)
        self.resize(800, 600)
        self.setStyleSheet(STYLE_SHEET)

        self.setup_ui()
        self.load_data()

        # Update countdown timer periodically
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_countdown)
        self.timer.start(1000)

    def setup_ui(self) -> None:
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QHBoxLayout(main_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ---------------- Sidebar Navigation ----------------
        sidebar_frame = QFrame()
        sidebar_frame.setObjectName("sidebar")
        sidebar_layout = QVBoxLayout(sidebar_frame)
        sidebar_layout.setContentsMargins(0, 10, 0, 10)

        logo_label = QLabel("Water Buddy")
        logo_label.setObjectName("title_label")
        logo_label.setAlignment(Qt.AlignCenter)
        logo_label.setStyleSheet("padding: 20px 0px;")
        sidebar_layout.addWidget(logo_label)

        self.nav_list = QListWidget()
        self.nav_list.setObjectName("nav_list")
        self.nav_list.addItems(["Dashboard", "Settings", "Mascot", "Diagnostics"])
        self.nav_list.setCurrentRow(0)
        self.nav_list.currentRowChanged.connect(self.switch_tab)
        sidebar_layout.addWidget(self.nav_list)

        sidebar_layout.addStretch()
        main_layout.addWidget(sidebar_frame, stretch=1)

        # ---------------- Content Stack ----------------
        self.stack = QStackedWidget()
        self.stack.setObjectName("content_pane")
        
        # Build tabs
        self.stack.addWidget(self.create_dashboard_tab())
        self.stack.addWidget(self.create_settings_tab())
        self.stack.addWidget(self.create_mascot_tab())
        self.stack.addWidget(self.create_diagnostics_tab())

        main_layout.addWidget(self.stack, stretch=4)

    def switch_tab(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        if index == 3:  # Diagnostics Tab
            self.refresh_diagnostics()

    # ---------------- Tab 1: Dashboard ----------------
    def create_dashboard_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(20)

        title = QLabel("Overview")
        title.setObjectName("heading_label")
        layout.addWidget(title)

        # Progress Card
        prog_card = QFrame()
        prog_card.setProperty("class", "card")
        prog_layout = QVBoxLayout(prog_card)
        prog_layout.setSpacing(12)

        self.lbl_glasses = QLabel("0 / 8 Glasses")
        self.lbl_glasses.setStyleSheet("font-size: 15pt; font-weight: bold; color: #ffffff;")
        prog_layout.addWidget(self.lbl_glasses)

        self.prog_bar = QProgressBar()
        self.prog_bar.setRange(0, 100)
        self.prog_bar.setValue(0)
        prog_layout.addWidget(self.prog_bar)

        self.lbl_streak = QLabel("0 Day Streak!")
        self.lbl_streak.setStyleSheet("font-size: 11pt; color: #FF9800; font-weight: bold;")
        prog_layout.addWidget(self.lbl_streak)

        layout.addWidget(prog_card)

        # Status & Countdown Card
        status_card = QFrame()
        status_card.setProperty("class", "card")
        status_layout = QVBoxLayout(status_card)

        self.lbl_countdown = QLabel("⏱ Next Reminder in: Calculating...")
        self.lbl_countdown.setStyleSheet("font-size: 12pt; font-weight: bold; color: #E2E2E8;")
        status_layout.addWidget(self.lbl_countdown)

        layout.addWidget(status_card)

        # Quick Actions Card
        actions_card = QFrame()
        actions_card.setProperty("class", "card")
        act_layout = QVBoxLayout(actions_card)
        
        act_title = QLabel("Quick Actions")
        act_title.setProperty("class", "section_heading")
        act_layout.addWidget(act_title)

        btn_layout = QHBoxLayout()
        btn_drink1 = QPushButton("Drink 1 Glass")
        btn_drink1.setProperty("class", "primary-btn")
        btn_drink1.clicked.connect(lambda: self.log_drink(1))
        btn_layout.addWidget(btn_drink1)

        btn_drink2 = QPushButton("Drink 1 Bottle")
        btn_drink2.setProperty("class", "primary-btn")
        btn_drink2.clicked.connect(lambda: self.log_drink(2))
        btn_layout.addWidget(btn_drink2)

        self.btn_snooze = QPushButton("Snooze")
        self.btn_snooze.setProperty("class", "secondary-btn")
        self.btn_snooze.clicked.connect(self.snooze_reminder)
        btn_layout.addWidget(self.btn_snooze)

        self.btn_pause = QPushButton("Pause Today")
        self.btn_pause.setProperty("class", "secondary-btn")
        self.btn_pause.clicked.connect(self.toggle_pause)
        btn_layout.addWidget(self.btn_pause)

        act_layout.addLayout(btn_layout)
        layout.addWidget(actions_card)

        layout.addStretch()
        return widget

    # ---------------- Tab 2: Settings ----------------
    def create_settings_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        widget = QWidget()
        scroll.setWidget(widget)
        
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(16)

        title = QLabel("Application Settings")
        title.setObjectName("heading_label")
        layout.addWidget(title)

        # Form layout container
        form_card = QFrame()
        form_card.setProperty("class", "card")
        form_layout = QVBoxLayout(form_card)
        form_layout.setSpacing(14)

        # Interval SpinBox
        lbl_int = QLabel("Reminder Interval (minutes)")
        lbl_int.setStyleSheet("font-weight: bold; color: #E2E2E8;")
        form_layout.addWidget(lbl_int)
        self.spin_interval = QSpinBox()
        self.spin_interval.setRange(1, 240)
        form_layout.addWidget(self.spin_interval)

        # Snooze SpinBox
        lbl_snz = QLabel("Snooze Duration (minutes)")
        lbl_snz.setStyleSheet("font-weight: bold; color: #E2E2E8;")
        form_layout.addWidget(lbl_snz)
        self.spin_snooze = QSpinBox()
        self.spin_snooze.setRange(1, 60)
        form_layout.addWidget(self.spin_snooze)

        # Daily Goal SpinBox
        lbl_goal = QLabel("Daily Hydration Goal (glasses)")
        lbl_goal.setStyleSheet("font-weight: bold; color: #E2E2E8;")
        form_layout.addWidget(lbl_goal)
        self.spin_goal = QSpinBox()
        self.spin_goal.setRange(1, 50)
        form_layout.addWidget(self.spin_goal)

        # Checkboxes
        self.chk_sound = QCheckBox("Enable reminder notification sound")
        form_layout.addWidget(self.chk_sound)

        self.chk_startup = QCheckBox("Start Water Buddy when Windows boots")
        form_layout.addWidget(self.chk_startup)

        self.chk_quiet = QCheckBox("Enable quiet hours range")
        self.chk_quiet.stateChanged.connect(self.toggle_quiet_fields)
        form_layout.addWidget(self.chk_quiet)

        # Quiet Hours inputs
        self.qh_container = QWidget()
        qh_h_layout = QHBoxLayout(self.qh_container)
        qh_h_layout.setContentsMargins(0, 0, 0, 0)
        qh_h_layout.addWidget(QLabel("Quiet Hours:  From"))
        self.txt_quiet_start = QLineEdit()
        self.txt_quiet_start.setPlaceholderText("23:00")
        self.txt_quiet_start.setMaxLength(5)
        qh_h_layout.addWidget(self.txt_quiet_start)
        qh_h_layout.addWidget(QLabel("To"))
        self.txt_quiet_end = QLineEdit()
        self.txt_quiet_end.setPlaceholderText("07:00")
        self.txt_quiet_end.setMaxLength(5)
        qh_h_layout.addWidget(self.txt_quiet_end)
        form_layout.addWidget(self.qh_container)

        layout.addWidget(form_card)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_test = QPushButton("Test Reminder")
        btn_test.setProperty("class", "accent-btn")
        btn_test.clicked.connect(self.test_reminder)
        btn_layout.addWidget(btn_test)

        btn_save = QPushButton("Save Settings")
        btn_save.setProperty("class", "primary-btn")
        btn_save.clicked.connect(self.save_settings)
        btn_layout.addWidget(btn_save)

        layout.addLayout(btn_layout)
        layout.addStretch()

        return scroll

    # ---------------- Tab 3: Mascot Customization ----------------
    def create_mascot_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(16)

        title = QLabel("Companion Customization")
        title.setObjectName("heading_label")
        layout.addWidget(title)

        card = QFrame()
        card.setProperty("class", "card")
        card_layout = QVBoxLayout(card)
        card_layout.setSpacing(14)

        # Display Mode Toggle
        lbl_mode = QLabel("Mascot Overlay Display Mode")
        lbl_mode.setStyleSheet("font-weight: bold; color: #E2E2E8;")
        card_layout.addWidget(lbl_mode)
        self.combo_mode = QComboBox()
        self.combo_mode.addItem("Slide-in on reminder only", "slide_in_overlay")
        self.combo_mode.addItem("Always-on-top desktop pet", "desktop_pet")
        card_layout.addWidget(self.combo_mode)

        # Character Source
        lbl_src = QLabel("Mascot Graphics Source")
        lbl_src.setStyleSheet("font-weight: bold; color: #E2E2E8;")
        card_layout.addWidget(lbl_src)
        self.combo_src = QComboBox()
        self.combo_src.addItem("Default vector droplets (Dripsy)", "default")
        self.combo_src.addItem("Custom AI Sprites / Animations", "custom")
        self.combo_src.currentIndexChanged.connect(self.toggle_source_fields)
        card_layout.addWidget(self.combo_src)

        # Default Color Picker (procedural vector color)
        self.color_container = QWidget()
        col_layout = QHBoxLayout(self.color_container)
        col_layout.setContentsMargins(0, 0, 0, 0)
        col_layout.addWidget(QLabel("Mascot Vector Color:"))
        self.lbl_color_preview = QLabel()
        self.lbl_color_preview.setFixedSize(24, 24)
        col_layout.addWidget(self.lbl_color_preview)
        btn_pick_color = QPushButton("Choose Color...")
        btn_pick_color.setProperty("class", "secondary-btn")
        btn_pick_color.clicked.connect(self.pick_color)
        col_layout.addWidget(btn_pick_color)
        col_layout.addStretch()
        card_layout.addWidget(self.color_container)

        # Custom sprite path folder picker
        self.path_container = QWidget()
        path_layout = QVBoxLayout(self.path_container)
        path_layout.setContentsMargins(0, 0, 0, 0)
        path_layout.addWidget(QLabel("Custom Sprite Sheets Directory:"))
        
        path_h = QHBoxLayout()
        self.txt_sprite_path = QLineEdit()
        path_h.addWidget(self.txt_sprite_path)
        btn_browse = QPushButton("Browse...")
        btn_browse.setProperty("class", "secondary-btn")
        btn_browse.clicked.connect(self.browse_sprite_folder)
        path_h.addWidget(btn_browse)
        path_layout.addLayout(path_h)
        card_layout.addWidget(self.path_container)

        # Slide-in Speed SpinBox
        lbl_speed = QLabel("Slide-in Transition Speed (pixels/step)")
        lbl_speed.setStyleSheet("font-weight: bold; color: #E2E2E8;")
        card_layout.addWidget(lbl_speed)
        self.spin_speed = QSpinBox()
        self.spin_speed.setRange(5, 50)
        card_layout.addWidget(self.spin_speed)

        layout.addWidget(card)

        # Save Custom Settings button
        btn_save = QPushButton("Apply Mascot Settings")
        btn_save.setProperty("class", "primary-btn")
        btn_save.clicked.connect(self.save_settings)
        layout.addWidget(btn_save)

        layout.addStretch()
        return widget

    # ---------------- Tab 4: Diagnostics ----------------
    def create_diagnostics_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(16)

        title = QLabel("System Diagnostics")
        title.setObjectName("heading_label")
        layout.addWidget(title)

        # Info Box
        card = QFrame()
        card.setProperty("class", "card")
        card_layout = QVBoxLayout(card)
        card_layout.setSpacing(10)

        self.lbl_config_path = QLabel("Config path: ")
        self.lbl_config_path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        card_layout.addWidget(self.lbl_config_path)

        self.lbl_stats_path = QLabel("Stats path: ")
        self.lbl_stats_path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        card_layout.addWidget(self.lbl_stats_path)

        self.lbl_log_path = QLabel("Log path: ")
        self.lbl_log_path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        card_layout.addWidget(self.lbl_log_path)

        self.lbl_startup_status = QLabel("Startup status: ")
        card_layout.addWidget(self.lbl_startup_status)

        layout.addWidget(card)

        # Diagnostics log output
        lbl_logs = QLabel("Recent Event Logs")
        lbl_logs.setProperty("class", "section_heading")
        layout.addWidget(lbl_logs)

        self.diagnostics_browser = QTextBrowser()
        layout.addWidget(self.diagnostics_browser)

        # Actions
        btn_refresh = QPushButton("Refresh Logs")
        btn_refresh.setProperty("class", "secondary-btn")
        btn_refresh.clicked.connect(self.refresh_diagnostics)
        layout.addWidget(btn_refresh)

        return widget

    # ---------------- Data Binding and Logic ----------------
    def load_data(self) -> None:
        cfg = self.app.cfg

        # Load settings form
        self.spin_interval.setValue(cfg.get("interval_minutes", 45))
        self.spin_snooze.setValue(cfg.get("snooze_minutes", 10))
        self.spin_goal.setValue(cfg.get("daily_goal_glasses", 8))
        self.chk_sound.setChecked(cfg.get("sound_enabled", True))
        self.chk_startup.setChecked(cfg.get("start_with_windows", True))
        self.chk_quiet.setChecked(cfg.get("quiet_hours_enabled", True))
        self.txt_quiet_start.setText(cfg.get("quiet_hours_start", "23:00"))
        self.txt_quiet_end.setText(cfg.get("quiet_hours_end", "07:00"))
        self.toggle_quiet_fields()

        # Load mascot settings
        self.combo_mode.setCurrentIndex(
            self.combo_mode.findData(cfg.get("overlay_mode", "slide_in_overlay"))
        )
        self.combo_src.setCurrentIndex(
            self.combo_src.findData(cfg.get("character_source", "default"))
        )
        self.selected_color = cfg.get("character_color", "#5DC2E8")
        self.lbl_color_preview.setStyleSheet(f"background-color: {self.selected_color}; border-radius: 4px; border: 1px solid #3E3E56;")
        self.txt_sprite_path.setText(cfg.get("custom_sprites_path", "assets/custom"))
        self.spin_speed.setValue(cfg.get("slide_speed", 15))
        self.toggle_source_fields()

        # Load diagnostics paths
        self.lbl_config_path.setText(f"<b>Settings Location:</b> {self.app.paths.config_path}")
        self.lbl_stats_path.setText(f"<b>Stats History Location:</b> {self.app.paths.stats_path}")
        self.lbl_log_path.setText(f"<b>Application Log File:</b> {self.app.paths.log_path}")
        self.lbl_startup_status.setText(f"<b>Startup Registration:</b> {self.app.startup_status.message}")

        # Update dashboard values
        self.update_dashboard()

    def update_dashboard(self) -> None:
        today_count = datamod.get_today_count()
        goal = max(1, self.app.cfg.get("daily_goal_glasses", 8))
        
        self.lbl_glasses.setText(f"{today_count} / {goal} Glasses today")
        
        pct = min(100, int((today_count / goal) * 100))
        self.prog_bar.setValue(pct)

        streak = datamod.get_streak(goal)
        self.lbl_streak.setText(f"{streak} Day Streak!")

        # Update Pause Today Button Text
        if self.app.paused_today:
            self.btn_pause.setText("Resume Reminders")
            self.btn_pause.setStyleSheet("background-color: #4CAF50; color: white;")
        else:
            self.btn_pause.setText("Pause Today")
            self.btn_pause.setStyleSheet("")

        # Enable/Disable Snooze Button based on schedule
        self.btn_snooze.setEnabled(not self.app.paused_today and not self.app._in_quiet_hours())

    def update_countdown(self) -> None:
        self.lbl_countdown.setText("⏱ " + self.app.reminders.status_label(
            dt.datetime.now(),
            getattr(self.app, "_next_reminder_time", None),
            paused_today=self.app.paused_today,
        ))

    def log_drink(self, glasses: int) -> None:
        self.app.root.after(0, lambda: self.app.handle_drink(glasses))
        QTimer.singleShot(100, self.update_dashboard)

    def snooze_reminder(self) -> None:
        self.app.root.after(0, self.app.handle_snooze)
        QTimer.singleShot(100, self.update_dashboard)

    def toggle_pause(self) -> None:
        self.app.paused_today = not self.app.paused_today
        self.update_dashboard()
        self.app._update_tray_title()

    def toggle_quiet_fields(self) -> None:
        enabled = self.chk_quiet.isChecked()
        self.qh_container.setEnabled(enabled)

    def toggle_source_fields(self) -> None:
        custom_selected = (self.combo_src.currentData() == "custom")
        self.color_container.setVisible(not custom_selected)
        self.path_container.setVisible(custom_selected)

    def pick_color(self) -> None:
        color = QColorDialog.getColor(QColor(self.selected_color), self, "Select Mascot Color")
        if color.isValid():
            self.selected_color = color.name()
            self.lbl_color_preview.setStyleSheet(f"background-color: {self.selected_color}; border-radius: 4px; border: 1px solid #3E3E56;")

    def browse_sprite_folder(self) -> None:
        dir_path = QFileDialog.getExistingDirectory(self, "Select Custom Sprites Folder", self.txt_sprite_path.text())
        if dir_path:
            self.txt_sprite_path.setText(dir_path)

    def test_reminder(self) -> None:
        self.app.root.after(0, self.app.test_reminder)

    def save_settings(self) -> None:
        # Form Validation
        try:
            start_time = self.txt_quiet_start.text().strip()
            end_time = self.txt_quiet_end.text().strip()
            
            # Simple 24h format validation
            if self.chk_quiet.isChecked():
                dt.datetime.strptime(start_time, "%H:%M")
                dt.datetime.strptime(end_time, "%H:%M")
        except ValueError:
            QMessageBox.critical(self, "Validation Error", "Quiet hours must be in HH:MM (24-hour) format (e.g., 23:00).")
            return

        new_cfg = self.app.cfg.copy()
        new_cfg["interval_minutes"] = self.spin_interval.value()
        new_cfg["snooze_minutes"] = self.spin_snooze.value()
        new_cfg["daily_goal_glasses"] = self.spin_goal.value()
        new_cfg["sound_enabled"] = self.chk_sound.isChecked()
        new_cfg["start_with_windows"] = self.chk_startup.isChecked()
        new_cfg["quiet_hours_enabled"] = self.chk_quiet.isChecked()
        new_cfg["quiet_hours_start"] = start_time
        new_cfg["quiet_hours_end"] = end_time

        new_cfg["overlay_mode"] = self.combo_mode.currentData()
        new_cfg["character_source"] = self.combo_src.currentData()
        new_cfg["character_color"] = self.selected_color
        new_cfg["custom_sprites_path"] = self.txt_sprite_path.text().strip()
        new_cfg["slide_speed"] = self.spin_speed.value()

        # Update running app configurations
        self.app.root.after(0, lambda: self.app._apply_settings(new_cfg))
        
        QTimer.singleShot(150, lambda: {
            self.load_data(),
            QMessageBox.information(self, "Success", "Settings applied and saved successfully.")
        })

    def refresh_diagnostics(self) -> None:
        # Refresh startup status text
        self.lbl_startup_status.setText(f"<b>Startup Registration:</b> {self.app.startup_status.message}")

        self.diagnostics_browser.clear()
        events = self.app.diagnostics.recent_events()
        if not events:
            self.diagnostics_browser.append("No errors or diagnostic events logged in this session.\n")
        for ev in events:
            color = "#ff5555" if ev.level == "error" else "#ffaa00"
            self.diagnostics_browser.append(f"<span style='color: {color};'>[{ev.level.upper()}]</span> {ev.message}")

        # Try to read the tail of the log file
        log_path = Path(self.app.paths.log_path)
        if log_path.exists():
            self.diagnostics_browser.append("\n--- Log File Tail ---")
            try:
                with open(log_path, "r", encoding="utf-8") as f:
                    lines = f.readlines()
                for line in lines[-20:]:  # Last 20 lines
                    self.diagnostics_browser.append(line.strip())
            except OSError as e:
                self.diagnostics_browser.append(f"Could not read log file: {e}")
        else:
            self.diagnostics_browser.append(f"\nLog file does not exist yet at {log_path}")
