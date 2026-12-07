"""Prizma — подпись файла (BPM и тональность в имени и тегах) и история."""
import json
import os
import re
import time
from pathlib import Path

NOTES = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6,
         "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}
DATA = Path.home() / ".beatinfo"
HISTORY = DATA / "history.json"


# ---------------- имена ----------------
def fmt_bpm(bpm):
    b = round(float(bpm), 1)
    return str(int(b)) if b == int(b) else str(b)


def key_tag(root, minor):
    return f"{root}{'m' if minor else ''}"


_KEY = r"[A-Ga-g](?:#|b)?\s?(?:maj(?:or)?|min(?:or)?|m)?"
_TAIL = re.compile(r"[\s_\-·(\[]*(?<![0-9])(\d{2,3}(?:[.,]\d)?)\s*(bpm)?[)\]]?(?:[\s_\-·(\[]+(" + _KEY + r")[)\]]?)?\s*$", re.I)


def clean_stem(stem, bpm=None):
    """Убирает из конца имени уже записанные BPM и тональность: «MOB 140 C#m» → «MOB».
    Число считается темпом, только если рядом «bpm», тональность или оно совпадает с найденным BPM."""
    s = stem.strip()
    m = _TAIL.search(s)
    if m:
        n = float(m.group(1).replace(",", "."))
        near = bpm is not None and any(abs(n - v) <= 1 for v in (float(bpm), float(bpm) / 2, float(bpm) * 2))
        if m.group(2) or m.group(3) or near:
            s = s[:m.start()].strip(" _-·")
    return s or stem.strip()


def signed_name(path, bpm, root, minor):
    p = Path(path)
    return f"{clean_stem(p.stem, bpm)} {fmt_bpm(bpm)} {key_tag(root, minor)}{p.suffix}"


# ---------------- подпись файла ----------------
def free_path(p):
    p = Path(p)
    if not p.exists():
        return p
    for i in range(2, 100):
        q = p.with_name(f"{p.stem} ({i}){p.suffix}")
        if not q.exists():
            return q
    raise RuntimeError("Не удалось подобрать свободное имя файла")


def sign(path, bpm, root, minor):
    """Записывает BPM и тональность в теги (если формат умеет) и переименовывает файл."""
    import tags
    p = Path(path)
    tagged = False
    if tags.kind(p):
        d = tags.read(p)
        d["bpm"] = fmt_bpm(bpm)
        d["key"] = key_tag(root, minor)
        tags.write(p, d)
        tagged = True
    new = p.with_name(signed_name(p, bpm, root, minor))
    if new != p:
        new = free_path(new)
        os.rename(p, new)
    history_rename(str(p), str(new), bpm, key_tag(root, minor))
    return {"path": str(new), "name": new.name, "tagged": tagged}


# ---------------- история ----------------
def _load():
    try:
        return json.loads(HISTORY.read_text())
    except Exception:
        return []


def _save(items):
    DATA.mkdir(parents=True, exist_ok=True)
    tmp = HISTORY.with_suffix(".tmp")
    tmp.write_text(json.dumps(items[:300], ensure_ascii=False, indent=1))
    os.replace(tmp, HISTORY)


def history_add(path, bpm, key, camelot, source="file"):
    items = [x for x in _load() if x.get("path") != path]
    items.insert(0, {"path": path, "name": Path(path).name, "bpm": fmt_bpm(bpm), "key": key,
                     "camelot": camelot, "source": source, "ts": int(time.time())})
    _save(items)


def history_rename(old, new, bpm=None, key=None):
    items = _load()
    for x in items:
        if x.get("path") == old:
            x["path"], x["name"] = new, Path(new).name
            if bpm is not None:
                x["bpm"] = fmt_bpm(bpm)
            if key:
                x["key"] = key
    _save(items)


def history_list():
    items = _load()
    for x in items:
        x["exists"] = Path(x["path"]).exists()
    return items


def history_remove(path):
    _save([x for x in _load() if x.get("path") != path])


def history_clear():
    _save([])
