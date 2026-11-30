"""Асинхронный запуск rsync через QProcess."""

from __future__ import annotations

import codecs
import re

from PySide6.QtCore import QObject, QProcess, QTimer, Signal

from .command import RsyncCommand, SyncOptions, build_command
from .runtime import qt_system_environment

#: Строка прогресса rsync выглядит примерно так:
#: ``             12 100%   11,72kB/s    0:00:00 (xfr#2, to-chk=0/3)``
_PROGRESS_RE = re.compile(r"^\s*[\d\s.,]+\s+(\d{1,3})%")
_PERCENT_RE = re.compile(r"(\d{1,3})%")


class RsyncRunner(QObject):
    """Обёртка над QProcess: не блокирует интерфейс и умеет останавливаться."""

    started = Signal(str)  # читаемая команда
    line = Signal(str, bool, bool)  # текст, stderr?, progress?
    progress = Signal(int)  # 0..100
    finished = Signal(int, bool)  # код возврата, остановлено пользователем
    failed = Signal(str)  # не удалось запустить процесс

    def __init__(self, rsync_path: str = "rsync", parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._rsync_path = rsync_path
        self._options = SyncOptions()
        self._stop_requested = False
        self._failed_to_start = False
        self._last_progress = -1

        self._process = QProcess(self)
        self._process.setProcessEnvironment(qt_system_environment())
        self._process.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        self._process.readyReadStandardOutput.connect(self._read_stdout)
        self._process.readyReadStandardError.connect(self._read_stderr)
        self._process.finished.connect(self._on_finished)
        self._process.errorOccurred.connect(self._on_error)

        self._kill_timer = QTimer(self)
        self._kill_timer.setSingleShot(True)
        self._kill_timer.setInterval(3000)
        self._kill_timer.timeout.connect(self._kill_if_running)

        self._stdout_buffer = ""
        self._stderr_buffer = ""
        self._decoders = {
            False: codecs.getincrementaldecoder("utf-8")("replace"),
            True: codecs.getincrementaldecoder("utf-8")("replace"),
        }

    @property
    def is_running(self) -> bool:
        return self._process.state() != QProcess.ProcessState.NotRunning

    def start(self, source: str, destination: str, options: SyncOptions) -> RsyncCommand:
        """Запустить синхронизацию. Бросает RuntimeError, если уже запущено."""
        if self.is_running:
            raise RuntimeError("rsync уже выполняется")

        command = build_command(
            source,
            destination,
            options,
            program=self._rsync_path,
        )

        self._options = options
        self._stop_requested = False
        self._failed_to_start = False
        self._last_progress = -1
        self._stdout_buffer = ""
        self._stderr_buffer = ""
        self._decoders = {
            False: codecs.getincrementaldecoder("utf-8")("replace"),
            True: codecs.getincrementaldecoder("utf-8")("replace"),
        }
        self._process.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        self._process.start(command.program, list(command.args))
        self.started.emit(command.display)
        return command

    def stop(self) -> bool:
        """Вежливо завершить rsync, через 3 секунды — принудительно."""
        if not self.is_running:
            return False
        self._stop_requested = True
        self._process.terminate()
        self._kill_timer.start()
        return True

    def shutdown(self) -> None:
        """Синхронно завершить процесс при закрытии приложения."""
        if not self.is_running:
            return
        self._kill_timer.stop()
        self._process.blockSignals(True)
        self._process.terminate()
        if not self._process.waitForFinished(2000):
            self._process.kill()
            self._process.waitForFinished(1000)
        self._process.blockSignals(False)

    def _kill_if_running(self) -> None:
        if self.is_running:
            self._process.kill()

    def _read_stdout(self) -> None:
        self._consume(bytes(self._process.readAllStandardOutput()), stderr=False)

    def _read_stderr(self) -> None:
        self._consume(bytes(self._process.readAllStandardError()), stderr=True)

    def _consume(self, data: bytes, *, stderr: bool) -> None:
        if not data:
            return
        decoder = self._decoders[stderr]
        text = decoder.decode(data)
        attr = "_stderr_buffer" if stderr else "_stdout_buffer"
        buffer = getattr(self, attr) + text

        while True:
            pos_n = buffer.find("\n")
            pos_r = buffer.find("\r")
            if pos_n == -1 and pos_r == -1:
                break
            if pos_n == -1:
                pos, separator = pos_r, "\r"
            elif pos_r == -1:
                pos, separator = pos_n, "\n"
            elif pos_r < pos_n:
                pos, separator = pos_r, "\r"
            else:
                pos, separator = pos_n, "\n"

            line = buffer[:pos]
            buffer = buffer[pos + 1 :]
            if separator == "\r" and buffer.startswith("\n"):
                buffer = buffer[1:]
            self._handle_line(line, stderr=stderr, ended_with_cr=(separator == "\r"))

        setattr(self, attr, buffer)

    def _handle_line(self, text: str, *, stderr: bool, ended_with_cr: bool) -> None:
        if not text and ended_with_cr:
            return

        percent: int | None = None
        is_progress = ended_with_cr
        if self._options.progress and not stderr:
            match = _PROGRESS_RE.match(text)
            if match is None and ended_with_cr:
                match = _PERCENT_RE.search(text)
            if match is not None:
                is_progress = True
                value = int(match.group(1))
                if 0 <= value <= 100:
                    percent = value

        if percent is not None and percent != self._last_progress:
            self._last_progress = percent
            self.progress.emit(percent)

        self.line.emit(text, stderr, is_progress)

    def _flush_channel(self, *, stderr: bool) -> None:
        decoder = self._decoders[stderr]
        tail = decoder.decode(b"", final=True)
        attr = "_stderr_buffer" if stderr else "_stdout_buffer"
        buffer = getattr(self, attr) + tail
        setattr(self, attr, "")
        if buffer:
            self._handle_line(buffer, stderr=stderr, ended_with_cr=False)

    def _on_finished(self, exit_code: int, _exit_status: QProcess.ExitStatus) -> None:
        if self._failed_to_start:
            return
        self._kill_timer.stop()

        # Дочитываем всё, что могло прийти до сигнала finished.
        self._consume(bytes(self._process.readAllStandardOutput()), stderr=False)
        self._consume(bytes(self._process.readAllStandardError()), stderr=True)
        self._flush_channel(stderr=False)
        self._flush_channel(stderr=True)

        stopped = self._stop_requested
        self._stop_requested = False
        self.finished.emit(exit_code, stopped)

    def _on_error(self, error: QProcess.ProcessError) -> None:
        if error != QProcess.ProcessError.FailedToStart:
            return
        self._failed_to_start = True
        self._kill_timer.stop()
        message = self._process.errorString() or "не удалось запустить rsync"
        self.failed.emit(message)
