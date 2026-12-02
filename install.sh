#!/bin/bash
# Установка Prizma: venv + зависимости + приложение ~/Applications/Prizma.app
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
HOME_DIR="$HOME/.beatinfo"
APP="$HOME/Applications/Prizma.app"
rm -rf "$HOME/Applications/BeatInfo.app" "$HOME/Applications/Tonik.app"   # старые имена
SRC="$HOME_DIR/app"

pkill -f "beatinfo/app/app.py" 2>/dev/null || true
rm -f "$HOME_DIR/beatinfo.py" "$HOME_DIR/logic_apply.applescript"   # остатки старой версии
mkdir -p "$SRC" "$HOME/Applications"
cp -R "$DIR/beatinfo.py" "$DIR/yt.py" "$DIR/tags.py" "$DIR/app.py" "$DIR/ui.html" "$DIR/logic_apply.applescript" "$DIR/icon.png" "$DIR/fonts" "$SRC/"

echo "→ venv и зависимости (2–5 мин при первой установке)"
[ -x "$HOME_DIR/venv/bin/python" ] || python3 -m venv "$HOME_DIR/venv"
"$HOME_DIR/venv/bin/pip" install -q --upgrade pip
"$HOME_DIR/venv/bin/pip" install -q librosa soundfile pyobjc-framework-Quartz pywebview imageio-ffmpeg mutagen pillow pillow-heif
"$HOME_DIR/venv/bin/pip" install -q -U "yt-dlp[default]" deno || echo "  yt-dlp/deno: проверь интернет"
# ffmpeg для m4a и конвертации в MP3
mkdir -p "$HOME_DIR/bin"
FF="$("$HOME_DIR/venv/bin/python" -c 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())')"
ln -sf "$FF" "$HOME_DIR/bin/ffmpeg" && echo "  ffmpeg: OK"
"$HOME_DIR/venv/bin/pip" install -q essentia 2>/dev/null && echo "  essentia: OK" || echo "  essentia: пропущено (будет librosa)"

# CLI: beatinfo file.wav [--apply]
cat > "$HOME_DIR/beatinfo" <<EOF
#!/bin/bash
exec "$HOME_DIR/venv/bin/python" "$SRC/beatinfo.py" "\$@"
EOF
chmod +x "$HOME_DIR/beatinfo"
mkdir -p "$HOME/.local/bin" && ln -sf "$HOME_DIR/beatinfo" "$HOME/.local/bin/beatinfo"

echo "→ Приложение $APP"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"

# Иконка .icns
ICONSET="$(mktemp -d)/AppIcon.iconset"; mkdir -p "$ICONSET"
for s in 16 32 128 256 512; do
  sips -z $s $s "$DIR/icon.png" --out "$ICONSET/icon_${s}x${s}.png" >/dev/null
  sips -z $((s*2)) $((s*2)) "$DIR/icon.png" --out "$ICONSET/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o "$APP/Contents/Resources/AppIcon.icns"

cat > "$APP/Contents/MacOS/Prizma" <<EOF
#!/bin/bash
exec "$HOME_DIR/venv/bin/python" "$SRC/app.py" "\$@" >>"$HOME_DIR/log.txt" 2>&1
EOF
chmod +x "$APP/Contents/MacOS/Prizma"

cat > "$APP/Contents/Info.plist" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Prizma</string>
  <key>CFBundleDisplayName</key><string>Prizma</string>
  <key>CFBundleIdentifier</key><string>local.prizma.app</string>
  <key>CFBundleVersion</key><string>1.0</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>CFBundleExecutable</key><string>Prizma</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>LSMinimumSystemVersion</key><string>12.0</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>NSAppleEventsUsageDescription</key><string>Prizma выставляет темп и тональность в Logic Pro.</string>
</dict></plist>
EOF
touch "$APP"
codesign --force --deep -s - "$APP" 2>/dev/null || true

echo
echo "Готово. Запуск: open ~/Applications/Prizma.app"
open "$APP"
echo "Для кнопки «Применить в Logic» выдай доступ Prizma.app:"
echo '  open "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"'
