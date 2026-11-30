#!/usr/bin/env bash
# Сборка QuickRsync внутри Docker-контейнера.
# Исходники монтируются в /src только для чтения, готовый файл — в /out.
set -euo pipefail

SRC_DIR="${SRC_DIR:-/src}"
OUT_DIR="${OUT_DIR:-/out}"
WORK_DIR="${WORK_DIR:-/work}"
FORMAT="${QUICKRSYNC_BUILD_FORMAT:-onefile}"

if [[ ! -f "$SRC_DIR/main.py" ]]; then
    echo "Ошибка: не найден $SRC_DIR/main.py" >&2
    exit 1
fi

echo "==> Подготовка исходников во временной папке"
mkdir -p "$WORK_DIR"
find "$WORK_DIR" -mindepth 1 -maxdepth 1 -exec rm -rf {} +
cp -a "$SRC_DIR/main.py" "$SRC_DIR/quickrsync" "$SRC_DIR/requirements.txt" "$WORK_DIR/"
cd "$WORK_DIR"

mode=--onefile
if [[ "$FORMAT" == appdir ]]; then
    mode=--onedir
fi

echo "==> PyInstaller: $mode + windowed"
/opt/venv/bin/pyinstaller \
    --noconfirm \
    --clean \
    "$mode" \
    --windowed \
    --name quickrsync \
    --icon="$WORK_DIR/quickrsync/assets/quickrsync.svg" \
    --add-data "$WORK_DIR/quickrsync/assets:quickrsync/assets" \
    --hidden-import PySide6.QtSvg \
    --paths "$WORK_DIR" \
    --distpath "$WORK_DIR/dist" \
    --workpath "$WORK_DIR/build" \
    --specpath "$WORK_DIR" \
    main.py

echo "==> Проверка автономного бинарника"
export QT_QPA_PLATFORM=offscreen
export XDG_CONFIG_HOME="$WORK_DIR/.config"

if [[ "$FORMAT" == appdir ]]; then
    appdir="$WORK_DIR/AppDir"
    rsync_dir="$appdir/usr/lib/quickrsync-rsync"
    icon_dir="$appdir/usr/share/icons/hicolor/scalable/apps"
    mkdir -p "$rsync_dir" "$icon_dir" "$appdir/usr/bin"
    mv "$WORK_DIR/dist/quickrsync" "$appdir/usr/lib/quickrsync"
    install -m 0755 "$SRC_DIR/appimage/AppRun" "$appdir/AppRun"
    ln -s ../../AppRun "$appdir/usr/bin/quickrsync"
    install -m 0755 "$SRC_DIR/appimage/rsync-launcher" "$appdir/usr/bin/rsync"
    install -m 0755 /usr/bin/rsync "$rsync_dir/rsync"
    ldd /usr/bin/rsync > "$WORK_DIR/rsync-ldd.txt"
    if grep -q 'not found' "$WORK_DIR/rsync-ldd.txt"; then
        cat "$WORK_DIR/rsync-ldd.txt" >&2
        exit 1
    fi
    while IFS= read -r library; do
        case "${library##*/}" in
            # glibc и загрузчик должны соответствовать системе пользователя.
            libc.so.*|libm.so.*|libpthread.so.*|libdl.so.*|librt.so.*|libresolv.so.*) continue ;;
        esac
        install -m 0644 "$library" "$rsync_dir/"
    done < <(awk '$2 == "=>" && $3 ~ /^\// {print $3}' "$WORK_DIR/rsync-ldd.txt")
    sed '/^TryExec=/d' "$SRC_DIR/quickrsync.desktop" > "$appdir/quickrsync.desktop"
    install -m 0644 "$SRC_DIR/quickrsync/assets/quickrsync.svg" "$icon_dir/quickrsync.svg"
    /opt/venv/bin/python - "$icon_dir/quickrsync.svg" "$appdir/quickrsync.png" <<'PY'
import sys
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

app = QApplication([])
if not QIcon(sys.argv[1]).pixmap(256, 256).save(sys.argv[2]):
    raise SystemExit("Не удалось создать PNG для значка AppImage")
PY
    ln -s quickrsync.png "$appdir/.DirIcon"
    "$appdir/usr/bin/rsync" --version > /dev/null
    "$appdir/AppRun" --self-test
    artifact="$OUT_DIR/AppDir"
    mkdir -p "$artifact"
    cp -a "$appdir/." "$artifact/"
else
    "$WORK_DIR/dist/quickrsync" --self-test
    artifact="$OUT_DIR/quickrsync"
    install -m 0755 "$WORK_DIR/dist/quickrsync" "$artifact"
fi

if [[ -n "${HOST_UID:-}" && -n "${HOST_GID:-}" ]]; then
    chown -hR "$HOST_UID:$HOST_GID" "$artifact"
fi

echo "==> Готово: $artifact"
