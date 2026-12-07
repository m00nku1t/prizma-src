# Prizma — исходники (приватно)

Закрытый репозиторий с исходным кодом Prizma. © 2026 kultHERE. Все права защищены.
Публичная страница с релизами: https://github.com/m00nku1t/prizma

## Структура
- `beatinfo.py` — анализ BPM и тональности
- `daw.py` — MIDI с темпом и тональностью, подпись файла, история, перетаскивание в DAW
- `dragsrc.py` — источник перетаскивания macOS (чистый Python, не компилируется)
- `yt.py` — скачивание с YouTube в MP3 320 kbps
- `tags.py` — чтение и запись ID3/MP4/FLAC и обложки
- `app.py` — окно (pywebview) и локальный сервер
- `ui.src.html` — интерфейс (исходник; при сборке обфусцируется)
- `install.sh` — установка dev-версии через venv (без сборки)
- `build/` — сборка релиза:
  - `main.py` — точка входа для бандла
  - `obfuscate.js` — обфускация ui.html (javascript-obfuscator + html-minifier)
  - `setup_cy.py` — Cython-компиляция .py → .so
  - `prizma.spec` — PyInstaller
  - `build.sh` — весь процесс: Cython → PyInstaller → ad-hoc подпись → DMG

## Сборка релиза (Apple Silicon)
1. Установить dev-версию: `./install.sh` (создаёт ~/.beatinfo/venv со всеми зависимостями).
2. Прогнать обфускацию UI: `node build/obfuscate.js ui.src.html build/ui.html`.
3. Сложить в одну папку: `*.py`, `build/main.py`, `ui.html`, `icon.png`, `fonts/`, `build/*`.
4. `./build/build.sh` → `Prizma-1.1.0-arm64.dmg` (если окружения нет, скрипт создаст его сам).

## Сборка для Windows
GitHub Actions → **Windows build** (`.github/workflows/windows.yml`), запускается сам при пуше в main (код, UI, build/) или вручную.
На выходе артефакт: `Prizma-1.1.0-windows-x64.zip` и установщик `…-setup.exe`.
На Windows нет Essentia — тональность определяется librosa (точность ниже).

Нужен Xcode Command Line Tools, Python 3.12+.
