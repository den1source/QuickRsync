# QuickRsync

Графическое приложение на PySide6 для синхронизации содержимого двух локальных папок через `rsync`. Светлая и тёмная темы переключаются вместе с системной.

![QuickRsync в светлой теме](docs/screenshot-light.png)

<details>
<summary>Тёмная тема</summary>

![QuickRsync в тёмной теме](docs/screenshot-dark.png)

</details>

## Запуск AppImage

Скачайте `QuickRsync-x86_64.AppImage` и выполните:

```bash
chmod +x QuickRsync-x86_64.AppImage
./QuickRsync-x86_64.AppImage
```

Нужен Linux с glibc 2.35 или новее. Python и `rsync` уже внутри. Если FUSE недоступен, добавьте к команде запуска `--appimage-extract-and-run`.

## Как пользоваться

1. Укажите папки **Откуда** и **Куда**.
2. В карточке **Команда → Параметры** можно включить тестовый режим, показ прогресса или `--delete`. Предпросмотр команды обновляется сразу.
3. Нажмите **Запустить тест** или **Запустить синхронизацию**. Результат появится в журнале.

`--delete` удаляет из целевой папки файлы, которых нет в исходной. Перед запуском проверьте результат в тестовом режиме.

## Сборка AppImage

Нужны Docker и [appimagetool](https://github.com/AppImage/appimagetool/releases) для вашей архитектуры (`x86_64` или `aarch64`). Сделайте `appimagetool` исполняемым и укажите путь к нему:

```bash
chmod +x "/путь/к/appimagetool"
APPIMAGETOOL="/путь/к/appimagetool" ./build-appimage.sh
```

Готовый файл появится в `dist/`.

## Запуск из исходников

Установите системный `rsync`, затем выполните:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m quickrsync
```

### Сборка бинарника без Docker

В том же виртуальном окружении выполните из каталога проекта:

```bash
.venv/bin/python -m pip install 'pyinstaller>=6.6,<7'
.venv/bin/python -m PyInstaller --onefile --windowed --name quickrsync \
  --add-data "quickrsync/assets:quickrsync/assets" \
  --hidden-import PySide6.QtSvg main.py
./dist/quickrsync
```

Получится обычный Linux-бинарник, которому нужен системный `rsync`. Для переносимой сборки используйте AppImage.

## Добавление в меню приложений

Из каталога проекта выполните одну из команд:

```bash
./install-desktop.sh                                  # для dist/quickrsync
./install-desktop.sh ./dist/QuickRsync-x86_64.AppImage  # для AppImage
```

Скрипт установит пользовательскую копию приложения, ярлык и значок без `sudo`. Чтобы удалить их, выполните `./uninstall-desktop.sh`. Настройки и исходная сборка сохранятся.
