# Prizma — исходники (приватно)

Закрытый репозиторий с исходным кодом Prizma. © 2026 kultHERE. Все права защищены.
Публичная страница с релизами: https://github.com/m00nku1t/prizma

## Структура
- `beatinfo.py` — анализ BPM и тональности, применение в Logic Pro
- `yt.py` — скачивание с YouTube в MP3 320 kbps
- `tags.py` — чтение и запись ID3/MP4/FLAC и обложки
- `app.py` — окно (pywebview) и локальный сервер
- `ui.src.html` — интерфейс (исходник; при сборке обфусцируется)
- `logic_apply.applescript` — UI-скриптинг Logic Pro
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
3. Сложить в одну папку: `*.py`, `build/main.py`, `ui.html`, `icon.png`, `logic_apply.applescript`, `fonts/`, `build/*`.
4. `./build/build.sh` → `Prizma-1.0.0-arm64.dmg`.

Нужен Xcode Command Line Tools, Python 3.12+.
