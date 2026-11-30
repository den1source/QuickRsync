"""Текущая цветовая схема Linux: XDG Portal, GNOME и Qt."""

from __future__ import annotations

import os
import sys

from PySide6.QtCore import (
    QIODevice, QObject, QProcess, Qt, QTimer, Signal, Slot, SLOT,
)
from PySide6.QtDBus import (
    QDBus, QDBusConnection, QDBusMessage, QDBusServiceWatcher, QDBusVariant,
)
from PySide6.QtGui import QStyleHints

from ..core.runtime import qt_system_environment


_PORTAL = "org.freedesktop.portal.Desktop"
_PORTAL_PATH = "/org/freedesktop/portal/desktop"
_SETTINGS = "org.freedesktop.portal.Settings"
_NAMESPACE = "org.freedesktop.appearance"
_KEY = "color-scheme"
_GNOME_SETTINGS = ("org.gnome.desktop.interface", _KEY)


def _portal_scheme(value: object) -> bool | None:
    while isinstance(value, QDBusVariant):
        value = value.variant()
    if value == 1:
        return True
    if value == 2:
        return False
    return None  # 0 означает отсутствие предпочтения.


def _gnome_scheme(value: bytes) -> bool | None:
    return {b"prefer-dark": True, b"prefer-light": False}.get(value.strip().strip(b"'"))


class SystemTheme(QObject):
    changed = Signal()

    def __init__(self, hints: QStyleHints, parent: QObject) -> None:
        super().__init__(parent)
        self._hints = hints
        self._portal_dark: bool | None = None
        self._gnome_dark: bool | None = None
        self._gnome_monitor: QProcess | None = None
        self._hints.colorSchemeChanged.connect(self._qt_changed)

        if sys.platform.startswith("linux"):
            self._bus = QDBusConnection.sessionBus()
            if self._bus.isConnected():
                self._bus.connect(
                    _PORTAL, _PORTAL_PATH, _SETTINGS, "SettingChanged",
                    self, SLOT("_setting_changed(QString,QString,QDBusVariant)"),
                )
                self._watcher = QDBusServiceWatcher(
                    _PORTAL, self._bus, QDBusServiceWatcher.WatchModeFlag.WatchForOwnerChange,
                    self,
                )
                self._watcher.serviceOwnerChanged.connect(self._portal_owner_changed)
                self._portal_dark = self._read_portal()
            if "gnome" in os.environ.get("XDG_CURRENT_DESKTOP", "").lower():
                self._watch_gnome()

    @property
    def dark(self) -> bool:
        if self._portal_dark is not None:
            return self._portal_dark
        if self._gnome_dark is not None:
            return self._gnome_dark
        return self._hints.colorScheme() == Qt.ColorScheme.Dark

    def _read_portal(self) -> bool | None:
        request = QDBusMessage.createMethodCall(_PORTAL, _PORTAL_PATH, _SETTINGS, "Read")
        request.setArguments([_NAMESPACE, _KEY])
        reply = self._bus.call(request, QDBus.CallMode.Block, 350)
        if reply.type() == QDBusMessage.MessageType.ReplyMessage and reply.arguments():
            return _portal_scheme(reply.arguments()[0])
        return None

    @Slot(str, str, QDBusVariant)
    def _setting_changed(self, namespace: str, key: str, value: QDBusVariant) -> None:
        if (namespace, key) == (_NAMESPACE, _KEY):
            self._portal_dark = _portal_scheme(value)
            self.changed.emit()

    @Slot(str, str, str)
    def _portal_owner_changed(self, _service: str, _previous: str, owner: str) -> None:
        self._portal_dark = self._read_portal() if owner else None
        self.changed.emit()

    def _qt_changed(self, _scheme: Qt.ColorScheme) -> None:
        QTimer.singleShot(0, self.changed.emit)

    def _watch_gnome(self) -> None:
        reader = self._gsettings_process()
        reader.start("gsettings", ["get", *_GNOME_SETTINGS], QIODevice.OpenModeFlag.ReadOnly)
        available = reader.waitForFinished(350) and reader.exitCode() == 0
        if available:
            self._gnome_dark = _gnome_scheme(bytes(reader.readAllStandardOutput()))
        self._stop_process(reader)
        reader.deleteLater()
        if not available:
            return

        self._gnome_monitor = self._gsettings_process()
        self._gnome_monitor.readyReadStandardOutput.connect(self._gnome_changed)
        self._gnome_monitor.finished.connect(self._gnome_stopped)
        self._gnome_monitor.start(
            "gsettings", ["monitor", *_GNOME_SETTINGS], QIODevice.OpenModeFlag.ReadOnly
        )

    def _gsettings_process(self) -> QProcess:
        process = QProcess(self)
        process.setStandardErrorFile(QProcess.nullDevice())
        process.setProcessEnvironment(qt_system_environment())
        return process

    def _gnome_changed(self) -> None:
        monitor = self._gnome_monitor
        while monitor is not None and monitor.canReadLine():
            _, _, value = bytes(monitor.readLine()).partition(b":")
            self._gnome_dark = _gnome_scheme(value)
        self.changed.emit()

    def _gnome_stopped(self) -> None:
        self._gnome_dark = None
        self.changed.emit()

    def stop(self) -> None:
        monitor = self._gnome_monitor
        if monitor is not None:
            self._gnome_monitor = None
            monitor.readyReadStandardOutput.disconnect(self._gnome_changed)
            monitor.finished.disconnect(self._gnome_stopped)
            self._stop_process(monitor)
            monitor.deleteLater()

    @staticmethod
    def _stop_process(process: QProcess) -> None:
        if process.state() != QProcess.ProcessState.NotRunning:
            process.kill()
            process.waitForFinished(100)
