"""Главное окно QuickRsync."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings, QSize, QStandardPaths, Qt, QTimer
from PySide6.QtGui import (
    QCloseEvent,
    QFont,
    QGuiApplication,
    QKeySequence,
    QShortcut,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..core.command import (
    SyncOptions,
    build_command,
    describe_exit_code,
    expand_user,
    find_rsync,
    get_rsync_version,
    validate_paths,
)
from ..core.runner import RsyncRunner
from .icons import app_icon, themed_icon
from .theme import Theme, ThemeManager, monospace_font
from .widgets import (
    Card,
    DirectoryDialog,
    FieldLabel,
    LogView,
    PathLineEdit,
    ProgressBar,
    RsyncChip,
    StatusBadge,
    separator,
)

SOURCE_PLACEHOLDER = "/путь/к/исходной/папке"
DESTINATION_PLACEHOLDER = "/путь/к/целевой/папке"


class MainWindow(QMainWindow):
    def __init__(self, theme_manager: ThemeManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme_manager = theme_manager
        self._theme: Theme = theme_manager.theme
        self._settings = QSettings("QuickRsync", "QuickRsync")
        self._running = False
        self._state = "idle"
        self._active_options = SyncOptions()
        self._rsync_path = find_rsync()
        self._rsync_version = (
            get_rsync_version(self._rsync_path) if self._rsync_path else None
        )
        self._runner = RsyncRunner(self._rsync_path or "rsync", self)
        self._copy_timer = QTimer(self)
        self._copy_timer.setSingleShot(True)
        self._copy_timer.setInterval(1600)
        self._copy_timer.timeout.connect(self._reset_copy_button)

        self.setWindowTitle("QuickRsync — синхронизация папок")
        self.setWindowIcon(app_icon())
        self.setMinimumSize(840, 640)
        self._resize_for_screen()

        self._build_ui()
        self._restore_settings()
        self._connect_signals()
        self._apply_theme(self._theme)
        self._update_delete_warning()
        self._update_preview()
        self._update_run_button()
        self._init_rsync_state()

    # ------------------------------------------------------------------ UI

    def _resize_for_screen(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            self.resize(1000, 900)
            return
        available = screen.availableGeometry()
        width = min(1000, max(840, available.width() - 60))
        height = min(900, max(640, available.height() - 60))
        self.resize(width, height)

    def _build_ui(self) -> None:
        central = QWidget(self)
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(22, 18, 22, 18)
        main_layout.setSpacing(16)

        main_layout.addLayout(self._build_header())

        self._splitter = QSplitter(Qt.Orientation.Vertical, central)
        self._splitter.setChildrenCollapsible(False)
        self._splitter.setHandleWidth(12)

        top_pane = QWidget(self._splitter)
        top_pane_layout = QVBoxLayout(top_pane)
        top_pane_layout.setContentsMargins(0, 0, 0, 0)
        top_pane_layout.setSpacing(10)

        top_pane_layout.addWidget(self._build_folders_card())
        top_pane_layout.addWidget(self._build_command_card())
        top_pane_layout.addWidget(self._build_actions())
        top_pane_layout.addStretch(1)
        self._options_dialog = self._build_options_dialog()

        self._log_card = self._build_log_card()
        self._log_card.setMinimumHeight(160)
        self._log_card.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )

        self._splitter.addWidget(top_pane)
        self._splitter.addWidget(self._log_card)
        self._splitter.setStretchFactor(0, 0)
        self._splitter.setStretchFactor(1, 1)
        self._splitter.setSizes([0, 1])
        main_layout.addWidget(self._splitter, 1)

    def _build_header(self) -> QHBoxLayout:
        header = QHBoxLayout()
        header.setContentsMargins(2, 0, 2, 0)
        header.setSpacing(12)

        logo = QLabel(self)
        logo.setPixmap(app_icon().pixmap(QSize(46, 46)))
        logo.setFixedSize(46, 46)
        header.addWidget(logo, 0, Qt.AlignmentFlag.AlignVCenter)

        titles = QVBoxLayout()
        titles.setContentsMargins(0, 0, 0, 0)
        titles.setSpacing(0)
        title = QLabel("QuickRsync", self)
        title.setObjectName("appTitle")
        subtitle = QLabel("Синхронизация содержимого папок через rsync", self)
        subtitle.setObjectName("appSubtitle")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header.addLayout(titles)
        header.addStretch(1)

        self.rsync_chip = RsyncChip(self)
        self.rsync_chip.set_status(True, "rsync", "Проверка наличия rsync…")
        header.addWidget(self.rsync_chip, 0, Qt.AlignmentFlag.AlignVCenter)

        return header

    def _build_folders_card(self) -> Card:
        self._folders_card = Card("Папки", self)
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(10)

        self.source_edit = PathLineEdit(self._folders_card)
        self.source_edit.setPlaceholderText("Выберите исходную папку или перетащите её сюда")
        self.source_edit.setAccessibleName("Исходная папка (Откуда)")
        self.source_edit.setMinimumHeight(38)

        self.destination_edit = PathLineEdit(self._folders_card)
        self.destination_edit.setPlaceholderText(
            "Выберите целевую папку или перетащите её сюда"
        )
        self.destination_edit.setAccessibleName("Целевая папка (Куда)")
        self.destination_edit.setMinimumHeight(38)

        self.browse_source_button = QPushButton("Обзор…", self._folders_card)
        self.browse_source_button.setIconSize(QSize(16, 16))
        self.browse_source_button.setMinimumWidth(104)
        self.browse_source_button.setToolTip("Выбрать исходную папку")

        self.browse_destination_button = QPushButton("Обзор…", self._folders_card)
        self.browse_destination_button.setIconSize(QSize(16, 16))
        self.browse_destination_button.setMinimumWidth(104)
        self.browse_destination_button.setToolTip("Выбрать целевую папку")

        self.swap_button = QToolButton(self._folders_card)
        self.swap_button.setObjectName("swapButton")
        self.swap_button.setText("⇅")
        self.swap_button.setFixedSize(40, 40)
        self.swap_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.swap_button.setToolTip("Поменять папки местами")
        self.swap_button.setAccessibleName("Поменять папки местами")

        grid.addWidget(FieldLabel("Откуда", "Исходная папка"), 0, 0)
        grid.addWidget(self.source_edit, 0, 1)
        grid.addWidget(self.browse_source_button, 0, 2)
        grid.addWidget(FieldLabel("Куда", "Целевая папка"), 1, 0)
        grid.addWidget(self.destination_edit, 1, 1)
        grid.addWidget(self.browse_destination_button, 1, 2)
        grid.addWidget(
            self.swap_button,
            0,
            3,
            2,
            1,
            Qt.AlignmentFlag.AlignVCenter,
        )
        grid.setColumnStretch(1, 1)
        self._folders_card.body.addLayout(grid)
        return self._folders_card

    def _build_options_dialog(self) -> QDialog:
        dialog = QDialog(self)
        dialog.setObjectName("optionsDialog")
        dialog.setWindowTitle("Параметры rsync")
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)
        layout.addStrut(420)

        self.dry_run_check = QCheckBox("Тестовый режим (dry-run)", dialog)
        font = self.dry_run_check.font()
        font.setWeight(QFont.Weight.DemiBold)
        self.dry_run_check.setFont(font)
        self.dry_run_check.setAccessibleName("Тестовый режим dry-run")
        self.dry_run_check.setToolTip(
            "Добавляет -n: rsync покажет изменения, но ничего не скопирует"
        )
        layout.addWidget(
            self._option_block(
                self.dry_run_check,
                "Показать, какие файлы будут изменены, без реального копирования.",
            )
        )

        layout.addWidget(separator())

        self.delete_check = QCheckBox(
            "Удалять лишние файлы в целевой папке (--delete)", dialog
        )
        self.delete_check.setAccessibleName("Удалять лишние файлы в целевой папке")
        self.delete_check.setToolTip(
            "Добавляет --delete: файлы, которых нет в исходной папке, будут удалены"
        )
        self._delete_warning = QLabel(dialog)
        self._delete_warning.setProperty("role", "danger")
        self._delete_warning.setWordWrap(True)
        self._delete_warning.setContentsMargins(27, 0, 0, 0)
        self._delete_warning.setVisible(False)

        delete_block = QWidget(dialog)
        delete_layout = QVBoxLayout(delete_block)
        delete_layout.setContentsMargins(0, 0, 0, 0)
        delete_layout.setSpacing(3)
        delete_layout.addWidget(self.delete_check)
        delete_layout.addWidget(self._delete_warning)
        layout.addWidget(delete_block)

        self.progress_check = QCheckBox("Показывать прогресс (--info=progress2)", dialog)
        self.progress_check.setAccessibleName("Показывать прогресс")
        self.progress_check.setToolTip(
            "Добавляет --info=progress2: процент выполнения и скорость передачи"
        )
        layout.addWidget(
            self._option_block(
                self.progress_check,
                "Процент выполнения в журнале и на индикаторе.",
            )
        )

        done_button = QPushButton("Готово", dialog)
        done_button.setDefault(True)
        done_button.clicked.connect(dialog.accept)
        layout.addWidget(done_button, 0, Qt.AlignmentFlag.AlignRight)
        QWidget.setTabOrder(self.dry_run_check, self.delete_check)
        QWidget.setTabOrder(self.delete_check, self.progress_check)
        QWidget.setTabOrder(self.progress_check, done_button)
        return dialog

    def _option_block(self, checkbox: QCheckBox, hint: str) -> QWidget:
        block = QWidget(checkbox.parentWidget())
        layout = QVBoxLayout(block)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        layout.addWidget(checkbox)
        label = QLabel(hint, block)
        label.setProperty("role", "hint")
        label.setWordWrap(True)
        label.setContentsMargins(27, 0, 0, 0)
        layout.addWidget(label)
        return block

    def _build_command_card(self) -> Card:
        self._command_card = Card("Команда", self)

        self.options_button = QPushButton("Параметры", self._command_card)
        self.options_button.setIconSize(QSize(16, 16))
        self.options_button.setToolTip("Изменить параметры команды rsync")
        self._command_card.add_header_widget(self.options_button)

        self.copy_button = QPushButton("Копировать", self._command_card)
        self.copy_button.setIconSize(QSize(16, 16))
        self.copy_button.setToolTip("Скопировать команду в буфер обмена")
        self._command_card.add_header_widget(self.copy_button)

        self.command_edit = QLineEdit(self._command_card)
        self.command_edit.setObjectName("commandPreview")
        self.command_edit.setReadOnly(True)
        self.command_edit.setFont(monospace_font(9.5))
        self.command_edit.setMinimumHeight(38)
        self.command_edit.setAccessibleName("Предпросмотр команды rsync")
        self._command_card.body.addWidget(self.command_edit)

        hint = QLabel(
            "К обоим путям автоматически добавляется «/» — синхронизируется "
            "содержимое папок, а не сами папки.",
            self._command_card,
        )
        hint.setProperty("role", "hint")
        hint.setWordWrap(True)
        self._command_card.body.addWidget(hint)
        return self._command_card

    def _build_actions(self) -> QWidget:
        actions = QWidget(self)
        layout = QVBoxLayout(actions)
        layout.setContentsMargins(0, 2, 0, 0)
        layout.setSpacing(8)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)

        self.run_button = QPushButton("Запустить синхронизацию", actions)
        self.run_button.setObjectName("primaryButton")
        self.run_button.setIconSize(QSize(18, 18))
        self.run_button.setMinimumHeight(44)
        self.run_button.setToolTip("Запустить синхронизацию (Ctrl+Enter)")
        self.run_button.setAutoDefault(False)

        self.stop_button = QPushButton("Остановить", actions)
        self.stop_button.setObjectName("stopButton")
        self.stop_button.setIconSize(QSize(16, 16))
        self.stop_button.setMinimumHeight(44)
        self.stop_button.setToolTip("Остановить rsync (Ctrl+.)")
        self.stop_button.setEnabled(False)
        self.stop_button.setAutoDefault(False)

        self.status_badge = StatusBadge(actions)
        self.status_badge.setMinimumWidth(236)

        row.addWidget(self.run_button, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self.stop_button, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addStretch(1)
        row.addWidget(self.status_badge, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(row)

        self.progress_bar = ProgressBar(actions)
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)
        return actions

    def _build_log_card(self) -> Card:
        card = Card("Журнал выполнения", self)

        self.clear_log_button = QPushButton("Очистить", card)
        self.clear_log_button.setIconSize(QSize(16, 16))
        self.clear_log_button.setToolTip("Очистить журнал")
        card.add_header_widget(self.clear_log_button)

        self.log_view = LogView(card)
        self.log_view.setMinimumHeight(110)
        card.body.addWidget(self.log_view, 1)
        return card

    # ------------------------------------------------------------- settings

    def _restore_settings(self) -> None:
        geometry = self._settings.value("window/geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)

        splitter_state = self._settings.value("window/compact_splitter")
        if splitter_state is not None:
            self._splitter.restoreState(splitter_state)

        source = self._settings.value("paths/source", "", type=str)
        destination = self._settings.value("paths/destination", "", type=str)
        self.source_edit.setText(str(source) if source is not None else "")
        self.destination_edit.setText(
            str(destination) if destination is not None else ""
        )

        self.dry_run_check.setChecked(
            bool(self._settings.value("options/dry_run", False, type=bool))
        )
        self.delete_check.setChecked(
            bool(self._settings.value("options/delete", False, type=bool))
        )
        self.progress_check.setChecked(
            bool(self._settings.value("options/progress", False, type=bool))
        )

    def _save_settings(self) -> None:
        self._settings.setValue("window/geometry", self.saveGeometry())
        self._settings.setValue("window/compact_splitter", self._splitter.saveState())
        self._settings.setValue("paths/source", self.source_edit.text())
        self._settings.setValue("paths/destination", self.destination_edit.text())
        self._save_options()

    def _save_options(self) -> None:
        self._settings.setValue("options/dry_run", self.dry_run_check.isChecked())
        self._settings.setValue("options/delete", self.delete_check.isChecked())
        self._settings.setValue("options/progress", self.progress_check.isChecked())
        self._settings.sync()

    # -------------------------------------------------------------- signals

    def _connect_signals(self) -> None:
        self.source_edit.textChanged.connect(self._on_form_changed)
        self.destination_edit.textChanged.connect(self._on_form_changed)
        self.dry_run_check.toggled.connect(self._on_options_changed)
        self.delete_check.toggled.connect(self._on_options_changed)
        self.progress_check.toggled.connect(self._on_options_changed)

        self.browse_source_button.clicked.connect(self._browse_source)
        self.browse_destination_button.clicked.connect(self._browse_destination)
        self.swap_button.clicked.connect(self._swap_paths)
        self.options_button.clicked.connect(self._options_dialog.open)
        self._options_dialog.finished.connect(self._save_options)
        self.run_button.clicked.connect(self._start_sync)
        self.stop_button.clicked.connect(self._stop_sync)
        self.copy_button.clicked.connect(self._copy_command)
        self.clear_log_button.clicked.connect(self.log_view.clear_log)

        self._runner.started.connect(self._on_runner_started)
        self._runner.line.connect(self._on_runner_line)
        self._runner.progress.connect(self._on_runner_progress)
        self._runner.finished.connect(self._on_runner_finished)
        self._runner.failed.connect(self._on_runner_failed)
        self._theme_manager.themeChanged.connect(self._on_theme_changed)

        self._start_shortcut = QShortcut(QKeySequence("Ctrl+Return"), self)
        self._start_shortcut.activated.connect(self._start_sync)
        self._stop_shortcut = QShortcut(QKeySequence("Ctrl+."), self)
        self._stop_shortcut.activated.connect(self._stop_sync)

        QWidget.setTabOrder(self.source_edit, self.browse_source_button)
        QWidget.setTabOrder(self.browse_source_button, self.destination_edit)
        QWidget.setTabOrder(self.destination_edit, self.browse_destination_button)
        QWidget.setTabOrder(self.browse_destination_button, self.swap_button)
        QWidget.setTabOrder(self.swap_button, self.options_button)
        QWidget.setTabOrder(self.options_button, self.copy_button)
        QWidget.setTabOrder(self.copy_button, self.run_button)
        QWidget.setTabOrder(self.run_button, self.stop_button)
        QWidget.setTabOrder(self.stop_button, self.clear_log_button)
        QWidget.setTabOrder(self.clear_log_button, self.log_view)

    # -------------------------------------------------------------- actions

    def _browse_source(self) -> None:
        start = self._dialog_start(self.source_edit.text())
        path = self._choose_directory("Выберите исходную папку", start)
        if path:
            self.source_edit.setText(path)

    def _browse_destination(self) -> None:
        start = self._dialog_start(self.destination_edit.text())
        if not self.destination_edit.text().strip():
            source_text = self.source_edit.text().strip()
            if source_text:
                source_path = Path(expand_user(source_text))
                if source_path.is_dir():
                    start = str(source_path.parent)
        path = self._choose_directory("Выберите целевую папку", start)
        if path:
            self.destination_edit.setText(path)

    def _choose_directory(self, title: str, start: str) -> str:
        dialog = DirectoryDialog(self, title, start)
        dialog.apply_theme(self._theme)
        self._theme_manager.themeChanged.connect(dialog.apply_theme)
        try:
            if dialog.exec():
                return dialog.selectedFiles()[0]
            return ""
        finally:
            self._theme_manager.themeChanged.disconnect(dialog.apply_theme)
            dialog.deleteLater()

    def _dialog_start(self, current: str) -> str:
        current = current.strip()
        if current:
            path = Path(expand_user(current))
            if path.is_dir():
                return str(path)
            if path.exists():
                return str(path.parent)
        return QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.HomeLocation
        )

    def _swap_paths(self) -> None:
        source = self.source_edit.text()
        destination = self.destination_edit.text()
        self.source_edit.setText(destination)
        self.destination_edit.setText(source)

    def _start_sync(self) -> None:
        if self._running or not self._rsync_path:
            return

        source = self.source_edit.text()
        destination = self.destination_edit.text()
        error = validate_paths(source, destination)
        if error:
            self._show_warning("Проверьте папки", error)
            return

        options = SyncOptions(
            dry_run=self.dry_run_check.isChecked(),
            delete=self.delete_check.isChecked(),
            progress=self.progress_check.isChecked(),
        )
        self._active_options = options
        self.log_view.finish_progress()
        self._set_running(True)
        try:
            self._runner.start(source, destination, options)
        except Exception as exc:  # noqa: BLE001
            self._set_running(False)
            self._set_status("error", "Ошибка запуска", str(exc))
            self.log_view.append_system(
                f"✗ Не удалось запустить rsync: {exc}", "error"
            )
            self._show_warning("Не удалось запустить rsync", str(exc))

    def _stop_sync(self) -> None:
        if not self._running:
            return
        if self._runner.stop():
            self.stop_button.setEnabled(False)
            self.stop_button.setText("Останавливаю…")
            self._set_status("running", "Останавливаю rsync…")
            self.log_view.append_system("Запрашиваю остановку rsync…", "info")

    def _copy_command(self) -> None:
        QGuiApplication.clipboard().setText(self.command_edit.text())
        self.copy_button.setText("Скопировано")
        self._copy_timer.start()

    def _reset_copy_button(self) -> None:
        self.copy_button.setText("Копировать")

    # -------------------------------------------------------------- updates

    def _on_form_changed(self) -> None:
        self._update_preview()
        if not self._running and self._rsync_path and self._state != "idle":
            self._set_status("idle", "Готов к работе")

    def _on_options_changed(self) -> None:
        self._update_preview()
        self._update_delete_warning()
        self._update_run_button()
        if not self._running and self._rsync_path and self._state != "idle":
            self._set_status("idle", "Готов к работе")

    def _update_preview(self) -> None:
        source = (
            self.source_edit.text()
            if self.source_edit.text().strip()
            else SOURCE_PLACEHOLDER
        )
        destination = (
            self.destination_edit.text()
            if self.destination_edit.text().strip()
            else DESTINATION_PLACEHOLDER
        )
        options = SyncOptions(
            dry_run=self.dry_run_check.isChecked(),
            delete=self.delete_check.isChecked(),
            progress=self.progress_check.isChecked(),
        )
        command = build_command(source, destination, options)
        using_placeholders = (
            not self.source_edit.text().strip()
            or not self.destination_edit.text().strip()
        )
        self.command_edit.setText(command.display)
        self.command_edit.setCursorPosition(0)
        self.command_edit.setToolTip(command.display)
        self.command_edit.setProperty("placeholderState", using_placeholders)
        self.command_edit.style().unpolish(self.command_edit)
        self.command_edit.style().polish(self.command_edit)

        can_copy = bool(
            self.source_edit.text().strip()
            and self.destination_edit.text().strip()
        )
        self.copy_button.setEnabled(can_copy)
        self.copy_button.setToolTip(
            "Скопировать команду в буфер обмена"
            if can_copy
            else "Сначала выберите обе папки"
        )

    def _update_delete_warning(self) -> None:
        self._delete_warning.setVisible(self.delete_check.isChecked())
        if self.dry_run_check.isChecked():
            text = (
                "Осторожно: в обычном режиме --delete удаляет в целевой папке файлы, "
                "которых нет в исходной. Сейчас включён тестовый режим, поэтому "
                "удаление выполняться не будет."
            )
        else:
            text = (
                "Осторожно: --delete удаляет в целевой папке файлы, которых нет "
                "в исходной. Используйте только для резервных копий."
            )
        self._delete_warning.setText(text)

    def _update_run_button(self) -> None:
        dry_run = self.dry_run_check.isChecked()
        self.run_button.setText(
            "Запустить тест" if dry_run else "Запустить синхронизацию"
        )
        enabled = bool(self._rsync_path) and not self._running
        self.run_button.setEnabled(enabled)
        if not self._rsync_path:
            self.run_button.setToolTip("rsync не найден в системе")
        elif self._running:
            self.run_button.setToolTip("Синхронизация уже выполняется")
        else:
            self.run_button.setToolTip(
                "Запустить тестовый прогон (Ctrl+Enter)"
                if dry_run
                else "Запустить синхронизацию (Ctrl+Enter)"
            )

    def _set_running(self, running: bool) -> None:
        self._running = running
        self._folders_card.setEnabled(not running)
        self.options_button.setEnabled(not running)
        self.stop_button.setEnabled(running)
        self.stop_button.setText("Остановить")
        self._update_run_button()

        if running:
            if self.progress_check.isChecked():
                self.progress_bar.set_indeterminate(False)
                self.progress_bar.set_value(0)
            else:
                self.progress_bar.set_indeterminate(True)
            self.progress_bar.show()
            self._set_status("running", "Выполняется синхронизация…")
        else:
            self.progress_bar.set_indeterminate(False)
            self.progress_bar.hide()

    def _set_status(self, state: str, text: str, tooltip: str = "") -> None:
        self._state = state
        self.status_badge.set_state(state, text, tooltip)

    # --------------------------------------------------------------- runner

    def _on_runner_started(self, command: str) -> None:
        self.log_view.append_command(command)

    def _on_runner_line(self, text: str, is_error: bool, is_progress: bool) -> None:
        if not is_progress and not text.strip():
            return
        self.log_view.append_line(
            text, is_error=is_error, is_progress=is_progress
        )

    def _on_runner_progress(self, value: int) -> None:
        if not self._running:
            return
        self.progress_bar.set_value(value)
        self._set_status("running", f"Выполняется синхронизация… {value}%")

    def _on_runner_finished(self, exit_code: int, stopped: bool) -> None:
        self._set_running(False)
        self.log_view.finish_progress()

        if stopped and exit_code != 0:
            self._set_status(
                "stopped",
                "Остановлено",
                "Процесс rsync был остановлен пользователем.",
            )
            self.log_view.append_system("— Процесс остановлен пользователем.", "info")
            return

        if exit_code == 0:
            if self._active_options.dry_run:
                self._set_status(
                    "success",
                    "Готово! · Тест завершен",
                    "Тестовый прогон завершён без ошибок.",
                )
                self.log_view.append_system(
                    "✓ Тест завершен: изменения не вносились.", "success"
                )
            else:
                self._set_status(
                    "success",
                    "Готово!",
                    "Синхронизация завершена без ошибок.",
                )
                self.log_view.append_system(
                    "✓ Синхронизация завершена успешно.", "success"
                )
            return

        description = describe_exit_code(exit_code)
        self._set_status(
            "error",
            f"Ошибка выполнения · код {exit_code}",
            f"rsync завершился с кодом {exit_code}: {description}",
        )
        self.log_view.append_system(
            f"✗ rsync завершился с кодом {exit_code}: {description}", "error"
        )

    def _on_runner_failed(self, message: str) -> None:
        self._set_running(False)
        self.log_view.finish_progress()
        self._set_status("error", "Ошибка запуска", message)
        self.log_view.append_system(f"✗ Не удалось запустить rsync: {message}", "error")
        self._show_warning(
            "Не удалось запустить rsync",
            message,
            "Проверьте, что rsync установлен и доступен в PATH.",
        )

    # ---------------------------------------------------------------- rsync

    def _init_rsync_state(self) -> None:
        if not self._rsync_path:
            self.rsync_chip.set_status(
                False,
                "rsync не найден",
                "QuickRsync не может работать без rsync.",
            )
            self._set_status(
                "error",
                "rsync не найден",
                "Установите rsync и перезапустите QuickRsync.",
            )
            self.log_view.append_system("✗ rsync не найден в системе.", "error")
            self.log_view.append_system(
                "Установите rsync: sudo apt install rsync (Debian/Ubuntu), "
                "sudo dnf install rsync (Fedora) или sudo pacman -S rsync (Arch).",
                "info",
            )
            self._update_run_button()
            QTimer.singleShot(350, self._warn_missing_rsync)
            return

        version_text = (
            f"rsync {self._rsync_version}" if self._rsync_version else "rsync доступен"
        )
        self.rsync_chip.set_status(
            True,
            version_text,
            f"Исполняемый файл: {self._rsync_path}",
        )
        self._set_status("idle", "Готов к работе")

    def _warn_missing_rsync(self) -> None:
        if not self.isVisible():
            return
        self._show_warning(
            "rsync не найден",
            "QuickRsync использует rsync для синхронизации, но не нашёл его в PATH.",
            "Установите rsync и перезапустите приложение:\n\n"
            "  • Debian/Ubuntu: sudo apt install rsync\n"
            "  • Fedora: sudo dnf install rsync\n"
            "  • Arch: sudo pacman -S rsync",
        )

    # ---------------------------------------------------------------- theme

    def _apply_theme(self, theme: Theme) -> None:
        self.log_view.apply_theme(theme)
        self.progress_bar.apply_theme(theme)
        self.source_edit.apply_theme(theme)
        self.destination_edit.apply_theme(theme)
        self.status_badge.refresh_style()
        for button, icon, color in (
            (self.browse_source_button, "folder", theme.text),
            (self.browse_destination_button, "folder", theme.text),
            (self.options_button, "settings", theme.text),
            (self.copy_button, "copy", theme.text),
            (self.run_button, "play", theme.on_accent),
            (self.stop_button, "stop", theme.danger),
            (self.clear_log_button, "trash", theme.text),
        ):
            button.setIcon(
                themed_icon(
                    icon, color, button.iconSize().width(), disabled_color=theme.text_muted
                )
            )

    def _on_theme_changed(self, theme: Theme) -> None:
        self._theme = theme
        self._apply_theme(theme)

    # -------------------------------------------------------------- dialogs

    def _show_warning(self, title: str, text: str, informative: str = "") -> None:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(title)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(text)
        if informative:
            box.setInformativeText(informative)
        button = box.addButton("Понятно", QMessageBox.ButtonRole.AcceptRole)
        box.setDefaultButton(button)
        box.exec()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if self._running:
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Icon.Warning)
            box.setWindowTitle("Синхронизация выполняется")
            box.setTextFormat(Qt.TextFormat.PlainText)
            box.setText("Остановить rsync и закрыть QuickRsync?")
            box.setInformativeText("Текущая синхронизация будет прервана.")
            stop_button = box.addButton(
                "Остановить и выйти", QMessageBox.ButtonRole.DestructiveRole
            )
            cancel_button = box.addButton("Отмена", QMessageBox.ButtonRole.RejectRole)
            box.setDefaultButton(cancel_button)
            box.exec()
            if box.clickedButton() is not stop_button:
                event.ignore()
                return
            self._runner.shutdown()

        self._save_settings()
        super().closeEvent(event)
