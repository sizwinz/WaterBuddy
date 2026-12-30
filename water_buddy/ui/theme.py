"""Neutral Dark and Light design tokens, font resolvers, and QSS builder for Water Buddy v2."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from water_buddy.graphics.character import hex_to_rgb, normalize_hex_color


UI_FONT_CANDIDATES = (
    "Segoe UI Variable Text",
    "Segoe UI Variable",
    "Inter",
    "Aptos",
    "Segoe UI",
)

MONO_FONT_CANDIDATES = (
    "Cascadia Mono",
    "Cascadia Code",
    "JetBrains Mono",
    "Consolas",
)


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
    primary_bg: str
    primary_hover: str
    primary_ink: str
    success: str
    success_soft: str
    warning: str
    warning_soft: str
    danger: str
    danger_soft: str
    ui_font: str
    mono_font: str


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


def _luminance(hex_color: str) -> float:
    def _lin(ch: int) -> float:
        s = ch / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = hex_to_rgb(hex_color)
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def _contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    l1, l2 = _luminance(fg_hex), _luminance(bg_hex)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def _ensure_accent_contrast(accent_hex: str, bg_hex: str, min_ratio: float = 4.2) -> str:
    candidate = accent_hex
    is_light_bg = _luminance(bg_hex) > 0.5
    for _ in range(12):
        if _contrast_ratio(candidate, bg_hex) >= min_ratio:
            return candidate
        candidate = _shift_hex(candidate, 0.86 if is_light_bg else 1.12)
    return candidate


def _pick_installed_family(candidates: tuple[str, ...], fallback: str) -> str:
    try:
        from PySide6.QtGui import QFontDatabase
        from PySide6.QtWidgets import QApplication

        if QApplication.instance() is None:
            return fallback
        installed = {name.lower(): name for name in QFontDatabase.families()}
        for candidate in candidates:
            match = installed.get(candidate.lower())
            if match:
                return match
    except Exception:
        pass
    return fallback


def resolve_ui_font() -> str:
    return _pick_installed_family(UI_FONT_CANDIDATES, "Segoe UI")


def resolve_mono_font() -> str:
    return _pick_installed_family(MONO_FONT_CANDIDATES, "Consolas")


def apply_tabular_figures(font: Any) -> Any:
    """Enable OpenType tabular numerals on Qt 6.7+ without crashing older PySide6."""
    try:
        from PySide6.QtGui import QFont

        if hasattr(font, "setFeature") and hasattr(QFont, "Tag"):
            font.setFeature(QFont.Tag("tnum"), 1)
    except Exception:
        pass
    return font


def build_palette(mode: str = "dark", accent_hex: str = "#4CC3F7") -> ThemePalette:
    raw_accent = normalize_hex_color(accent_hex, "#4CC3F7")
    ui_font = resolve_ui_font()
    mono_font = resolve_mono_font()

    if mode == "light":
        accent = _ensure_accent_contrast(raw_accent, "#FFFFFF", min_ratio=3.8)
        return ThemePalette(
            mode="light",
            bg="#F6F6F7",
            sidebar_bg="#FFFFFF",
            card_bg="#FFFFFF",
            card_alt="#F0F0F2",
            input_bg="#FAFAFB",
            border="#E4E4E7",
            border_strong="#D0D0D6",
            text="#111113",
            text_muted="#52525B",
            text_dim="#6B6B74",
            accent=accent,
            accent_hover=_shift_hex(accent, 0.86),
            accent_soft=_rgba_str(accent, 0.12),
            primary_bg="#18181B",
            primary_hover="#2A2A2F",
            primary_ink="#FFFFFF",
            success="#1F7A4D",
            success_soft="#E7F7EE",
            warning="#9A5B0A",
            warning_soft="#FDF3E1",
            danger="#C42B34",
            danger_soft="#FDECEC",
            ui_font=ui_font,
            mono_font=mono_font,
        )

    accent = _ensure_accent_contrast(raw_accent, "#141416", min_ratio=4.6)
    return ThemePalette(
        mode="dark",
        bg="#0C0C0D",
        sidebar_bg="#0C0C0D",
        card_bg="#141416",
        card_alt="#1D1D20",
        input_bg="#09090A",
        border="#232327",
        border_strong="#34343B",
        text="#F4F4F5",
        text_muted="#A8A8AE",
        text_dim="#8B8B92",
        accent=accent,
        accent_hover=_shift_hex(accent, 1.14),
        accent_soft=_rgba_str(accent, 0.15),
        primary_bg="#F4F4F5",
        primary_hover="#E4E4E7",
        primary_ink="#0C0C0D",
        success="#3FC07A",
        success_soft="#12261B",
        warning="#E5A93C",
        warning_soft="#282012",
        danger="#E86B6B",
        danger_soft="#2A1517",
        ui_font=ui_font,
        mono_font=mono_font,
    )


def build_stylesheet(pal: ThemePalette) -> str:
    return f"""
QMainWindow, QDialog {{
    background-color: {pal.bg};
    color: {pal.text};
    font-family: "{pal.ui_font}";
    font-size: 13px;
}}

