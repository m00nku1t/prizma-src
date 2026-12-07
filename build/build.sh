#!/bin/bash
# Сборка Prizma.app и DMG. Лог: ~/Downloads/prizma_build.txt
set -e
cd "$(dirname "$0")"
PY="$HOME/.beatinfo/venv/bin/python"
if ! "$PY" -c "import sys" >/dev/null 2>&1; then
  echo "[$(date +%T)] окружение сломано или отсутствует"
  [ -f "$HOME/.beatinfo/venv/pyvenv.cfg" ] && cat "$HOME/.beatinfo/venv/pyvenv.cfg"
  BASE=""
  for c in $HOME/.homebrew/bin/python3.12 $HOME/.homebrew/bin/python3.11 $HOME/.homebrew/bin/python3.13 /opt/homebrew/bin/python3.12 /opt/homebrew/bin/python3.11 /opt/homebrew/bin/python3.13 /usr/local/bin/python3.12 /usr/local/bin/python3.11; do
    [ -x "$c" ] && "$c" -c "import sys" 2>/dev/null && { BASE="$c"; break; }; done
  rm -rf "$HOME/.beatinfo/venv"
  if [ -n "$BASE" ]; then
    echo "[$(date +%T)] python: $BASE"; "$BASE" -m venv "$HOME/.beatinfo/venv"
  else
    echo "[$(date +%T)] ставлю Python 3.12 через uv"
    UV="$HOME/.local/bin/uv"
    [ -x "$UV" ] || curl -LsSf https://astral.sh/uv/install.sh | env UV_NO_MODIFY_PATH=1 sh
    "$UV" venv --seed --python 3.12 "$HOME/.beatinfo/venv"
  fi
  "$PY" -m pip install -q -U pip
  "$PY" -m pip install -q librosa soundfile pyobjc-framework-Quartz pyobjc-framework-Cocoa pywebview imageio-ffmpeg mutagen pillow pillow-heif "yt-dlp[default]" deno essentia || { echo "PIP FAIL"; exit 1; }
  ln -sf "$("$PY" -c 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())')" "$HOME/.beatinfo/bin/ffmpeg" 2>/dev/null || true
fi
step(){ echo "[$(date +%T)] $*"; }
step "clang: $(xcrun -f clang 2>/dev/null || echo MISSING)"
step "python: $($PY --version)"
step "deps"; "$PY" -m pip install -q -U pyinstaller cython setuptools
step "cython → нативные модули"
"$PY" setup_cy.py build_ext --inplace > cy.log 2>&1 || { tail -30 cy.log; exit 1; }
ls *.so
rm -f beatinfo.py yt.py tags.py daw.py app.py beatinfo.c yt.c tags.c daw.c app.c   # исходников в сборке не остаётся
step "иконка"
IS=Prizma.iconset; rm -rf $IS; mkdir $IS
for s in 16 32 128 256 512; do sips -z $s $s icon.png --out $IS/icon_${s}x${s}.png >/dev/null; sips -z $((s*2)) $((s*2)) icon.png --out $IS/icon_${s}x${s}@2x.png >/dev/null; done
iconutil -c icns $IS -o Prizma.icns
step "pyinstaller"
"$PY" -m PyInstaller --noconfirm --clean prizma.spec > pyi.log 2>&1 || { tail -40 pyi.log; exit 1; }
step "подпись (ad-hoc)"
codesign --force --deep -s - dist/Prizma.app
step "dmg"
rm -rf dmg && mkdir dmg && cp -R dist/Prizma.app dmg/ && ln -s /Applications dmg/Applications
hdiutil create -volname "Prizma" -srcfolder dmg -ov -format ULFO Prizma-1.1.0-arm64.dmg >/dev/null
du -sh dist/Prizma.app Prizma-1.1.0-arm64.dmg
step "проверка: в бандле нет .py наших модулей"
find dist/Prizma.app -name "beatinfo.py" -o -name "app.py" -path "*Resources*" | head -3
step "BUILD OK"
