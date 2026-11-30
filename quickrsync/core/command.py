"""Сборка, проверка и описание команд rsync.

Модуль не зависит от GUI, поэтому его легко тестировать отдельно.
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .runtime import system_environment

#: Человеческие пояснения к наиболее частым кодам возврата rsync.
RSYNC_EXIT_CODES: dict[int, str] = {
    1: "синтаксическая ошибка или неверный параметр",
    2: "несовместимость протокола",
    3: "ошибка при выборе файлов",
    4: "запрошена неподдерживаемая возможность",
    5: "ошибка запуска клиента",
    6: "ошибка записи журнала демона",
    10: "ошибка сокета ввода-вывода",
    11: "ошибка ввода-вывода файла",
    12: "ошибка протокола передачи данных",
    13: "ошибка диагностики",
    14: "ошибка межпроцессного взаимодействия",
    20: "получен сигнал (SIGUSR1 или SIGINT)",
    21: "ошибка ожидания дочернего процесса",
    22: "ошибка выделения памяти",
    23: "частичный перенос: некоторые файлы не скопированы",
    24: "файлы изменились во время передачи",
    25: "превышен лимит --max-delete",
    30: "тайм-аут передачи данных",
    35: "тайм-аут подключения к серверу",
}


@dataclass(frozen=True)
class SyncOptions:
    """Параметры запуска rsync."""

    dry_run: bool = False
    delete: bool = False
    progress: bool = False


@dataclass(frozen=True)
class RsyncCommand:
    """Готовая к запуску команда."""

    program: str
    args: tuple[str, ...]
    display: str

    @property
    def argv(self) -> list[str]:
        return [self.program, *self.args]


def find_rsync() -> str | None:
    """Вернуть путь к исполняемому файлу rsync или None."""
    return shutil.which("rsync")


def get_rsync_version(rsync_path: str | None = None) -> str | None:
    """Вернуть короткую версию rsync (например, ``3.4.1``)."""
    executable = rsync_path or find_rsync()
    if not executable:
        return None
    try:
        result = subprocess.run(
            [executable, "--version"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
            env=system_environment(),
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    output = result.stdout.splitlines()
    if not output:
        return None
    match = re.search(r"rsync\s+version\s+(\S+)", output[0], re.IGNORECASE)
    return match.group(1) if match else output[0].strip()


def expand_user(path: str) -> str:
    """Раскрыть ``~`` в начале пути, не меняя остальной текст."""
    return os.path.expanduser(path)


def with_trailing_slash(path: str) -> str:
    """Добавить завершающий ``/``, если его ещё нет.

    Именно завершающий слэш говорит rsync синхронизировать *содержимое*
    папки, а не создавать вложенную папку внутри цели.
    """
    if not path:
        return "/"
    if path.endswith("/"):
        return path
    return path + "/"


_SAFE_DISPLAY_ARG = re.compile(r"^[\w@%+=:,./-]+$", re.UNICODE)


def _quote_display(argument: str) -> str:
    """Обернуть аргумент в кавычки только при необходимости.

    В отличие от ``shlex.join``, кириллица и другие Unicode-буквы считаются
    безопасными и не берутся в кавычки. Это делает предпросмотр читаемым,
    не меняя реальные аргументы процесса.
    """
    if argument and _SAFE_DISPLAY_ARG.fullmatch(argument):
        return argument
    return shlex.quote(argument)


def build_command(
    source: str,
    destination: str,
    options: SyncOptions | None = None,
    *,
    program: str = "rsync",
    display_program: str = "rsync",
) -> RsyncCommand:
    """Собрать аргументы rsync.

    ``program`` используется для реального запуска, ``display_program`` —
    для читаемого предпросмотра команды.
    """
    options = options or SyncOptions()
    source_path = with_trailing_slash(expand_user(source))
    destination_path = with_trailing_slash(expand_user(destination))

    flags = "av" + ("n" if options.dry_run else "") + "c"
    args: list[str] = [f"-{flags}"]
    if options.delete:
        args.append("--delete")
    if options.progress:
        args.append("--info=progress2")
    args.extend((source_path, destination_path))

    display = " ".join(_quote_display(part) for part in (display_program, *args))
    return RsyncCommand(program=program, args=tuple(args), display=display)


def validate_paths(source: str, destination: str) -> str | None:
    """Проверить пары папок перед запуском.

    Возвращает понятный текст ошибки или ``None``, если всё в порядке.
    Помимо совпадения путей блокируются вложенные папки: rsync в таком
    случае может рекурсивно копировать папку саму в себя, а ``--delete``
    способен уничтожить исходные данные.
    """
    if not source.strip() and not destination.strip():
        return "Укажите исходную и целевую папки."
    if not source.strip():
        return "Укажите исходную папку (Откуда)."
    if not destination.strip():
        return "Укажите целевую папку (Куда)."

    source_path = Path(expand_user(source))
    destination_path = Path(expand_user(destination))

    if not source_path.exists():
        return f"Исходная папка не найдена:\n{source_path}"
    if not source_path.is_dir():
        return f"Исходный путь не является папкой:\n{source_path}"

    if not destination_path.exists():
        return f"Целевая папка не найдена:\n{destination_path}"
    if not destination_path.is_dir():
        return f"Целевой путь не является папкой:\n{destination_path}"

    try:
        source_resolved = source_path.resolve(strict=True)
        destination_resolved = destination_path.resolve(strict=True)
    except OSError as exc:
        return f"Не удалось проверить пути:\n{exc}"

    if source_resolved == destination_resolved:
        return (
            "Исходная и целевая папки совпадают:\n"
            f"{source_resolved}\n\n"
            "Выберите две разные папки."
        )

    if destination_resolved.is_relative_to(source_resolved):
        return (
            "Целевая папка находится внутри исходной:\n"
            f"{destination_resolved}\n\n"
            "Это может привести к рекурсивному копированию. "
            "Выберите папку вне исходной."
        )

    if source_resolved.is_relative_to(destination_resolved):
        return (
            "Исходная папка находится внутри целевой:\n"
            f"{source_resolved}\n\n"
            "Синхронизация с --delete может удалить исходные файлы. "
            "Выберите папку вне целевой."
        )

    return None


def describe_exit_code(code: int) -> str:
    """Короткое описание кода возврата rsync."""
    return RSYNC_EXIT_CODES.get(code, "неизвестная ошибка rsync")