QWidget {{
    color: {pal.text};
    font-family: "{pal.ui_font}";
}}

QWidget#content_pane, QScrollArea, QScrollArea > QWidget > QWidget {{
    background-color: {pal.bg};
    border: none;
}}

QFrame#sidebar {{
    background-color: {pal.sidebar_bg};
    border-right: 1px solid {pal.border};
}}

QFrame#h_rule {{
    background-color: {pal.border};
    border: none;
    min-height: 1px;
    max-height: 1px;
}}

QFrame#v_rule {{
    background-color: {pal.border};
    border: none;
    min-width: 1px;
    max-width: 1px;
}}

QLabel {{
    color: {pal.text};
    background-color: transparent;
}}

QLabel#brand_title {{
    font-size: 14px;
    font-weight: 700;
    color: {pal.text};
}}

QLabel#brand_sub {{
    font-size: 11px;
    color: {pal.text_dim};
}}

QLabel#page_title {{
    font-size: 22px;
    font-weight: 600;
    color: {pal.text};
}}

QLabel#page_subtitle {{
    font-size: 13px;
    color: {pal.text_muted};
}}

QLabel#card_title {{
    font-size: 14px;
    font-weight: 600;
    color: {pal.text};
}}

QLabel#muted_label {{
    color: {pal.text_muted};
    font-size: 12px;
}}

QLabel#field_label {{
    color: {pal.text_muted};
    font-size: 12px;
    font-weight: 500;
}}

QLabel#metric_value {{
    font-size: 22px;
    font-weight: 600;
    color: {pal.text};
}}

QLabel#metric_lead {{
    font-size: 28px;
    font-weight: 600;
    color: {pal.text};
}}

QLabel#metric_label {{
    font-size: 12px;
    font-weight: 400;
    color: {pal.text_dim};
}}

QLabel#mono_value {{
    font-family: "{pal.mono_font}";
    font-size: 12px;
    color: {pal.text_muted};
}}

QLabel#status_pill {{
    background-color: {pal.card_alt};
    color: {pal.text};
    border: 1px solid {pal.border_strong};
    border-radius: 6px;
    padding: 5px 10px;
    font-size: 12px;
    font-weight: 500;
}}

QLabel#toast_banner {{
    background-color: {pal.success_soft};
    color: {pal.success};
    border: 1px solid {pal.border_strong};
    border-radius: 6px;
    padding: 8px 12px;
    font-weight: 500;
    font-size: 12px;
}}

QLabel#error_banner {{
    background-color: {pal.danger_soft};
    color: {pal.danger};
    border: 1px solid {pal.danger};
    border-radius: 6px;
    padding: 8px 12px;
    font-weight: 500;
    font-size: 12px;
}}

QFrame[class="card"] {{
    background-color: {pal.card_bg};
    border: 1px solid {pal.border};
    border-radius: 8px;
}}

QFrame[class="stage_card"] {{
    background-color: {pal.input_bg};
    border: 1px solid {pal.border};
    border-radius: 8px;
}}

QFrame#segmented_track {{
    background-color: {pal.input_bg};
    border: 1px solid {pal.border};
    border-radius: 6px;
}}

QPushButton {{
    border-radius: 6px;
    font-weight: 500;
    font-size: 13px;
    padding: 6px 14px;
    min-height: 20px;
    border: 1px solid transparent;
}}

QPushButton[role="nav"] {{
    background-color: transparent;
    color: {pal.text_muted};
    border: none;
    border-radius: 6px;
    font-size: 13px;
    font-weight: 500;
    text-align: left;
    padding: 7px 10px 7px 34px;
    min-height: 20px;
}}

QPushButton[role="nav"]:hover {{
    background-color: {pal.card_alt};
    color: {pal.text};
}}

QPushButton[role="nav"]:checked {{
    background-color: {pal.card_alt};
    color: {pal.text};
    font-weight: 600;
}}

QPushButton[seg-btn="true"] {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 4px;
    color: {pal.text_muted};
    font-size: 12px;
    font-weight: 500;
    padding: 4px 10px;
    min-height: 20px;
}}

QPushButton[seg-btn="true"]:hover {{
    color: {pal.text};
}}

QPushButton[seg-btn="true"]:checked {{
    background-color: {pal.card_bg};
    color: {pal.text};
    border: 1px solid {pal.border_strong};
    font-weight: 600;
}}

QPushButton[class="primary-btn"] {{
    background-color: {pal.primary_bg};
    color: {pal.primary_ink};
    border: none;
    font-weight: 600;
}}

QPushButton[class="primary-btn"]:hover {{
    background-color: {pal.primary_hover};
}}

QPushButton[class="primary-btn"]:disabled {{
    background-color: {pal.card_alt};
    color: {pal.text_dim};
}}

QPushButton[class="secondary-btn"] {{
    background-color: {pal.card_bg};
    color: {pal.text};
    border: 1px solid {pal.border_strong};
}}

QPushButton[class="secondary-btn"]:hover {{
    background-color: {pal.card_alt};
}}

