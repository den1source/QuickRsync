"""Окружение системных процессов при запуске из PyInstaller."""

import os
import sys


def system_environment() -> dict[str, str]:
    env = dict(os.environ)
    if getattr(sys, "frozen", False):
        # gsettings и системный rsync не должны загружать библиотеки PyInstaller.
        if "LD_LIBRARY_PATH_ORIG" in env:
            env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
        else:
            env.pop("LD_LIBRARY_PATH", None)
    return env


def qt_system_environment():
    from PySide6.QtCore import QProcessEnvironment

    env = QProcessEnvironment()
    for key, value in system_environment().items():
        env.insert(key, value)
    return env
