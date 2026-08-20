from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication

THEME_SETTING_KEY = "appearance/dark"


def is_dark_theme(application: QApplication) -> bool:
    style_hints = application.styleHints()
    color_scheme = style_hints.colorScheme()
    if color_scheme is not Qt.ColorScheme.Unknown:
        return color_scheme is Qt.ColorScheme.Dark
    return application.palette().color(QPalette.ColorRole.Window).lightness() < 128


def theme_tokens(dark: bool) -> dict[str, str]:
    if dark:
        return {
            "root_start": "#081536",
            "root_end": "#160B2C",
            "root_border": "#435A80",
            "orb_primary": "#5672FF",
            "orb_secondary": "#FF4D8D",
            "orb_tertiary": "#22CEFF",
            "art_line": "#8298D8",
            "glass_highlight": "#FFFFFF",
            "glass_border": "rgba(231, 243, 255, 116)",
            "control_surface": "rgba(255, 255, 255, 24)",
            "control_border": "rgba(235, 245, 255, 62)",
            "surface": "rgba(21, 33, 64, 138)",
            "surface_hover": "rgba(45, 60, 96, 190)",
            "surface_tint": "rgba(75, 38, 102, 105)",
            "completed_surface": "rgba(19, 50, 61, 130)",
            "carried_surface": "rgba(59, 34, 92, 138)",
            "text": "#F7FAFF",
            "muted": "#B7C1D7",
            "subtle": "#7F8BA5",
            "border": "rgba(201, 222, 255, 68)",
            "accent": "#8495FF",
            "accent_alt": "#B887FF",
            "accent_soft": "rgba(111, 132, 255, 54)",
            "coral": "#FF91AB",
            "mint": "#55DEC5",
            "danger": "#FF7A86",
            "danger_soft": "rgba(255, 91, 119, 35)",
            "hero_start": "rgba(38, 54, 105, 150)",
            "hero_mid": "rgba(58, 38, 95, 128)",
            "hero_end": "rgba(74, 30, 72, 112)",
            "hero_text": "#F9FBFF",
            "hero_muted": "#C6CDE1",
            "hero_track": "#414A66",
            "scroll": "rgba(183, 201, 232, 66)",
        }
    return {
        "root_start": "#D9F2FF",
        "root_end": "#F7E2FF",
        "root_border": "#BDD6E8",
        "orb_primary": "#596EFF",
        "orb_secondary": "#FF4F91",
        "orb_tertiary": "#00BFEF",
        "art_line": "#7389C7",
        "glass_highlight": "#FFFFFF",
        "glass_border": "rgba(255, 255, 255, 240)",
        "control_surface": "rgba(255, 255, 255, 88)",
        "control_border": "rgba(255, 255, 255, 218)",
        "surface": "rgba(255, 255, 255, 104)",
        "surface_hover": "rgba(255, 255, 255, 194)",
        "surface_tint": "rgba(205, 220, 255, 72)",
        "completed_surface": "rgba(228, 251, 245, 122)",
        "carried_surface": "rgba(229, 216, 255, 112)",
        "text": "#17223A",
        "muted": "#60708A",
        "subtle": "#8D9AB0",
        "border": "rgba(103, 128, 169, 66)",
        "accent": "#5268F6",
        "accent_alt": "#986CF7",
        "accent_soft": "rgba(82, 104, 246, 40)",
        "coral": "#FF6F91",
        "mint": "#1DBA9C",
        "danger": "#D95463",
        "danger_soft": "rgba(217, 84, 99, 24)",
        "hero_start": "rgba(255, 255, 255, 136)",
        "hero_mid": "rgba(213, 222, 255, 112)",
        "hero_end": "rgba(255, 204, 228, 96)",
        "hero_text": "#17213E",
        "hero_muted": "#61708E",
        "hero_track": "#D9DDF4",
        "scroll": "rgba(99, 120, 158, 60)",
    }


def apply_theme(application: QApplication, dark: bool) -> None:
    application.setProperty("todayTodoDark", dark)
    application.setStyleSheet(build_stylesheet(dark))
    for widget in application.allWidgets():
        widget.update()


def apply_system_theme(application: QApplication) -> None:
    apply_theme(application, is_dark_theme(application))


def load_theme(application: QApplication, settings: QSettings) -> bool:
    dark = (
        settings.value(THEME_SETTING_KEY, type=bool)
        if settings.contains(THEME_SETTING_KEY)
        else is_dark_theme(application)
    )
    apply_theme(application, dark)
    return dark


