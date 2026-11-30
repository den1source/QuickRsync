#!/usr/bin/env bash
# Собрать автономный quickrsync через PyInstaller в Docker.
set -euo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

DOCKER="${DOCKER:-docker}"
IMAGE="${QUICKRSYNC_BUILD_IMAGE:-quickrsync-builder:latest}"
DIST_DIR="${QUICKRSYNC_DIST_DIR:-$ROOT_DIR/dist}"
FORMAT="${QUICKRSYNC_BUILD_FORMAT:-onefile}"
BIN="$DIST_DIR/quickrsync"
if [[ "$FORMAT" == appdir ]]; then
    BIN="$DIST_DIR/AppDir/AppRun"
elif [[ "$FORMAT" != onefile ]]; then
    printf 'Неизвестный формат сборки: %s\n' "$FORMAT" >&2
    exit 1
fi

if ! command -v "${DOCKER%% *}" >/dev/null 2>&1; then
    echo "Ошибка: Docker не найден. Установите Docker Engine и повторите." >&2
    exit 1
fi

if ! $DOCKER info >/dev/null 2>&1; then
    cat >&2 <<'EOF'
Ошибка: нет доступа к Docker daemon.

Если Docker установлен, добавьте пользователя в группу docker:
  sudo usermod -aG docker "$USER"
  newgrp docker

Либо запустите сборку через sudo, не запуская сам скрипт от root:
  DOCKER="sudo docker" ./build.sh
EOF
    exit 1
fi

echo "==> Сборка Docker-образа $IMAGE"
$DOCKER build --pull -f Dockerfile.build -t "$IMAGE" .

mkdir -p "$DIST_DIR"
DIST_DIR="$(cd -- "$DIST_DIR" && pwd)"

echo "==> Сборка quickrsync внутри контейнера"
$DOCKER run --rm \
    -v "$ROOT_DIR:/src:ro" \
    -v "$DIST_DIR:/out" \
    -e HOST_UID="$(id -u)" \
    -e HOST_GID="$(id -g)" \
    -e QUICKRSYNC_BUILD_FORMAT="$FORMAT" \
    "$IMAGE"

if [[ ! -x "$BIN" ]]; then
    echo "Ошибка: после сборки не найден $BIN" >&2
    exit 1
fi

echo
echo "Готово: $BIN"
echo "Запуск: $BIN"
