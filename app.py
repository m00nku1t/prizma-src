#!/usr/bin/env python3
"""Prizma — окно приложения (pywebview + WKWebView) + локальный сервер для UI и плеера."""
import json
import mimetypes
import os
import re
import secrets
import subprocess
import sys
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import webview
from webview.dom import DOMEventHandler

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beatinfo  # noqa: E402
HERE = beatinfo.RES
import tags  # noqa: E402
import daw  # noqa: E402

VERSION = "1.1.0"
RELEASES_API = "https://api.github.com/repos/m00nku1t/prizma/releases/latest"

IMAGES = ("jpg", "jpeg", "png", "webp", "heic", "gif", "bmp", "tiff")
AUDIO = ("wav", "aif", "aiff", "mp3", "m4a", "flac", "ogg", "caf", "aac", "alac", "opus", "webm", "mp4")
PLAYABLE = {".wav", ".aif", ".aiff", ".mp3", ".m4a", ".flac", ".caf", ".aac", ".mp4"}
CONFIG = Path.home() / ".beatinfo" / "config.json"
BASE_W, BASE_H = 1080, 720
window = None
TOKEN = secrets.token_urlsafe(16)
PENDING = {}
ALLOWED = {}  # id -> путь к файлу, который можно отдавать плееру
MIDS = {}  # id -> временный .mid для перетаскивания


MAC = sys.platform == "darwin"
WIN = sys.platform.startswith("win")


# ---------------- система ----------------
def reveal_file(path):
    if MAC:
        subprocess.run(["open", "-R", str(path)])
    elif WIN:
        subprocess.run(["explorer", "/select,", str(Path(path))])
    else:
        subprocess.run(["xdg-open", str(Path(path).parent)])


def open_link(url):
    import webbrowser
    webbrowser.open(url)


def clipboard(text):
    if MAC:
        clipboard(text)
    elif WIN:
        subprocess.run(["clip"], input=text.encode("utf-16"), creationflags=0x08000000)


# ---------------- настройки ----------------
def load_cfg():
    try:
        return json.loads(CONFIG.read_text())
    except Exception:
        return {}


def save_cfg(**kw):
    cfg = load_cfg()
    cfg.update(kw)
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2))
    return cfg