def build_stylesheet(dark: bool) -> str:
    assets = Path(__file__).resolve().parent / "assets"
    check_icon = (assets / "check.svg").as_posix()
    color = theme_tokens(dark)

    return f"""
    * {{
        font-family: "Segoe UI Variable", "Microsoft YaHei UI", "Segoe UI", sans-serif;
        font-size: 13px;
        color: {color["text"]};
        outline: none;
    }}

    QWidget#windowSurface {{
        background: transparent;
    }}

    QFrame#rootCard {{
        background: transparent;
        border: none;
    }}

    QFrame#heroCard {{
        background: qlineargradient(
            x1: 0, y1: 0, x2: 1, y2: 1,
            stop: 0 {color["hero_start"]},
            stop: 0.56 {color["hero_mid"]},
            stop: 1 {color["hero_end"]}
        );
        border: 1px solid {color["glass_border"]};
        border-radius: 23px;
    }}

    QLabel#brandDot {{
        background-color: {color["coral"]};
        border-radius: 3px;
        min-width: 6px;
        max-width: 6px;
        min-height: 6px;
        max-height: 6px;
    }}

    QLabel#appTitle {{
        color: {color["hero_text"]};
        font-size: 17px;
        font-weight: 700;
    }}

    QLabel#heroContext {{
        color: {color["hero_muted"]};
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 1.4px;
    }}

    QLabel#dayNumber {{
        color: {color["hero_text"]};
        font-size: 36px;
        font-weight: 750;
    }}

    QLabel#yearWeekLabel {{
        color: {color["hero_muted"]};
        font-size: 11px;
        font-weight: 600;
    }}

    QLabel#progressLabel {{
        color: {color["hero_muted"]};
        font-size: 11px;
        font-weight: 650;
    }}

    QPushButton#windowButton,
    QPushButton#closeButton,
    QPushButton#navButton {{
        background-color: {color["control_surface"]};
        border: 1px solid {color["control_border"]};
        border-radius: 10px;
        color: {color["hero_muted"]};
    }}

    QPushButton#windowButton:hover,
    QPushButton#navButton:hover {{
        background-color: {color["accent_soft"]};
        color: {color["hero_text"]};
    }}

    QPushButton#windowButton:checked {{
        background-color: {color["accent_soft"]};
        color: {color["accent"]};
    }}

    QPushButton#closeButton:hover {{
        background-color: {color["danger_soft"]};
        color: {color["danger"]};
    }}

    QPushButton#windowButton:focus,
    QPushButton#closeButton:focus,
    QPushButton#navButton:focus {{
        border: 1px solid {color["accent"]};
    }}

    QPushButton#dateButton {{
        background: transparent;
        border: none;
        border-radius: 7px;
        color: {color["hero_text"]};
        font-size: 16px;
        font-weight: 700;
        padding: 0;
        text-align: left;
    }}

    QPushButton#dateButton:hover {{
        color: {color["accent"]};
    }}

    QProgressBar#heroProgress {{
        min-height: 6px;
        max-height: 6px;
        background-color: {color["hero_track"]};
        border: 1px solid {color["glass_border"]};
        border-radius: 3px;
    }}

    QProgressBar#heroProgress::chunk {{
        background: qlineargradient(
            x1: 0, y1: 0, x2: 1, y2: 0,
            stop: 0 {color["accent"]},
            stop: 0.7 {color["accent_alt"]},
            stop: 1 {color["coral"]}
        );
        border-radius: 3px;
    }}

    QFrame#addCard {{
        background: qlineargradient(
            x1: 0, y1: 0, x2: 1, y2: 0,
            stop: 0 {color["surface"]},
            stop: 1 {color["surface_tint"]}
        );
        border: 1px solid {color["glass_border"]};
        border-radius: 18px;
    }}

    QFrame#addCard[focused="true"] {{
        border: 1px solid {color["accent"]};
        background-color: {color["surface_hover"]};
    }}

    QLineEdit#addInput,
    QLineEdit#inlineEditor {{
        background: transparent;
        border: none;
        selection-background-color: {color["accent"]};
        padding: 2px;
    }}

    QLineEdit#addInput {{
        color: {color["text"]};
        font-size: 13px;
    }}

    QPushButton#addButton {{
        min-width: 32px;
        max-width: 32px;
        min-height: 32px;
        max-height: 32px;
        background: qlineargradient(
            x1: 0, y1: 0, x2: 1, y2: 1,
            stop: 0 {color["accent"]},
            stop: 1 {color["accent_alt"]}
        );
        color: white;
        border: none;
        border-radius: 16px;
    }}

    QPushButton#addButton:hover {{
        border: 1px solid {color["coral"]};
    }}

    QPushButton#addButton:focus {{
        border: 2px solid {color["text"]};
    }}

    QLabel#sectionTitle {{
        color: {color["text"]};
        font-size: 12px;
        font-weight: 750;
        letter-spacing: 0.5px;
    }}

    QLabel#sectionCount {{
        color: {color["subtle"]};
        font-size: 10px;
        font-weight: 650;
        letter-spacing: 0.8px;
    }}

    QScrollArea#taskScroll {{
        background: transparent;
        border: none;
    }}

    QScrollArea#taskScroll > QWidget > QWidget {{
        background: transparent;
    }}

    QScrollBar:vertical {{
        width: 6px;
        background: transparent;
        margin: 2px 0;
    }}

    QScrollBar::handle:vertical {{
        background-color: {color["scroll"]};
        min-height: 28px;
        border-radius: 3px;
    }}

    QScrollBar::add-line:vertical,
    QScrollBar::sub-line:vertical {{
        height: 0;
    }}

    QFrame#taskRow {{
        background: qlineargradient(
            x1: 0, y1: 0, x2: 1, y2: 1,
            stop: 0 {color["surface"]},
            stop: 1 {color["surface_tint"]}
        );
        border: 1px solid {color["glass_border"]};
        border-radius: 18px;
    }}

    QFrame#taskRow[taskState="completed"] {{
        background: {color["completed_surface"]};
    }}

    QFrame#taskRow[taskState="carried"] {{
        background: {color["carried_surface"]};
    }}

    QFrame#taskRow:hover {{
        background-color: {color["surface_hover"]};
        border-color: {color["accent"]};
    }}

    QFrame#taskAccent {{
        min-width: 3px;
        max-width: 3px;
        min-height: 28px;
        max-height: 28px;
        border-radius: 1px;
        background-color: {color["accent"]};
    }}

    QFrame#taskAccent[accent="coral"] {{
        background-color: {color["coral"]};
    }}

    QFrame#taskAccent[accent="mint"] {{
        background-color: {color["mint"]};
    }}

    QFrame#taskAccent[taskState="completed"] {{
        background-color: {color["mint"]};
    }}

    QLabel#taskIndex {{
        color: {color["subtle"]};
        font-family: "Segoe UI Variable", "Segoe UI", sans-serif;
        font-size: 9px;
        font-weight: 700;
    }}

    QCheckBox#taskCheck::indicator {{
        width: 19px;
        height: 19px;
        border: 1px solid {color["subtle"]};
        border-radius: 7px;
        background-color: transparent;
    }}

    QCheckBox#taskCheck::indicator:hover {{
        border-color: {color["accent"]};
    }}

    QCheckBox#taskCheck::indicator:checked {{
        border-color: {color["accent"]};
        background-color: {color["accent"]};
        image: url("{check_icon}");
    }}

    QCheckBox#taskCheck::indicator:disabled {{
        border-color: {color["border"]};
        background-color: {color["surface_hover"]};
    }}

    QWidget#taskTitle {{
        color: {color["text"]};
        font-weight: 500;
    }}

    QWidget#taskTitle[taskState="completed"] {{
        color: {color["subtle"]};
    }}

    QPushButton#taskDetailsButton {{
        color: {color["accent"]};
        background-color: {color["accent_soft"]};
        border: 1px solid {color["glass_border"]};
        border-radius: 12px;
        font-size: 10px;
        font-weight: 700;
        padding: 0;
    }}

    QPushButton#taskDetailsButton:hover {{
        color: white;
        background-color: {color["accent"]};
        border-color: {color["accent_alt"]};
    }}

    QPushButton#taskDetailsButton:focus {{
        border: 1px solid {color["accent"]};
    }}

    QLabel#statusBadge {{
        color: {color["accent_alt"]};
        background-color: {color["accent_soft"]};
        border-radius: 7px;
        padding: 2px 6px;
        font-size: 10px;
        font-weight: 700;
    }}

    QPushButton#rowDeleteButton {{
        background: transparent;
        border: none;
        border-radius: 8px;
        color: transparent;
    }}

    QFrame#taskRow:hover QPushButton#rowDeleteButton,
    QPushButton#rowDeleteButton:focus {{
        color: {color["muted"]};
    }}

    QPushButton#rowDeleteButton:hover {{
        background-color: {color["danger_soft"]};
        color: {color["danger"]};
    }}

    QLabel#emptyTitle {{
        color: {color["text"]};
        font-size: 14px;
        font-weight: 700;
    }}

    QLabel#emptyHint {{
        color: {color["subtle"]};
        font-size: 11px;
    }}

    QFrame#undoBar {{
        background-color: {color["text"]};
        border: none;
        border-radius: 11px;
    }}

    QFrame#undoBar QLabel {{
        color: {color["root_start"]};
        font-size: 11px;
    }}

    QFrame#undoBar QPushButton {{
        color: {color["coral"]};
        background: transparent;
        border: none;
        font-weight: 750;
        padding: 3px 5px;
    }}

    QMenu {{
        background-color: {color["surface"]};
        border: 1px solid {color["border"]};
        border-radius: 9px;
        padding: 5px;
    }}

    QMenu::item {{
        padding: 7px 28px 7px 10px;
        border-radius: 6px;
    }}

    QMenu::item:selected {{
        background-color: {color["accent_soft"]};
    }}
    """
