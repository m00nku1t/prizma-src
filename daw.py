"""Prizma — MIDI с темпом и тональностью, подпись файла, история, перетаскивание в DAW."""
import json
import os
import re
import struct
import time
from pathlib import Path

NOTES = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6,
         "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}
DATA = Path.home() / ".beatinfo"
HISTORY = DATA / "history.json"
MIDI_DIR = DATA / "midi"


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


# ---------------- MIDI ----------------
def _vlq(n):
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.insert(0, (n & 0x7F) | 0x80)
        n >>= 7
    return bytes(out)


def _key_sig(pc, minor):
    v = ((pc + 3 if minor else pc) * 7) % 12  # знаки по кругу квинт (для минора — от параллельного мажора)
    return v - 12 if v > 6 else v


def make_mid(out_path, bpm, root, minor, name="Prizma"):
    """MIDI type 0: темп, размер 4/4, тональность и аккорд тоники на 1 такт (для ориентира)."""
    pc = NOTES[root]
    ppq = 480
    ev = bytearray()

    def meta(t, typ, data):
        ev.extend(_vlq(t) + bytes([0xFF, typ]) + _vlq(len(data)) + data)

    meta(0, 0x03, name.encode("utf-8")[:120])
    meta(0, 0x51, struct.pack(">I", round(60_000_000 / float(bpm)))[1:])
    meta(0, 0x58, bytes([4, 2, 24, 8]))
    meta(0, 0x59, struct.pack(">bB", _key_sig(pc, minor), 1 if minor else 0))
    base = 48 + pc  # третья октава
    chord = [base, base + (3 if minor else 4), base + 7]
    for i, n in enumerate(chord):
        ev.extend(_vlq(0) + bytes([0x90, n, 70]))
    for i, n in enumerate(chord):
        ev.extend(_vlq(ppq * 4 if i == 0 else 0) + bytes([0x80, n, 0]))
    meta(0, 0x2F, b"")
    data = b"MThd" + struct.pack(">IHHH", 6, 0, 1, ppq) + b"MTrk" + struct.pack(">I", len(ev)) + bytes(ev)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_bytes(data)
    return str(out_path)


def mid_name(beat_path, bpm, root, minor):
    stem = clean_stem(Path(beat_path).stem, bpm) if beat_path else "Prizma"
    return f"{stem} {fmt_bpm(bpm)} {key_tag(root, minor)}.mid"


def temp_mid(beat_path, bpm, root, minor):
    return make_mid(MIDI_DIR / mid_name(beat_path, bpm, root, minor), bpm, root, minor,
                    f"Prizma {fmt_bpm(bpm)} {key_tag(root, minor)}")


def save_mid_near(beat_path, bpm, root, minor):
    out = Path(beat_path).with_name(mid_name(beat_path, bpm, root, minor))
    return make_mid(out, bpm, root, minor, f"Prizma {fmt_bpm(bpm)} {key_tag(root, minor)}")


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


# ---------------- перетаскивание файла из окна (macOS) ----------------
_SRC = None


def start_drag(path):
    """Начинает системное перетаскивание файла из окна приложения. Вызывать, пока зажата кнопка мыши."""
    from AppKit import (NSApp, NSDraggingItem, NSEvent, NSEventTypeLeftMouseDown, NSEventTypeLeftMouseDragged,
                        NSMakeRect, NSURL, NSWorkspace)
    from Foundation import NSProcessInfo
    from PyObjCTools import AppHelper
    global _SRC
    if _SRC is None:
        from dragsrc import PrizmaDragSource
        _SRC = PrizmaDragSource.alloc().init()

    def go():
        win = NSApp.keyWindow() or NSApp.mainWindow()
        if win is None:
            return
        view = win.contentView()
        ev = NSApp.currentEvent()
        if ev is None or ev.type() not in (NSEventTypeLeftMouseDragged, NSEventTypeLeftMouseDown):
            ev = NSEvent.mouseEventWithType_location_modifierFlags_timestamp_windowNumber_context_eventNumber_clickCount_pressure_(
                NSEventTypeLeftMouseDragged, win.mouseLocationOutsideOfEventStream(), 0,
                NSProcessInfo.processInfo().systemUptime(), win.windowNumber(), None, 0, 1, 1.0)
        item = NSDraggingItem.alloc().initWithPasteboardWriter_(NSURL.fileURLWithPath_(path))
        img = NSWorkspace.sharedWorkspace().iconForFile_(path)
        img.setSize_((56, 56))
        pt = view.convertPoint_fromView_(ev.locationInWindow(), None)
        item.setDraggingFrame_contents_(NSMakeRect(pt.x - 28, pt.y - 28, 56, 56), img)
        view.beginDraggingSessionWithItems_event_source_([item], ev, _SRC)

    AppHelper.callAfter(go)
