"""Чтение и запись тегов (ID3 / MP4 / FLAC) и обложки."""
import base64
import io
from pathlib import Path

FIELDS = ("title", "artist", "album", "album_artist", "producer", "genre",
          "year", "track", "bpm", "key", "comment")

# ID3 (MP3, WAV, AIFF)
ID3_MAP = {"title": "TIT2", "artist": "TPE1", "album": "TALB", "album_artist": "TPE2",
           "genre": "TCON", "year": "TDRC", "track": "TRCK", "bpm": "TBPM", "key": "TKEY"}
# MP4 (M4A, AAC, MP4)
MP4_MAP = {"title": "\xa9nam", "artist": "\xa9ART", "album": "\xa9alb", "album_artist": "aART",
           "genre": "\xa9gen", "year": "\xa9day", "comment": "\xa9cmt"}
MP4_FREE = {"producer": "----:com.apple.iTunes:PRODUCER", "key": "----:com.apple.iTunes:initialkey"}
# Vorbis (FLAC, OGG)
VORBIS_MAP = {"title": "title", "artist": "artist", "album": "album", "album_artist": "albumartist",
              "producer": "producer", "genre": "genre", "year": "date", "track": "tracknumber",
              "bpm": "bpm", "key": "initialkey", "comment": "comment"}

ID3_EXT = {".mp3", ".wav", ".aif", ".aiff"}
MP4_EXT = {".m4a", ".mp4", ".aac", ".alac"}
VORBIS_EXT = {".flac", ".ogg", ".opus"}


def kind(path):
    e = Path(path).suffix.lower()
    if e in ID3_EXT:
        return "id3"
    if e in MP4_EXT:
        return "mp4"
    if e in VORBIS_EXT:
        return "vorbis"
    return None


def _cover_url(data, mime="image/jpeg"):
    if not data:
        return None
    return f"data:{mime};base64,{base64.b64encode(data).decode()}"


def _id3(path):
    from mutagen.id3 import ID3, ID3NoHeaderError
    e = Path(path).suffix.lower()
    if e == ".wav":
        from mutagen.wave import WAVE
        f = WAVE(path)
    elif e in (".aif", ".aiff"):
        from mutagen.aiff import AIFF
        f = AIFF(path)
    else:
        from mutagen.mp3 import MP3
        f = MP3(path)
    if f.tags is None:
        f.add_tags()
    return f


def read(path):
    path = str(path)
    k = kind(path)
    out = {f: "" for f in FIELDS}
    out.update(cover=None, supported=bool(k), format=Path(path).suffix.lstrip(".").upper())
    if not k:
        return out
    if k == "id3":
        f = _id3(path)
        t = f.tags
        for fld, fid in ID3_MAP.items():
            if fid in t:
                out[fld] = str(t[fid].text[0]) if t[fid].text else ""
        for fr in t.getall("TXXX"):
            if fr.desc.upper() == "PRODUCER" and fr.text:
                out["producer"] = str(fr.text[0])
        if not out["producer"]:
            for fr in t.getall("TIPL"):
                for role, name in fr.people:
                    if role.lower() == "producer":
                        out["producer"] = name
        com = t.getall("COMM")
        if com and com[0].text:
            out["comment"] = str(com[0].text[0])
        pics = t.getall("APIC")
        if pics:
            out["cover"] = _cover_url(pics[0].data, pics[0].mime or "image/jpeg")
    elif k == "mp4":
        from mutagen.mp4 import MP4
        f = MP4(path)
        t = f.tags or {}
        for fld, atom in MP4_MAP.items():
            if atom in t and t[atom]:
                out[fld] = str(t[atom][0])
        if "trkn" in t and t["trkn"]:
            n, tot = t["trkn"][0]
            out["track"] = f"{n}/{tot}" if tot else str(n or "")
        if "tmpo" in t and t["tmpo"]:
            out["bpm"] = str(t["tmpo"][0])
        for fld, atom in MP4_FREE.items():
            if atom in t and t[atom]:
                out[fld] = bytes(t[atom][0]).decode("utf-8", "ignore")
        if "covr" in t and t["covr"]:
            c = t["covr"][0]
            out["cover"] = _cover_url(bytes(c), "image/png" if c.imageformat == 14 else "image/jpeg")
    else:
        import mutagen
        f = mutagen.File(path)
        t = f.tags or {}
        for fld, key in VORBIS_MAP.items():
            v = t.get(key)
            if v:
                out[fld] = str(v[0])
        pics = getattr(f, "pictures", [])
        if pics:
            out["cover"] = _cover_url(pics[0].data, pics[0].mime)
    return out


