"""Цветовые схемы, палитра и глобальная таблица стилей QuickRsync."""

from __future__ import annotations

import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from string import Template

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

from .system_theme import SystemTheme


def _assets_dir() -> Path:
    """Найти папку ресурсов и в исходниках, и внутри PyInstaller-сборки."""
    if getattr(sys, "frozen", False):
        bundled = Path(getattr(sys, "_MEIPASS", "")) / "quickrsync" / "assets"
        if bundled.is_dir():
            return bundled
    return Path(__file__).resolve().parent.parent / "assets"


ASSETS_DIR = _assets_dir()
CHECK_ICON = (ASSETS_DIR / "check.svg").as_posix()
CHECK_ICON_DARK = (ASSETS_DIR / "check-dark.svg").as_posix()
APP_ICON = (ASSETS_DIR / "quickrsync.svg").as_posix()

MONOSPACE_CANDIDATES = (
    "JetBrains Mono",
    "Fira Code",
    "Cascadia Code",
    "Source Code Pro",
    "Noto Sans Mono",
    "Ubuntu Mono",
    "DejaVu Sans Mono",
    "Liberation Mono",
)


@dataclass(frozen=True)
class Theme:
    dark: bool
    bg: str
    surface: str
    surface_alt: str
    field: str
    field_hover: str
    border: str
    border_strong: str
    text: str
    text_muted: str
    accent: str
    accent_hover: str
    accent_pressed: str
    accent_soft: str
    accent_border: str
    on_accent: str
    success: str
    success_soft: str
    success_border: str
    danger: str
    danger_soft: str
    danger_border: str
    warning: str
    warning_soft: str
    warning_border: str
    tooltip_bg: str
    tooltip_text: str
    console_bg: str
    console_text: str
    console_muted: str
    console_command: str
    console_error: str
    console_success: str


LIGHT = Theme(
    dark=False,
    bg="#f5f6f8",
    surface="#ffffff",
    surface_alt="#f8fafc",
    field="#f6f8fa",
    field_hover="#f1f4f8",
    border="#e1e6ed",
    border_strong="#c8d1dc",
    text="#1e2025",
    text_muted="#667085",
    accent="#386ab1",
    accent_hover="#305d9e",
    accent_pressed="#284f89",
    accent_soft="#e9f2fd",
    accent_border="#bbd8f7",
    on_accent="#ffffff",
    success="#1a7f4b",
    success_soft="#e7f6ee",
    success_border="#bfe8d3",
    danger="#d92d20",
    danger_soft="#fdecea",
    danger_border="#f6c7c2",
    warning="#b45309",
    warning_soft="#fff7e6",
    warning_border="#f1dca7",
    tooltip_bg="#1f2937",
    tooltip_text="#f9fafb",
    console_bg="#f8fafc",
    console_text="#252b36",
    console_muted="#596579",
    console_command="#305d9e",
    console_error="#aa3128",
    console_success="#1a7047",
)

DARK = Theme(
    dark=True,
    bg="#1e1f22",
    surface="#2b2d30",
    surface_alt="#25272b",
    field="#24262a",
    field_hover="#34373d",
    border="#3b3e45",
    border_strong="#555b66",
    text="#dfe1e5",
    text_muted="#a7aebb",
    accent="#86afee",
    accent_hover="#9abdf2",
    accent_pressed="#749de0",
    accent_soft="#2a3a50",
    accent_border="#435c80",
    on_accent="#162238",
    success="#57e389",
    success_soft="#10261a",
    success_border="#1e4d35",
    danger="#ff7b72",
    danger_soft="#2c1618",
    danger_border="#5b2629",
    warning="#f5c451",
    warning_soft="#2a2110",
    warning_border="#4d3b17",
    tooltip_bg="#e5e7eb",
    tooltip_text="#111827",
    console_bg="#191a1d",
    console_text="#d7dee8",
    console_muted="#9aa5b5",
    console_command="#8ab4f8",
    console_error="#ff8a80",
    console_success="#7ee2b8",
)


