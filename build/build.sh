#!/bin/bash
# Сборка Prizma.app и DMG. Лог: ~/Downloads/prizma_build.txt
set -e
cd "$(dirname "$0")"
PY="$HOME/.beatinfo/venv/bin/python"
step(){ echo "[$(date +%T)] $*"; }
step "clang: $(xcrun -f clang 2>/dev/null || echo MISSING)"
step "python: $($PY --version)"
step "deps"; "$PY" -m pip install -q -U pyinstaller cython setuptools
step "cython → нативные модули"
"$PY" setup_cy.py build_ext --inplace > cy.log 2>&1 || { tail -30 cy.log; exit 1; }
ls *.so
rm -f beatinfo.py yt.py tags.py app.py beatinfo.c yt.c tags.c app.c   # исходников в сборке не остаётся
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
hdiutil create -volname "Prizma" -srcfolder dmg -ov -format ULFO Prizma-1.0.0-arm64.dmg >/dev/null
du -sh dist/Prizma.app Prizma-1.0.0-arm64.dmg
step "проверка: в бандле нет .py наших модулей"
find dist/Prizma.app -name "beatinfo.py" -o -name "app.py" -path "*Resources*" | head -3
step "BUILD OK"
