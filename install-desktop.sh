#!/usr/bin/env bash
# Установить QuickRsync и значок для текущего пользователя.
set -euo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
source_bin="${1:-$ROOT_DIR/dist/quickrsync}"
if [[ ! -f "$source_bin" || ! -x "$source_bin" ]]; then
    printf 'Файл не найден или не исполняемый: %s\nСоберите dist/quickrsync или передайте путь к исполняемому AppImage.\n' "$source_bin" >&2
    exit 1
fi

data_dir="${XDG_DATA_HOME:-$HOME/.local/share}"
if [[ "$data_dir" != /* ]]; then
    data_dir="$HOME/.local/share"
fi
bin="$HOME/.local/bin/quickrsync"
applications_dir="$data_dir/applications"
icon="$data_dir/icons/hicolor/scalable/apps/quickrsync.svg"
desktop="$applications_dir/quickrsync.desktop"

mkdir -p -- "$(dirname -- "$bin")" "$applications_dir" "$(dirname -- "$icon")"
if [[ ! "$source_bin" -ef "$bin" ]]; then
    install -m 0755 -- "$source_bin" "$bin"
fi
install -m 0644 -- "$ROOT_DIR/quickrsync/assets/quickrsync.svg" "$icon"

desktop_string() {
    local value="${1//\\/\\\\}"
    value="${value//$'\n'/\\n}"
    value="${value//$'\r'/\\r}"
    value="${value//$'\t'/\\t}"
    printf '%s' "$value"
}

# Exec использует отдельные правила для кавычек и кодов с символом %.
exec_path="${bin//%/%%}"
exec_path="${exec_path//\\/\\\\}"
exec_path="${exec_path//\"/\\\"}"
exec_path="${exec_path//\$/\\\$}"
exec_path="${exec_path//\`/\\\`}"

desktop_tmp="$(mktemp "$applications_dir/.quickrsync.XXXXXX")"
trap 'rm -f -- "$desktop_tmp"' EXIT
while IFS= read -r line; do
    case "$line" in
        Exec=*) printf 'Exec=/usr/bin/env %s\n' "$(desktop_string "\"$exec_path\"")" ;;
        TryExec=*) printf 'TryExec=%s\n' "$(desktop_string "$bin")" ;;
        *) printf '%s\n' "$line" ;;
    esac
done < "$ROOT_DIR/quickrsync.desktop" > "$desktop_tmp"
chmod 0644 -- "$desktop_tmp"
mv -fT -- "$desktop_tmp" "$desktop"

# Nautilus может показывать значок и у самого ELF через метаданные GVfs.
if command -v gio >/dev/null; then
    icon_uri="$(LC_ALL=C gio info -a standard::type "$icon" 2>/dev/null | sed -n 's/^uri: //p')" || icon_uri=""
    if [[ "$icon_uri" == file://* ]]; then
        gio set -t string "$bin" metadata::custom-icon "$icon_uri" 2>/dev/null || true
    fi
fi

printf 'QuickRsync установлен: %s\nЯрлык в меню приложений: %s\n' "$bin" "$desktop"