_QSS = Template(
    """
QMainWindow, QDialog {
    background: $bg;
}

QWidget {
    color: $text;
}

QLabel {
    background: transparent;
    color: $text;
}

QLabel:disabled {
    color: $text_muted;
}

QLabel[role="muted"] {
    color: $text_muted;
}

QLabel[role="hint"] {
    color: $text_muted;
    font-size: 9pt;
}

QLabel[role="warning"] {
    color: $warning;
    font-size: 9pt;
}

QLabel[role="danger"] {
    color: $danger;
    font-size: 9pt;
}

QLabel#appTitle {
    color: $text;
    font-size: 20pt;
    font-weight: 600;
}

QLabel#appSubtitle {
    color: $text_muted;
    font-size: 10pt;
}

QLabel#cardTitle {
    color: $text;
    font-size: 11pt;
    font-weight: 600;
}

QLabel#fieldTitle {
    color: $text;
    font-weight: 600;
}

QLabel#fieldSubtitle {
    color: $text_muted;
    font-size: 8.5pt;
}

QLabel#statusText {
    color: $text_muted;
    font-size: 12pt;
    font-weight: 600;
}

QLabel#statusDot {
    min-width: 9px;
    max-width: 9px;
    min-height: 9px;
    max-height: 9px;
    border-radius: 4px;
    background: $text_muted;
}

QLabel#chipText {
    color: $text_muted;
    font-size: 9pt;
}

QLabel#chipDot {
    min-width: 7px;
    max-width: 7px;
    min-height: 7px;
    max-height: 7px;
    border-radius: 3px;
    background: $success;
}

QFrame#card {
    background: $surface;
    border: 1px solid $border;
    border-radius: 12px;
}

QFrame#statusBadge {
    background: $surface_alt;
    border: 1px solid $border;
    border-radius: 10px;
}

QFrame#statusBadge[state="running"] {
    background: $accent_soft;
    border-color: $accent_border;
}

QFrame#statusBadge[state="success"] {
    background: $success_soft;
    border-color: $success_border;
}

QFrame#statusBadge[state="error"] {
    background: $danger_soft;
    border-color: $danger_border;
}

QFrame#statusBadge[state="stopped"] {
    background: $warning_soft;
    border-color: $warning_border;
}

QFrame#statusBadge[state="running"] QLabel#statusText {
    color: $accent;
}

QFrame#statusBadge[state="success"] QLabel#statusText {
    color: $success;
}

QFrame#statusBadge[state="error"] QLabel#statusText {
    color: $danger;
}

QFrame#statusBadge[state="stopped"] QLabel#statusText {
    color: $warning;
}

QFrame#statusBadge[state="running"] QLabel#statusDot {
    background: $accent;
}

QFrame#statusBadge[state="success"] QLabel#statusDot {
    background: $success;
}

QFrame#statusBadge[state="error"] QLabel#statusDot {
    background: $danger;
}

QFrame#statusBadge[state="stopped"] QLabel#statusDot {
    background: $warning;
}

QFrame#rsyncChip {
    background: $surface_alt;
    border: 1px solid $border;
    border-radius: 12px;
}

QFrame#rsyncChip[state="error"] {
    background: $danger_soft;
    border-color: $danger_border;
}

QFrame#rsyncChip[state="error"] QLabel#chipText {
    color: $danger;
}

QFrame#rsyncChip[state="error"] QLabel#chipDot {
    background: $danger;
}

QFrame#separator {
    background: $border;
    border: none;
    min-height: 1px;
    max-height: 1px;
}

QLineEdit {
    background: $field;
    color: $text;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 7px 11px;
    min-height: 22px;
    selection-background-color: $accent;
    selection-color: $on_accent;
    placeholder-text-color: $text_muted;
}

QLineEdit:hover {
    border-color: $border_strong;
    background: $field_hover;
}

QLineEdit:focus {
    border-color: $accent;
    background: $surface;
}

QLineEdit:disabled {
    color: $text_muted;
    background: $surface_alt;
    border-color: $border;
}

QLineEdit#commandPreview {
    background: $field;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 8px 11px;
}

QLineEdit#commandPreview[placeholderState="true"] {
    color: $text_muted;
}

QPushButton {
    background: $field;
    color: $text;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 7px 14px;
    min-height: 22px;
}

QPushButton:hover {
    background: $field_hover;
    border-color: $border_strong;
}

QPushButton:pressed {
    background: $surface_alt;
}

QPushButton:focus {
    border-color: $accent;
}

QPushButton:disabled {
    background: $surface_alt;
    color: $text_muted;
    border-color: $border;
}

QPushButton#primaryButton {
    background: $accent;
    color: $on_accent;
    border: 1px solid $accent;
    border-radius: 9px;
    padding: 9px 20px;
    min-height: 24px;
    font-weight: 600;
}

QPushButton#primaryButton:hover {
    background: $accent_hover;
    border-color: $accent_hover;
}

QPushButton#primaryButton:pressed {
    background: $accent_pressed;
    border-color: $accent_pressed;
}

QPushButton#primaryButton:focus {
    border-color: $on_accent;
}

QPushButton#primaryButton:disabled {
    background: $field;
    color: $text_muted;
    border-color: $border;
}

QPushButton#stopButton {
    background: transparent;
    color: $danger;
    border: 1px solid $danger_border;
    border-radius: 9px;
    padding: 9px 16px;
    min-height: 24px;
    font-weight: 600;
}

QPushButton#stopButton:hover {
    background: $danger_soft;
    border-color: $danger;
}

QPushButton#stopButton:pressed {
    background: $danger_soft;
}

QPushButton#stopButton:disabled {
    background: transparent;
    color: $text_muted;
    border-color: $border;
}

QToolButton {
    background: transparent;
    color: $text;
    border: 1px solid transparent;
    border-radius: 6px;
}

QToolButton:hover {
    background: $accent_soft;
    color: $accent;
}

QToolButton:focus {
    border-color: $accent;
}

QToolButton:disabled {
    color: $text_muted;
}

QToolButton#swapButton {
    background: $field;
    color: $text_muted;
    border: 1px solid $border;
    border-radius: 8px;
    font-size: 16pt;
    padding: 0;
}

QToolButton#swapButton:hover {
    background: $accent_soft;
    color: $accent;
    border-color: $accent;
}

QToolButton#swapButton:pressed {
    background: $field;
}

QToolButton#swapButton:disabled {
    background: $surface_alt;
    color: $border_strong;
    border-color: $border;
}

QCheckBox {
    color: $text;
    spacing: 9px;
}

QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border: 1px solid $border_strong;
    border-radius: 5px;
    background: $field;
}

QCheckBox::indicator:hover {
    border-color: $accent;
    background: $surface;
}

QCheckBox::indicator:checked {
    background: $accent;
    border-color: $accent;
    image: url("$check_icon");
}

QCheckBox::indicator:checked:hover {
    background: $accent_hover;
    border-color: $accent_hover;
}

QCheckBox:disabled {
    color: $text_muted;
}

QCheckBox::indicator:disabled {
    background: $surface_alt;
    border-color: $border;
}

QCheckBox::indicator:checked:disabled {
    background: $accent_pressed;
    border-color: $accent_pressed;
    image: url("$check_icon");
}

QPlainTextEdit#log {
    background: $console_bg;
    color: $console_text;
    border: 1px solid $border;
    border-radius: 9px;
    padding: 9px 10px;
    selection-background-color: $accent;
    selection-color: $on_accent;
    placeholder-text-color: $console_muted;
}

QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}

QScrollBar::handle:vertical {
    background: $border_strong;
    min-height: 28px;
    border-radius: 3px;
}

QScrollBar::handle:vertical:hover {
    background: $text_muted;
}

QScrollBar:horizontal {
    background: transparent;
    height: 10px;
    margin: 2px;
}

QScrollBar::handle:horizontal {
    background: $border_strong;
    min-width: 28px;
    border-radius: 3px;
}

QScrollBar::handle:horizontal:hover {
    background: $text_muted;
}

QScrollBar::add-line, QScrollBar::sub-line {
    width: 0;
    height: 0;
    border: none;
    background: none;
}

QScrollBar::add-page, QScrollBar::sub-page {
    background: transparent;
}

QSplitter::handle {
    background: transparent;
}

QSplitter::handle:hover {
    background: $accent_soft;
    border-radius: 3px;
}

QMenu {
    background: $surface;
    color: $text;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 4px;
}

QMenu::item {
    padding: 6px 18px 6px 28px;
    border-radius: 5px;
}

QMenu::item:selected {
    background: $accent_soft;
    color: $text;
}

QMenu::item:disabled {
    color: $text_muted;
}

QMenu::separator {
    height: 1px;
    background: $border;
    margin: 4px 6px;
}

QToolTip {
    background: $tooltip_bg;
    color: $tooltip_text;
    border: none;
    border-radius: 5px;
    padding: 5px 8px;
}

QListView, QTreeView, QTableView {
    background: $surface;
    color: $text;
    border: 1px solid $border;
    border-radius: 8px;
    alternate-background-color: $surface_alt;
    selection-background-color: $accent;
    selection-color: $on_accent;
}

QTableView {
    gridline-color: $border;
}

QHeaderView::section {
    background: $field;
    color: $text;
    border: none;
    border-bottom: 1px solid $border;
    padding: 6px 8px;
}

QComboBox {
    background: $field;
    color: $text;
}

QComboBox QAbstractItemView {
    background: $surface;
    color: $text;
    border: 1px solid $border;
    selection-background-color: $accent_soft;
    selection-color: $text;
}

QDialog#optionsDialog, QFileDialog, QMessageBox {
    background: $surface;
}

QMessageBox QLabel {
    color: $text;
}
"""
)


