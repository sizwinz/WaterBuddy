"""Cohesive Dark and Light design tokens and QSS stylesheet builder for Water Buddy v2."""
from __future__ import annotations

from dataclasses import dataclass

from water_buddy.graphics.character import hex_to_rgb, normalize_hex_color


@dataclass(frozen=True)
class ThemePalette:
    mode: str
    bg: str
    sidebar_bg: str
    card_bg: str
    card_alt: str
    input_bg: str
    border: str
    border_strong: str
    text: str
    text_muted: str
    text_dim: str
    accent: str
    accent_hover: str
    accent_soft: str
    success: str
    warning: str
    danger: str


def _rgba_str(hex_color: str, alpha: float) -> str:
    r, g, b = hex_to_rgb(hex_color)
    return f"rgba({r}, {g}, {b}, {alpha:.2f})"


def _shift_hex(hex_color: str, factor: float) -> str:
    r, g, b = hex_to_rgb(hex_color)
    if factor >= 1.0:
        t = factor - 1.0
        r = int(round(r + (255 - r) * t))
        g = int(round(g + (255 - g) * t))
        b = int(round(b + (255 - b) * t))
    else:
        r = int(round(r * factor))
        g = int(round(g * factor))
        b = int(round(b * factor))
    r, g, b = max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b))
    return f"#{r:02X}{g:02X}{b:02X}"


def build_palette(mode: str = "dark", accent_hex: str = "#4CC3F7") -> ThemePalette:
    accent = normalize_hex_color(accent_hex, "#4CC3F7")
    if mode == "light":
        return ThemePalette(
            mode="light",
            bg="#F2F6FB",
            sidebar_bg="#FFFFFF",
            card_bg="#FFFFFF",
            card_alt="#F8FAFC",
            input_bg="#F1F5F9",
            border="#E2E8F0",
            border_strong="#CBD5E1",
            text="#0F172A",
            text_muted="#475569",
            text_dim="#64748B",
            accent=_shift_hex(accent, 0.82),
            accent_hover=_shift_hex(accent, 0.72),
            accent_soft=_rgba_str(accent, 0.14),
            success="#10B981",
            warning="#D97706",
            danger="#EF4444",
        )
    return ThemePalette(
        mode="dark",
        bg="#0B1020",
        sidebar_bg="#10172A",
        card_bg="#162036",
        card_alt="#1B2844",
        input_bg="#0F1629",
        border="#24324F",
        border_strong="#33476E",
        text="#F1F5F9",
        text_muted="#94A3B8",
        text_dim="#64748B",
        accent=accent,
        accent_hover=_shift_hex(accent, 1.18),
        accent_soft=_rgba_str(accent, 0.18),
        success="#34D399",
        warning="#FBBF24",
        danger="#F87171",
    )