QPushButton[class="secondary-btn"]:disabled {{
    background-color: {pal.bg};
    color: {pal.text_dim};
    border-color: {pal.border};
}}

QPushButton[class="secondary-btn"][paused="true"] {{
    background-color: {pal.success_soft};
    color: {pal.success};
    border-color: {pal.success};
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

QPushButton[class="danger-btn"] {{
    background-color: transparent;
    color: {pal.danger};
    border: 1px solid {pal.danger};
}}

QPushButton[class="danger-btn"]:hover {{
    background-color: {pal.danger_soft};
}}

QPushButton[class="join-right"] {{
    background-color: {pal.card_alt};
    color: {pal.text};
    border: 1px solid {pal.border_strong};
    border-left: none;
    border-top-left-radius: 0px;
    border-bottom-left-radius: 0px;
    border-top-right-radius: 6px;
    border-bottom-right-radius: 6px;
    padding: 6px 12px;
    font-size: 12px;
}}

QPushButton[class="join-right"]:hover {{
    background-color: {pal.border};
}}

QSpinBox, QLineEdit, QComboBox, QTimeEdit {{
    background-color: {pal.input_bg};
    border: 1px solid {pal.border_strong};
    border-radius: 6px;
    padding: 6px 10px;
    color: {pal.text};
    font-size: 13px;
    min-height: 20px;
    selection-background-color: {pal.accent_soft};
    selection-color: {pal.text};
}}

QLineEdit[class="join-left"] {{
    border-top-right-radius: 0px;
    border-bottom-right-radius: 0px;
}}

QSpinBox, QTimeEdit {{
    padding-right: 24px;
}}

QComboBox {{
    padding-right: 26px;
}}

QSpinBox:focus, QLineEdit:focus, QComboBox:focus, QTimeEdit:focus {{
    border: 1px solid {pal.accent};
}}

QSpinBox:disabled, QLineEdit:disabled, QComboBox:disabled, QTimeEdit:disabled {{
    background-color: {pal.bg};
    border-color: {pal.border};
    color: {pal.text_dim};
}}

QSpinBox::up-button, QSpinBox::down-button,
QTimeEdit::up-button, QTimeEdit::down-button {{
    background-color: transparent;
    border: none;
    width: 20px;
}}

QSpinBox::up-button:hover, QSpinBox::down-button:hover,
QTimeEdit::up-button:hover, QTimeEdit::down-button:hover {{
    background-color: {pal.card_alt};
}}

QSpinBox::up-arrow, QSpinBox::down-arrow,
QTimeEdit::up-arrow, QTimeEdit::down-arrow,
QComboBox::down-arrow {{
    image: none;
    width: 0px;
    height: 0px;
}}

QComboBox::drop-down {{
    border: none;
    width: 24px;
    background-color: transparent;
}}

QComboBox QAbstractItemView {{
    background-color: {pal.card_bg};
    color: {pal.text};
    border: 1px solid {pal.border_strong};
    border-radius: 6px;
    padding: 4px;
    selection-background-color: {pal.card_alt};
    selection-color: {pal.text};
    outline: none;
}}

QSlider::groove:horizontal {{
    height: 4px;
    border-radius: 2px;
    background: {pal.border_strong};
}}

QSlider::sub-page:horizontal {{
    height: 4px;
    border-radius: 2px;
    background: {pal.accent};
}}

QSlider::handle:horizontal {{
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
    background: {pal.text};
    border: 1px solid {pal.border_strong};
}}

QProgressBar {{
    border: none;
    border-radius: 3px;
    background-color: {pal.card_alt};
    text-align: center;
    color: {pal.text};
    font-size: 11px;
    height: 6px;
}}

QProgressBar::chunk {{
    background-color: {pal.accent};
    border-radius: 3px;
}}

QTextBrowser#diagnostics_log {{
    background-color: {pal.input_bg};
    border: 1px solid {pal.border};
    border-radius: 6px;
    color: {pal.text_muted};
    font-family: "{pal.mono_font}";
    font-size: 12px;
    padding: 8px;
    selection-background-color: {pal.accent_soft};
    selection-color: {pal.text};
}}

QListWidget#events_list {{
    background-color: transparent;
    border: none;
    outline: none;
    color: {pal.text};
    font-family: "{pal.ui_font}";
    font-size: 13px;
}}

QListWidget#events_list::item {{
    padding: 7px 2px;
    border-bottom: 1px solid {pal.border};
}}

QListWidget#events_list::item:selected {{
    background-color: transparent;
    color: {pal.text};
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

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: none;
    height: 0px;
}}

QMenu {{
    background-color: {pal.card_bg};
    color: {pal.text};
    border: 1px solid {pal.border_strong};
    border-radius: 8px;
    padding: 5px;
}}

QMenu::item {{
    padding: 6px 14px;
    border-radius: 4px;
    font-size: 13px;
}}

QMenu::item:selected {{
    background-color: {pal.card_alt};
    color: {pal.text};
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
    border-radius: 4px;
    padding: 4px 8px;
    font-size: 12px;
}}
"""
