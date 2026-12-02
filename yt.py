"""Скачивание аудио с YouTube в MP3 320 kbps (yt-dlp + ffmpeg)."""
import os
import re
from pathlib import Path

import beatinfo

YT_RE = re.compile(r"^(https?://)?((www|m|music)\.)?(youtube\.com|youtu\.be)/", re.I)


def save_dir():
    import json
    try:
        f = json.loads((Path.home() / ".beatinfo" / "config.json").read_text()).get("folder") or ""
        d = Path(f).expanduser()
        if f and d.is_absolute() and d.is_dir() and os.access(d, os.W_OK):
            return d
    except Exception:
        pass
    for d in (Path.home() / "Downloads" / "beats", Path.home() / "Music" / "Prizma"):
        if d.exists():
            return d
    d = Path.home() / "Music" / "Prizma"
    d.mkdir(parents=True, exist_ok=True)
    return d


def is_youtube(url):
    return bool(YT_RE.match(url.strip()))


def download(url, on_progress=None):
    """Возвращает путь к готовому MP3. on_progress(pct: float 0..100, stage: str)."""
    import yt_dlp

    url = url.strip()
    if not is_youtube(url):
        raise RuntimeError("Это не ссылка на YouTube. Скопируй адрес видео из браузера.")
    ff = beatinfo.find_ffmpeg()
    if not ff:
        raise RuntimeError("Не найден ffmpeg. Переустанови Prizma через install.sh.")

    # yt-dlp ищет JS-рантайм (deno) в PATH — добавляем bin из venv
    venv_bin = str(Path(os.sys.executable).parent)
    os.environ["PATH"] = os.pathsep.join([str(beatinfo.RES), venv_bin, os.environ.get("PATH", "")])

    out_dir = save_dir().resolve()
    os.chdir(out_dir)  # на случай относительных путей у постпроцессоров
    result = {}
    if on_progress:
        on_progress(0, "start", "")

    def hook(d):
        if not on_progress:
            return
        title = (d.get("info_dict") or {}).get("title", "")
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            pct = d.get("downloaded_bytes", 0) / total * 90 if total else 0
            on_progress(round(pct, 1), "download", title)
        elif d["status"] == "finished":
            on_progress(92, "convert", title)

    def pp_hook(d):
        if d.get("status") == "finished" and d.get("postprocessor") in ("ExtractAudio", "MoveFiles"):
            fp = d.get("info_dict", {}).get("filepath")
            if fp:
                result["path"] = fp

    opts = {
        "format": "bestaudio/best",
        "outtmpl": "%(title).150B.%(ext)s",
        "paths": {"home": str(out_dir), "temp": str(out_dir)},
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "restrictfilenames": False,
        "windowsfilenames": True,
        "ffmpeg_location": str(Path(ff).parent) if Path(ff).name == "ffmpeg" else ff,
        "writethumbnail": True,
        "postprocessors": [
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "320"},
            {"key": "FFmpegThumbnailsConvertor", "format": "jpg", "when": "before_dl"},
            {"key": "FFmpegMetadata"},
            {"key": "EmbedThumbnail"},
        ],
        "progress_hooks": [hook],
        "postprocessor_hooks": [pp_hook],
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
    except yt_dlp.utils.DownloadError as e:
        msg = str(e)
        print("yt-dlp:", msg, file=os.sys.stderr, flush=True)
        if "Private" in msg or "unavailable" in msg.lower():
            raise RuntimeError("Видео недоступно: оно приватное или удалено.")
        if "Sign in" in msg or "age" in msg.lower():
            raise RuntimeError("YouTube требует вход в аккаунт для этого видео. Скачать не получится.")
        raise RuntimeError("Не удалось скачать. Проверь ссылку и интернет, затем попробуй снова.")

    path = result.get("path")
    if not path:
        base = Path(ydl.prepare_filename(info)).with_suffix(".mp3")
        path = str(base)
    if not Path(path).exists():
        raise RuntimeError("Файл скачался, но MP3 не найден. Попробуй ещё раз.")
    square_cover(path)
    if on_progress:
        on_progress(100, "done", Path(path).stem)
    return path


def square_cover(path):
    """Превью YouTube 16:9 → квадратная обложка по центру."""
    try:
        import tempfile
        import tags
        from mutagen.mp3 import MP3
        f = MP3(path)
        pics = f.tags.getall("APIC") if f.tags else []
        if not pics:
            return
        tmp = Path(tempfile.mkdtemp()) / "c.jpg"
        tmp.write_bytes(pics[0].data)
        data, _ = tags.prepare_cover(tmp)
        tags.write(path, tags.read(path), cover=data)
    except Exception as e:
        print("cover:", e, file=os.sys.stderr)
