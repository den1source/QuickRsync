#!/usr/bin/env bash
# Собрать PyInstaller AppDir в Docker и упаковать его с appimagetool.
set -euo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
tool="${APPIMAGETOOL:-appimagetool}"
if ! command -v "$tool" >/dev/null; then
    printf 'Укажите исполняемый appimagetool через APPIMAGETOOL. См. README.md.\n' >&2
    exit 1
fi

arch="$(uname -m)"
case "$arch" in
    x86_64|aarch64) ;;
    *) printf 'Неподдерживаемая архитектура: %s\n' "$arch" >&2; exit 1 ;;
esac

mkdir -p "$root/dist"
stage="$(mktemp -d "$root/dist/.appimage-build.XXXXXXXX")"
trap 'rm -rf -- "$stage"' EXIT

QUICKRSYNC_BUILD_FORMAT=appdir QUICKRSYNC_DIST_DIR="$stage" "$root/build.sh"
image="QuickRsync-$arch.AppImage"
ARCH="$arch" APPIMAGE_EXTRACT_AND_RUN=1 "$tool" --no-appstream "$stage/AppDir" "$stage/$image"
chmod +x "$stage/$image"
QT_QPA_PLATFORM=offscreen "$stage/$image" --appimage-extract-and-run --self-test
mv -f -- "$stage/$image" "$root/dist/$image"
printf 'AppImage: %s\n' "$root/dist/$image"
