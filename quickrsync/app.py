"""Точка входа приложения QuickRsync."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from . import __version__
from .ui.icons import app_icon
from .ui.main_window import MainWindow
from .ui.theme import APP_ICON, CHECK_ICON, CHECK_ICON_DARK, ThemeManager


def _self_test(app: QApplication) -> int:
    """Проверить, что в автономной сборке доступны Qt, стили и ресурсы."""
    problems: list[str] = []

    for name, path in (
        ("иконка приложения", APP_ICON),
        ("светлая галочка", CHECK_ICON),
        ("тёмная галочка", CHECK_ICON_DARK),
    ):
        if not Path(path).is_file():
            problems.append(f"{name}: файл не найден ({path})")
            continue
        icon = QIcon(path)
        if icon.isNull():
            problems.append(f"{name}: QIcon не смог загрузить SVG")
        elif icon.pixmap(32, 32).isNull():
            problems.append(f"{name}: не удалось отрисовать SVG")

    with tempfile.TemporaryDirectory(prefix="quickrsync-selftest-") as settings_dir:
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(
            QSettings.Format.IniFormat,
            QSettings.Scope.UserScope,
            settings_dir,
        )
        theme_manager = ThemeManager(app)
        theme_manager.apply()
        window = MainWindow(theme_manager)
        if app.windowIcon().isNull() or window.windowIcon().isNull():
            problems.append("иконка окна не задана")
        if not app.styleSheet():
            problems.append("таблица стилей Qt пуста")
        if not window.command_edit.text().startswith("rsync -av"):
            problems.append("предпросмотр команды не сформирован")
        window.close()
        theme_manager.stop()

    if problems:
        print("QuickRsync self-test FAILED:", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        return 1

    print(f"QuickRsync {__version__} self-test: OK")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv if argv is None else argv)
    self_test = "--self-test" in args
    if self_test:
        args = [argument for argument in args if argument != "--self-test"]

    # Диалоги Qt используют ту же палитру и QSS, что и главное окно.
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs)
    app = QApplication(args)
    app.setApplicationName("quickrsync")
    app.setApplicationDisplayName("QuickRsync")
    app.setOrganizationName("QuickRsync")
    app.setApplicationVersion(__version__)
    app.setDesktopFileName(app.applicationName())
    app.setStyle("Fusion")
    app.setWindowIcon(app_icon())

    if self_test:
        return _self_test(app)

    theme_manager = ThemeManager(app)
    theme_manager.apply()
    window = MainWindow(theme_manager)
    window.show()
    return app.exec()