def build_stylesheet(theme: Theme) -> str:
    values = asdict(theme)
    values["check_icon"] = CHECK_ICON_DARK if theme.dark else CHECK_ICON
    return _QSS.substitute(values)


def build_palette(theme: Theme) -> QPalette:
    palette = QPalette()
    role = QPalette.ColorRole
    group = QPalette.ColorGroup

    palette.setColor(role.Window, QColor(theme.bg))
    palette.setColor(role.WindowText, QColor(theme.text))
    palette.setColor(role.Base, QColor(theme.surface))
    palette.setColor(role.AlternateBase, QColor(theme.surface_alt))
    palette.setColor(role.Text, QColor(theme.text))
    palette.setColor(role.Button, QColor(theme.field))
    palette.setColor(role.ButtonText, QColor(theme.text))
    palette.setColor(role.BrightText, QColor(theme.danger))
    palette.setColor(role.Light, QColor(theme.surface))
    palette.setColor(role.Midlight, QColor(theme.field_hover))
    palette.setColor(role.Mid, QColor(theme.border))
    palette.setColor(role.Dark, QColor(theme.border_strong))
    palette.setColor(role.Shadow, QColor(theme.bg))
    palette.setColor(role.Highlight, QColor(theme.accent))
    palette.setColor(role.HighlightedText, QColor(theme.on_accent))
    palette.setColor(role.ToolTipBase, QColor(theme.tooltip_bg))
    palette.setColor(role.ToolTipText, QColor(theme.tooltip_text))
    palette.setColor(role.PlaceholderText, QColor(theme.text_muted))
    palette.setColor(role.Link, QColor(theme.accent))
    palette.setColor(role.LinkVisited, QColor(theme.text_muted))
    if hasattr(role, "Accent"):
        palette.setColor(role.Accent, QColor(theme.accent))
    palette.setColor(group.Disabled, role.Text, QColor(theme.text_muted))
    palette.setColor(group.Disabled, role.ButtonText, QColor(theme.text_muted))
    palette.setColor(group.Disabled, role.WindowText, QColor(theme.text_muted))
    return palette


