# -*- mode: python -*-
from PyInstaller.utils.hooks import collect_all, collect_data_files
import glob, os, sys
datas, binaries, hidden = [], [], []
for pkg in ("librosa", "essentia", "yt_dlp", "yt_dlp_ejs", "webview", "imageio_ffmpeg", "pillow_heif", "mutagen", "soundfile", "lazy_loader"):
    try:
        d, b, h = collect_all(pkg); datas += d; binaries += b; hidden += h
    except Exception as e:
        print("skip", pkg, e)
datas += [("ui.html", "."), ("icon.png", "."), ("logic_apply.applescript", "."), ("fonts", "fonts")]
deno = os.path.join(os.path.dirname(sys.executable), "deno")
if os.path.exists(deno):
    binaries += [(deno, ".")]
hidden += ["app", "beatinfo", "yt", "tags", "numpy", "scipy", "librosa", "soundfile", "essentia", "essentia.standard",
           "webview", "webview.dom", "webview.platforms.cocoa", "yt_dlp", "mutagen", "mutagen.id3", "mutagen.mp3",
           "mutagen.mp4", "mutagen.flac", "mutagen.wave", "mutagen.aiff", "PIL", "PIL.Image", "PIL.ImageOps",
           "pillow_heif", "imageio_ffmpeg", "Quartz", "AppKit", "Foundation", "objc", "http.server", "secrets", "mimetypes"]
a = Analysis(["main.py"], pathex=["."], binaries=binaries, datas=datas, hiddenimports=hidden,
             excludes=["tkinter", "matplotlib", "IPython", "pytest", "Cython"], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Prizma", console=False, strip=False, upx=False,
          target_arch="arm64")
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="Prizma")
app = BUNDLE(coll, name="Prizma.app", icon="Prizma.icns", bundle_identifier="com.kulthere.prizma",
             info_plist={"CFBundleName": "Prizma", "CFBundleDisplayName": "Prizma",
                         "CFBundleShortVersionString": "1.0.0", "CFBundleVersion": "1",
                         "NSHumanReadableCopyright": "© 2026 kultHERE. All rights reserved.",
                         "NSAppleEventsUsageDescription": "Prizma выставляет темп и тональность в Logic Pro.",
                         "LSMinimumSystemVersion": "12.0", "NSHighResolutionCapable": True})
