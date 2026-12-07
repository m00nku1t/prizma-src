# -*- mode: python -*-
# Prizma для Windows (x64). Собирается в GitHub Actions: .github/workflows/windows.yml
from PyInstaller.utils.hooks import collect_all
import os, sys
datas, binaries, hidden = [], [], []
for pkg in ("librosa", "yt_dlp", "yt_dlp_ejs", "webview", "imageio_ffmpeg", "pillow_heif", "mutagen",
            "soundfile", "lazy_loader", "clr_loader", "pythonnet"):
    try:
        d, b, h = collect_all(pkg); datas += d; binaries += b; hidden += h
    except Exception as e:
        print("skip", pkg, e)
datas += [("ui.html", "."), ("icon.png", "."), ("fonts", "fonts")]
deno = os.path.join(os.path.dirname(sys.executable), "deno.exe")
if os.path.exists(deno):
    binaries += [(deno, ".")]
hidden += ["app", "beatinfo", "yt", "tags", "daw", "json", "re", "struct", "urllib.request", "ssl", "webbrowser",
           "numpy", "scipy", "librosa", "soundfile", "webview", "webview.dom", "webview.platforms.edgechromium",
           "webview.platforms.winforms", "clr", "yt_dlp", "mutagen", "mutagen.id3", "mutagen.mp3", "mutagen.mp4",
           "mutagen.flac", "mutagen.wave", "mutagen.aiff", "PIL", "PIL.Image", "PIL.ImageOps", "pillow_heif",
           "imageio_ffmpeg", "http.server", "secrets", "mimetypes"]
a = Analysis(["main.py"], pathex=["."], binaries=binaries, datas=datas, hiddenimports=hidden,
             excludes=["tkinter", "matplotlib", "IPython", "pytest", "Cython", "essentia", "objc", "AppKit", "Foundation", "dragsrc"],
             noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Prizma", console=False, strip=False, upx=False,
          icon="Prizma.ico", version="version.txt")
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="Prizma")
