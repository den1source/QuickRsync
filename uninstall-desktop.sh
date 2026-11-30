#!/usr/bin/env bash
# Удалить QuickRsync, установленный install-desktop.sh для текущего пользователя.
set -euo pipefail

data_dir="${XDG_DATA_HOME:-$HOME/.local/share}"
if [[ "$data_dir" != /* ]]; then
    data_dir="$HOME/.local/share"
fi

bin="$HOME/.local/bin/quickrsync"
desktop="$data_dir/applications/quickrsync.desktop"
icon="$data_dir/icons/hicolor/scalable/apps/quickrsync.svg"

# Значок ELF в Nautilus хранится отдельно, в метаданных GVfs.
if [[ -f "$bin" && ! -L "$bin" ]] && command -v gio >/dev/null; then
    gio set --delete -- "$bin" metadata::custom-icon 2>/dev/null || true
fi

rm -f -- "$bin" "$desktop" "$icon"
printf 'QuickRsync удалён из пользовательских каталогов. Настройки сохранены.\n'