# ---------------- локальный сервер ----------------
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/audio":
            q = parse_qs(u.query)
            if q.get("t", [""])[0] != TOKEN or q.get("id", [""])[0] not in ALLOWED:
                return self.send_error(403)
            return self.send_file(Path(ALLOWED[q["id"][0]]))
        if u.path == "/mid":
            q = parse_qs(u.query)
            if q.get("t", [""])[0] != TOKEN or q.get("id", [""])[0] not in MIDS:
                return self.send_error(403)
            return self.send_file(Path(MIDS[q["id"][0]]))
        rel = Path(u.path.lstrip("/") or "ui.html")
        if rel.is_absolute() or ".." in rel.parts:
            return self.send_error(403)
        f = HERE / rel   # без resolve: внутри .app ресурсы — символические ссылки
        if not f.is_file():
            return self.send_error(404)
        self.send_file(f)

    def send_file(self, f):
        size = f.stat().st_size
        ctype = mimetypes.guess_type(str(f))[0] or "application/octet-stream"
        rng = self.headers.get("Range")
        start, end = 0, size - 1
        if rng and rng.startswith("bytes="):
            a, _, b = rng[6:].partition("-")
            start = int(a) if a else max(0, size - int(b))
            end = int(b) if a and b else size - 1
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        else:
            self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            with open(f, "rb") as fh:
                fh.seek(start)
                left = end - start + 1
                while left > 0:
                    chunk = fh.read(min(256 * 1024, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass


def start_server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv.server_address[1]


def audio_url(path):
    """Ссылка для <audio>. Форматы, которые WebKit не играет, конвертируются в WAV."""
    p = Path(path)
    if p.suffix.lower() not in PLAYABLE:
        p = beatinfo.to_wav(p)
    aid = secrets.token_hex(6)
    ALLOWED.clear()
    ALLOWED[aid] = str(p)
    return f"/audio?id={aid}&t={TOKEN}"


# ---------------- API для интерфейса ----------------
class Api:
    def get_config(self):
        import yt
        cfg = load_cfg()
        d = str(yt.save_dir())
        return {"folder": d, "folder_name": Path(d).name, "zoom": cfg.get("zoom", 1.0), "version": VERSION,
                "platform": "mac" if MAC else "win" if WIN else "linux"}

    def pick_file(self):
        types = ("Аудио (" + ";".join(f"*.{e}" for e in AUDIO) + ")",)
        res = window.create_file_dialog(webview.FileDialog.OPEN, file_types=types)
        return res[0] if res else None

    def pick_folder(self):
        import yt
        res = window.create_file_dialog(webview.FileDialog.FOLDER, directory=str(yt.save_dir()))
        if not res:
            return None
        d = res[0] if isinstance(res, (list, tuple)) else res
        save_cfg(folder=d)
        return {"folder": d, "folder_name": Path(d).name}

    def set_zoom(self, z):
        z = max(0.8, min(1.4, round(float(z), 2)))
        save_cfg(zoom=z)
        try:
            window.resize(int(BASE_W * z), int(BASE_H * z))
        except Exception:
            pass
        return z

    def analyze(self, path, lo, hi, source="file"):
        try:
            data = beatinfo.analyze(path, float(lo), float(hi))
            try:
                data["audio"] = audio_url(path)
            except Exception:
                data["audio"] = None
            try:
                daw.history_add(str(path), data["bpm"], daw.key_tag(data["root"], data["minor"]), data["camelot"], source)
            except Exception:
                traceback.print_exc()
            return {"ok": True, "data": data}
        except Exception as e:
            traceback.print_exc()
            return {"ok": False, "error": str(e)}

    # ---------- DAW ----------
    def drag_mid(self, path, bpm, root, minor):
        if not MAC:
            return {"ok": False, "error": "nodrag"}
        try:
            daw.start_drag(daw.temp_mid(path, float(bpm), root, bool(minor)))
            return {"ok": True}
        except Exception as e:
            traceback.print_exc()
            return {"ok": False, "error": str(e)}

    def mid_url(self, path, bpm, root, minor):
        """Для перетаскивания в Windows: ссылка на временный .mid (DownloadURL)."""
        out = daw.temp_mid(path, float(bpm), root, bool(minor))
        aid = "m" + secrets.token_hex(6)
        MIDS[aid] = out
        return {"url": f"/mid?id={aid}&t={TOKEN}", "name": Path(out).name}

    def save_mid(self, path, bpm, root, minor):
        try:
            out = daw.save_mid_near(path, float(bpm), root, bool(minor))
            reveal_file(out)
            return {"ok": True, "path": out, "name": Path(out).name}
        except PermissionError:
            return {"ok": False, "error": "Нет прав на запись в папку с битом"}
        except Exception as e:
            traceback.print_exc()
            return {"ok": False, "error": str(e)}

    def sign_file(self, path, bpm, root, minor):
        try:
            r = daw.sign(path, float(bpm), root, bool(minor))
            try:
                r["audio"] = audio_url(r["path"])
            except Exception:
                r["audio"] = None
            return {"ok": True, **r}
        except PermissionError:
            return {"ok": False, "error": "Файл защищён от записи. Проверь права доступа к нему."}
        except Exception as e:
            traceback.print_exc()
            return {"ok": False, "error": str(e)}

    # ---------- история ----------
    def history(self):
        return daw.history_list()

    def history_remove(self, path):
        daw.history_remove(path)
        return True

    def history_clear(self):
        daw.history_clear()
        return True

    # ---------- обновления ----------
    def check_update(self):
        import urllib.request
        try:
            req = urllib.request.Request(RELEASES_API, headers={"Accept": "application/vnd.github+json", "User-Agent": "Prizma/" + VERSION})
            with urllib.request.urlopen(req, timeout=6) as r:
                j = json.loads(r.read().decode())
            tag = str(j.get("tag_name", "")).lstrip("vV")
            ver = lambda v: tuple(int(x) for x in re.findall(r"\d+", v)[:3])
            return {"new": bool(tag) and ver(tag) > ver(VERSION), "version": tag, "url": j.get("html_url")}
        except Exception:
            return {"new": False}

    def open_url(self, url):
        if str(url).startswith("https://github.com/m00nku1t/"):
            open_link(url)
        return True

    def yt_download(self, url):
        import yt

        def prog(pct, stage, title=""):
            try:
                window.evaluate_js(f"onYtProgress({pct}, {json.dumps(stage)}, {json.dumps(title)})")
            except Exception:
                pass
        try:
            return {"ok": True, "path": yt.download(url, prog)}
        except Exception as e:
            traceback.print_exc()
            return {"ok": False, "error": str(e)}

    def reveal(self, path):
        reveal_file(path)
        return True

    # ---------- теги ----------
    def tags_read(self, path):
        try:
            return {"ok": True, "data": tags.read(path)}
        except Exception as e:
            traceback.print_exc()
            return {"ok": False, "error": "Не удалось прочитать теги: " + str(e)}

    def cover_pick(self):
        types = ("Изображения (" + ";".join(f"*.{e}" for e in IMAGES) + ")",)
        res = window.create_file_dialog(webview.FileDialog.OPEN, file_types=types)
        return self.cover_from(res[0]) if res else None

    def cover_from(self, img_path):
        try:
            data, url = tags.prepare_cover(img_path)
            PENDING["cover"] = data
            return {"ok": True, "url": url}
        except Exception as e:
            return {"ok": False, "error": "Не удалось открыть изображение. Подойдут JPG, PNG, WEBP или HEIC."}

    def tags_write(self, path, data, cover_changed, remove_cover):
        try:
            cover = PENDING.pop("cover", None) if cover_changed else None
            return {"ok": True, "data": tags.write(path, data, cover=cover, remove_cover=bool(remove_cover))}
        except PermissionError:
            return {"ok": False, "error": "Файл защищён от записи. Проверь права доступа к нему."}
        except Exception as e:
            traceback.print_exc()
            return {"ok": False, "error": str(e)}

    def copy(self, text):
        clipboard(text)
        return True


def on_drop(e):
    files = e.get("dataTransfer", {}).get("files", [])
    for f in files:
        p = f.get("pywebviewFullPath")
        ext = p.lower().rsplit(".", 1)[-1] if p else ""
        if ext in AUDIO:
            window.evaluate_js(f"onDropped({json.dumps(p)})")
            return
        if ext in IMAGES:
            window.evaluate_js(f"onImageDropped({json.dumps(p)})")
            return


def bind(win):
    win.dom.document.events.dragover += DOMEventHandler(lambda e: None, True, True)
    win.dom.document.events.drop += DOMEventHandler(on_drop, True, True)
    if len(sys.argv) > 1 and Path(sys.argv[1]).exists():
        threading.Timer(0.8, lambda: win.evaluate_js(f"onDropped({json.dumps(sys.argv[1])})")).start()


def mac_branding():
    """Имя и иконка в Dock/меню вместо «Python»."""
    if not MAC:
        return
    try:
        from Foundation import NSBundle
        from AppKit import NSApplication, NSImage
        info = NSBundle.mainBundle().localizedInfoDictionary() or NSBundle.mainBundle().infoDictionary()
        info["CFBundleName"] = "Prizma"
        icon = HERE / "icon.png"
        if icon.exists():
            NSApplication.sharedApplication().setApplicationIconImage_(
                NSImage.alloc().initWithContentsOfFile_(str(icon)))
    except Exception:
        pass


def main():
    global window
    os.environ["PATH"] = os.pathsep.join([str(beatinfo.RES), str(Path(sys.executable).parent),
                                          str(Path.home() / ".beatinfo" / "bin"), os.environ.get("PATH", "")])
    mac_branding()
    port = start_server()
    z = load_cfg().get("zoom", 1.0)
    window = webview.create_window(
        "Prizma", f"http://127.0.0.1:{port}/ui.html", js_api=Api(),
        width=int(BASE_W * z), height=int(BASE_H * z), min_size=(880, 600), background_color="#0d1014",
    )
    webview.start(bind, window)


if __name__ == "__main__":
    main()