class ThemeManager(QObject):
    """Применяет палитру и QSS по текущей системной теме."""

    themeChanged = Signal(object)

    def __init__(self, app: QApplication, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._app = app
        self._theme: Theme | None = None
        self._system_theme = SystemTheme(app.styleHints(), self)
        self._system_theme.changed.connect(self.apply)
        app.aboutToQuit.connect(self.stop)

    def stop(self) -> None:
        self._system_theme.stop()

    @property
    def theme(self) -> Theme:
        if self._theme is None:
            self.apply()
        assert self._theme is not None
        return self._theme

    def apply(self) -> None:
        theme = DARK if self._system_theme.dark else LIGHT
        if self._theme is theme:
            return
        self._theme = theme
        self._app.setPalette(build_palette(theme))
        self._app.setStyleSheet(build_stylesheet(theme))
        self.themeChanged.emit(theme)

def monospace_font(point_size: float = 10.0, bold: bool = False) -> QFont:
    families = set(QFontDatabase.families())
    font: QFont | None = None
    for candidate in MONOSPACE_CANDIDATES:
        if candidate in families:
            font = QFont(candidate)
            break
    if font is None:
        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
    font.setStyleHint(QFont.StyleHint.Monospace)
    font.setFixedPitch(True)
    font.setPointSizeF(point_size)
    if bold:
        font.setWeight(QFont.Weight.DemiBold)
    return font