def prepare_cover(src_path):
    """Квадрат до 1400×1400, JPEG ~90%. Возвращает (bytes, data_url)."""
    from PIL import Image, ImageOps
    try:
        from pillow_heif import register_heif_opener
        register_heif_opener()
    except Exception:
        pass
    im = Image.open(src_path)
    im = ImageOps.exif_transpose(im).convert("RGB")
    s = min(im.size)
    left, top = (im.width - s) // 2, (im.height - s) // 2
    im = im.crop((left, top, left + s, top + s))
    if s > 1400:
        im = im.resize((1400, 1400), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90, optimize=True)
    data = buf.getvalue()
    return data, _cover_url(data)


def write(path, data, cover=None, remove_cover=False):
    """data: dict полей; cover: bytes JPEG или None (не трогать)."""
    path = str(path)
    k = kind(path)
    if not k:
        raise RuntimeError("Теги для этого формата не поддерживаются. Подходят MP3, WAV, AIFF, M4A и FLAC.")
    d = {f: (str(data.get(f) or "")).strip() for f in FIELDS}

    if k == "id3":
        from mutagen.id3 import APIC, COMM, TIPL, TXXX, Frames
        f = _id3(path)
        t = f.tags
        for fld, fid in ID3_MAP.items():
            t.delall(fid)
            if d[fld]:
                t.add(Frames[fid](encoding=3, text=[d[fld]]))
        t.delall("TXXX:PRODUCER")
        t.delall("TIPL")
        if d["producer"]:
            t.add(TXXX(encoding=3, desc="PRODUCER", text=[d["producer"]]))
            t.add(TIPL(encoding=3, people=[["producer", d["producer"]]]))
        t.delall("COMM")
        if d["comment"]:
            t.add(COMM(encoding=3, lang="rus", desc="", text=[d["comment"]]))
        if remove_cover or cover:
            t.delall("APIC")
        if cover:
            t.add(APIC(encoding=3, mime="image/jpeg", type=3, desc="Cover", data=cover))
        f.save(v2_version=3) if Path(path).suffix.lower() == ".mp3" else f.save()

    elif k == "mp4":
        from mutagen.mp4 import MP4, MP4Cover, MP4FreeForm
        f = MP4(path)
        if f.tags is None:
            f.add_tags()
        t = f.tags
        for fld, atom in MP4_MAP.items():
            t.pop(atom, None)
            if d[fld]:
                t[atom] = [d[fld]]
        t.pop("trkn", None)
        if d["track"]:
            a, _, b = d["track"].partition("/")
            if a.strip().isdigit():
                t["trkn"] = [(int(a), int(b) if b.strip().isdigit() else 0)]
        t.pop("tmpo", None)
        if d["bpm"]:
            try:
                t["tmpo"] = [int(round(float(d["bpm"].replace(",", "."))))]
            except ValueError:
                pass
        for fld, atom in MP4_FREE.items():
            t.pop(atom, None)
            if d[fld]:
                t[atom] = [MP4FreeForm(d[fld].encode())]
        if remove_cover or cover:
            t.pop("covr", None)
        if cover:
            t["covr"] = [MP4Cover(cover, imageformat=MP4Cover.FORMAT_JPEG)]
        f.save()

    else:
        import mutagen
        from mutagen.flac import Picture
        f = mutagen.File(path)
        if f.tags is None:
            f.add_tags()
        for fld, key in VORBIS_MAP.items():
            if key in f.tags:
                del f.tags[key]
            if d[fld]:
                f.tags[key] = d[fld]
        if hasattr(f, "clear_pictures") and (remove_cover or cover):
            f.clear_pictures()
        if cover and hasattr(f, "add_picture"):
            p = Picture()
            p.type, p.mime, p.data = 3, "image/jpeg", cover
            f.add_picture(p)
        f.save()
    return read(path)
