"""Небольшие переиспользуемые виджеты интерфейса QuickRsync."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QDragEnterEvent,
    QDropEvent,
    QPainter,
    QTextBlockUserData,
    QTextCharFormat,
    QTextCursor,
)
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPlainTextEdit,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .icons import themed_icon
from .theme import LIGHT, Theme, monospace_font


class Card(QFrame):
    """Белая карточка-секция с заголовком."""

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        self._header = QHBoxLayout()
        self._header.setContentsMargins(0, 0, 0, 0)
        self._header.setSpacing(8)
        self._title = QLabel(title)
        self._title.setObjectName("cardTitle")
        self._header.addWidget(self._title)
        self._header.addStretch(1)
        layout.addLayout(self._header)

        self.body = QVBoxLayout()
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(10)
        layout.addLayout(self.body)

    def add_header_widget(self, widget: QWidget) -> None:
        self._header.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)


class FieldLabel(QWidget):
    """Двухстрочная подпись к полю пути."""

    def __init__(self, title: str, subtitle: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(1)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("fieldTitle")
        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setObjectName("fieldSubtitle")
        layout.addWidget(self.title_label)
        layout.addWidget(self.subtitle_label)
        self.setMinimumWidth(104)


class StatusBadge(QFrame):
    """Заметный цветной статус выполнения."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("statusBadge")
        self.setProperty("state", "idle")
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(13, 8, 15, 8)
        layout.setSpacing(8)

        self._dot = QLabel(self)
        self._dot.setObjectName("statusDot")
        self._text = QLabel("Готов к работе", self)
        self._text.setObjectName("statusText")
        layout.addWidget(self._dot, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self._text, 0, Qt.AlignmentFlag.AlignVCenter)

        self._state = ""
        self.set_state("idle", "Готов к работе")

    def set_state(self, state: str, text: str, tooltip: str = "") -> None:
        state_changed = state != self._state
        self._state = state
        self.setProperty("state", state)
        self._text.setText(text)
        self.setToolTip(tooltip)
        self.setAccessibleName(f"Статус: {text}")
        if state_changed:
            self.refresh_style()

    def refresh_style(self) -> None:
        for widget in (self, self._dot, self._text):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
        self.update()


class RsyncChip(QFrame):
    """Компактный индикатор наличия rsync в заголовке окна."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("rsyncChip")
        self.setProperty("state", "ok")
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(6)

        self._dot = QLabel(self)
        self._dot.setObjectName("chipDot")
        self._text = QLabel("rsync", self)
        self._text.setObjectName("chipText")
        layout.addWidget(self._dot, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self._text, 0, Qt.AlignmentFlag.AlignVCenter)

    def set_status(self, ok: bool, text: str, tooltip: str = "") -> None:
        self.setProperty("state", "ok" if ok else "error")
        self._text.setText(text)
        self.setToolTip(tooltip)
        for widget in (self, self._dot, self._text):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
        self.update()


class _LogLine(QTextBlockUserData):
    def __init__(self, color_role: str) -> None:
        super().__init__()
        self.color_role = color_role


class LogView(QPlainTextEdit):
    """Консоль с построчным цветным выводом и прогрессом."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("log")
        self.setReadOnly(True)
        self.setUndoRedoEnabled(False)
        self.setMaximumBlockCount(10000)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setAcceptDrops(False)
        self.setFont(monospace_font(10.0))
        self.setPlaceholderText("Здесь появится вывод rsync…")
        self._theme = LIGHT
        self._progress_block: int | None = None
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 4)

    def apply_theme(self, theme: Theme) -> None:
        self._theme = theme
        cursor = QTextCursor(self.document())
        cursor.beginEditBlock()
        block = self.document().begin()
        while block.isValid():
            line = block.userData()
            if isinstance(line, _LogLine):
                cursor.setPosition(block.position())
                cursor.movePosition(
                    QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor
                )
                cursor.mergeCharFormat(self._line_format(line.color_role))
            block = block.next()
        cursor.endEditBlock()
        self.update()

    def append_command(self, command: str) -> None:
        self._progress_block = None
        self._append_block(f"$ {command}", "console_command", blank_before=True)

    def append_line(self, text: str, *, is_error: bool = False, is_progress: bool = False) -> None:
        if is_progress:
            self.append_progress(text)
            return
        self._append_block(text, "console_error" if is_error else "console_text")

    def append_progress(self, text: str) -> None:
        if self._progress_block is not None:
            block = self.document().findBlockByNumber(self._progress_block)
            if block.isValid():
                cursor = QTextCursor(block)
                cursor.movePosition(QTextCursor.MoveOperation.StartOfBlock)
                cursor.movePosition(
                    QTextCursor.MoveOperation.EndOfBlock,
                    QTextCursor.MoveMode.KeepAnchor,
                )
                cursor.insertText(text, self._line_format("console_muted"))
                self._scroll_to_bottom()
                return
        self._progress_block = self._append_block(text, "console_muted", return_block=True)

    def append_system(self, text: str, kind: str = "info") -> None:
        color_name = {
            "success": "console_success",
            "error": "console_error",
            "info": "console_muted",
        }.get(kind, "console_muted")
        self._append_block(text, color_name)

    def finish_progress(self) -> None:
        self._progress_block = None

    def clear_log(self) -> None:
        self.clear()
        self._progress_block = None

    def _append_block(
        self,
        text: str,
        color_role: str,
        *,
        blank_before: bool = False,
        return_block: bool = False,
    ) -> int | None:
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        if not self.document().isEmpty():
            cursor.insertBlock()
            if blank_before:
                cursor.insertBlock()
        cursor.insertText(text, self._line_format(color_role))
        cursor.block().setUserData(_LogLine(color_role))
        self._scroll_to_bottom()
        if return_block:
            return cursor.blockNumber()
        self._progress_block = None
        return None

    def _scroll_to_bottom(self) -> None:
        scrollbar = self.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def _line_format(self, color_role: str) -> QTextCharFormat:
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(getattr(self._theme, color_role)))
        return fmt

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        menu = QMenu(self)
        copy_action = menu.addAction("Копировать")
        copy_action.setEnabled(self.textCursor().hasSelection())
        copy_action.triggered.connect(self.copy)
        select_all_action = menu.addAction("Выделить всё")
        select_all_action.triggered.connect(self.selectAll)
        menu.addSeparator()
        clear_action = menu.addAction("Очистить журнал")
        clear_action.triggered.connect(self.clear_log)
        menu.exec(event.globalPos())