def build_stylesheet(pal: ThemePalette) -> str:
    return f"""
QMainWindow, QDialog {{
    background-color: {pal.bg};
    color: {pal.text};
    font-family: "Segoe UI", "Inter", -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
}}

QWidget {{
    color: {pal.text};
    font-family: "Segoe UI", "Inter", -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
}}

QWidget#content_pane, QScrollArea, QScrollArea > QWidget > QWidget {{
    background-color: {pal.bg};
    border: none;
}}

QFrame#sidebar {{
    background-color: {pal.sidebar_bg};
    border-right: 1px solid {pal.border};
}}

QListWidget#nav_list {{
    background-color: transparent;
    border: none;
    outline: none;
    padding: 4px;
}}

QListWidget#nav_list::item {{
    color: {pal.text_muted};
    padding: 11px 14px;
    margin: 3px 8px;
    border-radius: 10px;
    font-weight: 600;
    font-size: 10pt;
}}

QListWidget#nav_list::item:hover {{
    background-color: {pal.card_alt};
    color: {pal.text};
}}

QListWidget#nav_list::item:selected {{
    background-color: {pal.accent_soft};
    color: {pal.accent};
}}

QLabel {{
    color: {pal.text};
    background-color: transparent;
}}

QLabel#brand_title {{
    font-size: 14pt;
    font-weight: 800;
    color: {pal.accent};
}}

QLabel#brand_sub {{
    font-size: 8.5pt;
    color: {pal.text_dim};
}}

QLabel#page_title {{
    font-size: 19pt;
    font-weight: 800;
    color: {pal.text};
}}

QLabel#page_subtitle {{
    font-size: 9.5pt;
    color: {pal.text_muted};
}}

QLabel#card_title {{
    font-size: 11pt;
    font-weight: 700;
    color: {pal.text};
}}

QLabel#muted_label {{
    color: {pal.text_muted};
    font-size: 9.5pt;
}}

QLabel#field_label {{
    color: {pal.text_muted};
    font-size: 9pt;
    font-weight: 600;
}}

QLabel#metric_value {{
    font-size: 17pt;
    font-weight: 800;
    color: {pal.text};
}}

QLabel#metric_label {{
    font-size: 8.5pt;
    font-weight: 600;
    color: {pal.text_dim};
}}

QLabel#status_pill {{
    background-color: {pal.accent_soft};
    color: {pal.accent};
    border: 1px solid {pal.border_strong};
    border-radius: 12px;
    padding: 5px 12px;
    font-size: 9pt;
    font-weight: 700;
}}

QLabel#toast_banner {{
    background-color: {pal.card_alt};
    color: {pal.success};
    border: 1px solid {pal.success};
    border-radius: 10px;
    padding: 8px 14px;
    font-weight: 600;
    font-size: 9.5pt;
}}

QLabel#error_banner {{
    background-color: {pal.card_alt};
    color: {pal.danger};
    border: 1px solid {pal.danger};
    border-radius: 10px;
    padding: 8px 14px;
    font-weight: 600;
    font-size: 9.5pt;
}}

QFrame[class="card"] {{
    background-color: {pal.card_bg};
    border: 1px solid {pal.border};
    border-radius: 14px;
}}

QFrame[class="stage_card"] {{
    background-color: {pal.card_alt};
    border: 1px solid {pal.border_strong};
    border-radius: 16px;
}}

QPushButton {{
    border-radius: 9px;
    font-weight: 600;
    font-size: 9.5pt;
    padding: 8px 14px;
    border: 1px solid transparent;
}}

QPushButton[class="primary-btn"] {{
    background-color: {pal.accent};
    color: #07131E;
    border: none;
    font-weight: 700;
}}

QPushButton[class="primary-btn"]:hover {{
    background-color: {pal.accent_hover};
}}

QPushButton[class="primary-btn"]:disabled {{
    background-color: {pal.border};
    color: {pal.text_dim};
}}

QPushButton[class="secondary-btn"] {{
    background-color: {pal.card_alt};
    color: {pal.text};
    border: 1px solid {pal.border_strong};
}}

QPushButton[class="secondary-btn"]:hover {{
    border-color: {pal.accent};
    color: {pal.accent};
}}

QPushButton[class="secondary-btn"]:disabled {{
    color: {pal.text_dim};
    border-color: {pal.border};
}}

QPushButton[class="ghost-btn"] {{
    background-color: transparent;
    color: {pal.text_muted};
    border: 1px solid transparent;
    padding: 6px 10px;
}}

QPushButton[class="ghost-btn"]:hover {{
    background-color: {pal.card_alt};
    color: {pal.text};
}}

QPushButton[class="chip-btn"] {{
    background-color: {pal.input_bg};
    color: {pal.text_muted};
    border: 1px solid {pal.border};
    border-radius: 14px;
    padding: 5px 12px;
    font-size: 8.8pt;
    font-weight: 600;
}}

QPushButton[class="chip-btn"]:hover {{
    border-color: {pal.accent};
    color: {pal.text};
}}

QPushButton[class="chip-btn"]:checked {{
    background-color: {pal.accent_soft};
    color: {pal.accent};
    border: 1px solid {pal.accent};
}}

QPushButton[class="danger-btn"] {{
    background-color: transparent;
    color: {pal.danger};
    border: 1px solid {pal.danger};
}}

QPushButton[class="danger-btn"]:hover {{
    background-color: {pal.danger};
    color: #FFFFFF;
}}

QSpinBox, QLineEdit, QComboBox, QTimeEdit {{
    background-color: {pal.input_bg};
    border: 1px solid {pal.border_strong};
    border-radius: 8px;
    padding: 7px 10px;
    color: {pal.text};
    font-size: 9.5pt;
    min-height: 20px;
}}

QSpinBox:focus, QLineEdit:focus, QComboBox:focus, QTimeEdit:focus {{
    border: 1.5px solid {pal.accent};
}}

QSpinBox::up-button, QSpinBox::down-button, QTimeEdit::up-button, QTimeEdit::down-button {{
    background-color: transparent;
    border: none;
    width: 18px;
}}

QComboBox::drop-down {{
    border: none;
    width: 24px;
}}

QComboBox QAbstractItemView {{
    background-color: {pal.card_bg};
    color: {pal.text};
    border: 1px solid {pal.border_strong};
    selection-background-color: {pal.accent_soft};
    selection-color: {pal.accent};
    outline: none;
}}

QCheckBox {{
    color: {pal.text};
    font-size: 9.5pt;
    spacing: 8px;
    background-color: transparent;
}}

QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border-radius: 5px;
    border: 1.5px solid {pal.border_strong};
    background-color: {pal.input_bg};
}}

QCheckBox::indicator:checked {{
    background-color: {pal.accent};
    border-color: {pal.accent};
}}

QSlider::groove:horizontal {{
    height: 6px;
    border-radius: 3px;
    background: {pal.border};
}}

QSlider::sub-page:horizontal {{
    height: 6px;
    border-radius: 3px;
    background: {pal.accent};
}}

QSlider::handle:horizontal {{
    width: 16px;
    height: 16px;
    margin: -5px 0;
    border-radius: 8px;
    background: {pal.accent};
    border: 2px solid {pal.card_bg};
}}

QProgressBar {{
    border: none;
    border-radius: 6px;
    background-color: {pal.input_bg};
    text-align: center;
    color: {pal.text};
    font-size: 8.5pt;
    font-weight: 700;
    height: 10px;
}}

QProgressBar::chunk {{
    background-color: {pal.accent};
    border-radius: 6px;
}}

QTextBrowser, QListWidget#events_list {{
    background-color: {pal.input_bg};
    border: 1px solid {pal.border};
    border-radius: 10px;
    color: {pal.text_muted};
    font-family: "Cascadia Code", "Consolas", "JetBrains Mono", monospace;
    font-size: 8.8pt;
    padding: 6px;
}}

QListWidget#events_list::item {{
    padding: 5px 8px;
    border-bottom: 1px solid {pal.border};
}}

QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px;
}}

QScrollBar::handle:vertical {{
    background: {pal.border_strong};
    border-radius: 4px;
    min-height: 24px;
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}

QMenu {{
    background-color: {pal.card_bg};
    color: {pal.text};
    border: 1px solid {pal.border_strong};
    border-radius: 10px;
    padding: 6px;
}}

QMenu::item {{
    padding: 7px 18px;
    border-radius: 6px;
    font-size: 9.5pt;
}}

QMenu::item:selected {{
    background-color: {pal.accent_soft};
    color: {pal.accent};
}}

QMenu::separator {{
    height: 1px;
    background-color: {pal.border};
    margin: 4px 8px;
}}

QToolTip {{
    background-color: {pal.card_alt};
    color: {pal.text};
    border: 1px solid {pal.border_strong};
    border-radius: 6px;
    padding: 5px 8px;
    font-size: 9pt;
}}
"""