class PathLineEdit(QLineEdit):
    """Поле пути, принимающее папку из файлового менеджера."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setClearButtonEnabled(True)
        self.setToolTip("Введите путь или перетащите папку сюда")

    def apply_theme(self, theme: Theme) -> None:
        clear_button = self.findChild(QToolButton)
        if clear_button is not None:
            clear_button.setIcon(themed_icon("clear", theme.text_muted, 16))

    @staticmethod
    def _dropped_directory(event: QDragEnterEvent | QDropEvent) -> str | None:
        mime = event.mimeData()
        if not mime.hasUrls():
            return None
        urls = mime.urls()
        if len(urls) != 1 or not urls[0].isLocalFile():
            return None
        path = urls[0].toLocalFile()
        return path if Path(path).is_dir() else None

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        path = self._dropped_directory(event)
        if path:
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            return
        super().dragEnterEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        path = self._dropped_directory(event)
        if path:
            self.setText(path)
            self.setCursorPosition(len(path))
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            return
        super().dropEvent(event)


class DirectoryDialog(QFileDialog):
    """Диалог папок Qt с контрастными кнопками навигации."""

    def __init__(self, parent: QWidget, title: str, start: str) -> None:
        super().__init__(parent, title, start)
        self.setOption(QFileDialog.Option.DontUseNativeDialog)
        self.setOption(QFileDialog.Option.ShowDirsOnly)
        self.setFileMode(QFileDialog.FileMode.Directory)

    def apply_theme(self, theme: Theme) -> None:
        rtl = self.isRightToLeft()
        for name, icon in (
            ("backButton", "right" if rtl else "left"),
            ("forwardButton", "left" if rtl else "right"),
            ("toParentButton", "up"),
        ):
            button = self.findChild(QToolButton, name)
            if button is not None:
                button.setIcon(
                    themed_icon(icon, theme.text, 16, disabled_color=theme.border_strong)
                )


class ProgressBar(QWidget):
    """Тонкая полоса: процент при progress2 или бегущий сегмент."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(8)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._theme: Theme | None = None
        self._value = 0
        self._indeterminate = False
        self._offset = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(24)
        self._timer.timeout.connect(self._advance)

    def apply_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.update()

    def set_indeterminate(self, enabled: bool) -> None:
        self._indeterminate = enabled
        if enabled:
            self._offset = 0.0
            if self.isVisible():
                self._timer.start()
        else:
            self._timer.stop()
        self.update()

    def set_value(self, value: int) -> None:
        self._value = max(0, min(100, int(value)))
        self.update()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if self._indeterminate:
            self._timer.start()

    def hideEvent(self, event) -> None:  # noqa: N802
        self._timer.stop()
        super().hideEvent(event)

    def _advance(self) -> None:
        self._offset += 0.012
        if self._offset >= 1.0:
            self._offset = 0.0
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        if self.width() <= 0 or self.height() <= 0:
            return
        background = QColor(self._theme.field if self._theme else "#e1e6ed")
        accent = QColor(self._theme.accent if self._theme else "#3584e4")

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        radius = self.height() / 2
        painter.setBrush(background)
        painter.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), radius, radius)

        if self._indeterminate:
            segment = max(64.0, self.width() * 0.24)
            travel = self.width() + segment
            x = -segment + self._offset * travel
            painter.setBrush(accent)
            painter.drawRoundedRect(
                QRectF(x, 0, segment, self.height()), radius, radius
            )
        elif self._value > 0:
            width = self.width() * self._value / 100.0
            painter.setBrush(accent)
            painter.drawRoundedRect(QRectF(0, 0, width, self.height()), radius, radius)
        painter.end()


def separator() -> QFrame:
    frame = QFrame()
    frame.setObjectName("separator")
    frame.setFixedHeight(1)
    return frame
