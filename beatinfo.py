#!/usr/bin/env python3
"""Prizma — определение BPM и тональности бита + установка в Logic Pro.

Использование:
  python3 beatinfo.py beat.wav             # только анализ
  python3 beatinfo.py beat.wav --apply     # анализ + выставить темп/ключ в Logic
  python3 beatinfo.py beat.wav --min 60 --max 160
  python3 beatinfo.py --dump-ui            # отладка: показать элементы UI Logic
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
NOTES_FLAT = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]

# Профили тональностей (Krumhansl-Kessler) и Temperley — усредняем для устойчивости
KK_MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
KK_MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
TP_MAJ = np.array([5.0, 2.0, 3.5, 2.0, 4.5, 4.0, 2.0, 4.5, 2.0, 3.5, 1.5, 4.0])
TP_MIN = np.array([5.0, 2.0, 3.5, 4.5, 2.0, 4.0, 2.0, 4.5, 3.5, 2.0, 1.5, 4.0])

CAMELOT_MAJ = {0: "8B", 7: "9B", 2: "10B", 9: "11B", 4: "12B", 11: "1B",
               6: "2B", 1: "3B", 8: "4B", 3: "5B", 10: "6B", 5: "7B"}
CAMELOT_MIN = {9: "8A", 4: "9A", 11: "10A", 6: "11A", 1: "12A", 8: "1A",
               3: "2A", 10: "3A", 5: "4A", 0: "5A", 7: "6A", 2: "7A"}


NATIVE = {".wav", ".flac", ".aif", ".aiff", ".ogg", ".mp3"}


def find_ffmpeg():
    import shutil
    here = Path.home() / ".beatinfo" / "bin" / "ffmpeg"
    if here.exists():
        return str(here)
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return shutil.which("ffmpeg")


def to_wav(path):
    """m4a/aac/alac/webm/opus и прочее → временный WAV (afconvert в macOS, иначе ffmpeg)."""
    import shutil
    import tempfile
    out = Path(tempfile.mkdtemp(prefix="beatinfo_")) / "audio.wav"
    if shutil.which("afconvert"):
        r = subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16", str(path), str(out)],
                           capture_output=True)
        if r.returncode == 0 and out.exists() and out.stat().st_size > 1000:
            return out
    ff = find_ffmpeg()
    if ff:
        r = subprocess.run([ff, "-y", "-v", "error", "-i", str(path), "-ac", "2", "-ar", "44100", str(out)],
                           capture_output=True, text=True)
        if r.returncode == 0 and out.exists():
            return out
    raise RuntimeError("Не удалось прочитать этот формат. Сохрани файл в WAV или MP3 и попробуй снова.")


def decodable(path):
    """Путь, который точно прочитают librosa и essentia."""
    path = Path(path)
    return path if path.suffix.lower() in NATIVE else to_wav(path)


def load(path, sr=22050, max_sec=240):
    import librosa
    try:
        y, sr = librosa.load(str(path), sr=sr, mono=True, duration=max_sec)
    except Exception:
        y, sr = librosa.load(str(to_wav(path)), sr=sr, mono=True, duration=max_sec)
    if y.size == 0:
        raise RuntimeError("Пустой или нечитаемый аудиофайл")
    return y, sr


# ---------------- BPM ----------------
def detect_bpm(y, sr, lo=70.0, hi=180.0):
    import librosa
    _, perc = librosa.effects.hpss(y)
    hop = 256
    onset = librosa.onset.onset_strength(y=perc, sr=sr, hop_length=hop, aggregate=np.median)
    # Кандидаты по темпограмме
    tg = librosa.feature.tempogram(onset_envelope=onset, sr=sr, hop_length=hop, win_length=768)
    freqs = librosa.tempo_frequencies(tg.shape[0], sr=sr, hop_length=hop)
    strength = tg.mean(axis=1)
    valid = (freqs >= 40) & (freqs <= 240)
    f, s = freqs[valid], strength[valid]
    order = np.argsort(s)[::-1]
    cands = []
    for i in order:
        if all(abs(f[i] - c) / c > 0.04 for c, _ in cands):
            cands.append((float(f[i]), float(s[i])))
        if len(cands) >= 5:
            break
    # Основная оценка + уточнение через beat tracking
    tempo, beats = librosa.beat.beat_track(onset_envelope=onset, sr=sr, hop_length=hop, units="time")
    tempo = float(np.atleast_1d(tempo)[0])
    if len(beats) > 8:
        # Линейная регрессия по долям: точнее, чем медиана интервалов (нет квантования hop)
        slope = np.polyfit(np.arange(len(beats)), beats, 1)[0]
        if slope > 0 and abs(60.0 / slope - tempo) / tempo < 0.08:
            tempo = 60.0 / slope
    # Свёртка в диапазон
    t = tempo
    while t < lo:
        t *= 2
    while t > hi:
        t /= 2
    rounded = round(t)
    bpm = float(rounded) if abs(t - rounded) < 0.35 else round(t, 1)
    # Уверенность: доля силы главного кандидата
    tot = sum(x for _, x in cands) or 1.0
    near = sum(x for c, x in cands if min(abs(c - bpm * k) / (bpm * k) for k in (0.5, 1, 2)) < 0.04)
    return {
        "bpm": bpm,
        "half": round(bpm / 2, 1),
        "double": round(bpm * 2, 1),
        "confidence": round(min(1.0, near / tot), 2),
    }


# ---------------- KEY ----------------
def _key_scores(chroma):
    scores = []
    for prof_maj, prof_min in ((KK_MAJ, KK_MIN), (TP_MAJ, TP_MIN)):
        s = np.zeros(24)
        for i in range(12):
            s[i] = np.corrcoef(chroma, np.roll(prof_maj, i))[0, 1]
            s[12 + i] = np.corrcoef(chroma, np.roll(prof_min, i))[0, 1]
        scores.append(s)
    return np.mean(scores, axis=0)


def detect_key_librosa(y, sr):
    import librosa
    harm, _ = librosa.effects.hpss(y)
    # Отрезаем саб-бас (808 часто «плавает» и путает анализ) — CQT от C2
    chroma = librosa.feature.chroma_cqt(y=harm, sr=sr, fmin=librosa.note_to_hz("C2"),
                                        n_octaves=6, bins_per_octave=36)
    energy = chroma.sum(axis=0)
    mask = energy > np.percentile(energy, 30)  # игнорируем тихие кадры
    prof = chroma[:, mask].mean(axis=1) if mask.any() else chroma.mean(axis=1)
    s = _key_scores(prof)
    # Бас (808/суб) обычно держит тонику → подсказка для пар параллельных
    # мажор/минор (C major ↔ A minor), которые профили почти не различают
    bass = librosa.feature.chroma_cqt(y=y, sr=sr, fmin=librosa.note_to_hz("C1"),
                                      n_octaves=2, bins_per_octave=36)
    bprof = bass.mean(axis=1)
    bprof = bprof / (bprof.max() or 1)
    s = s + 0.15 * np.concatenate([bprof, bprof])
    order = np.argsort(s)[::-1]
    best, second = order[0], order[1]
    conf = float(np.clip((s[best] - s[second]) * 3 + 0.3, 0, 1))
    return best, second, conf, s


def detect_key_essentia(path):
    """Профиль EDMM (лучший на тестовых битах) + проверка на параллельный мажор."""
    import essentia.standard as es
    audio = es.MonoLoader(filename=str(path), sampleRate=44100)()
    def run(prof):
        k, sc, st = es.KeyExtractor(profileType=prof)(audio)
        i = NOTES.index(k) if k in NOTES else NOTES_FLAT.index(k)
        return i + (12 if sc == "minor" else 0), float(st)
    main, strength = run("edmm")
    others = []
    for prof in ("edma", "bgate", "krumhansl", "shaath", "temperley"):
        try:
            others.append(run(prof)[0])
        except Exception:
            pass
    alt = max(set(others), key=others.count) if others else None
    # EDMM тянет в минор: если остальные профили уверенно дают параллельный мажор — берём мажор
    if main >= 12:
        rel_major = (main - 12 + 3) % 12
        if others.count(rel_major) >= 4:
            main, alt = rel_major, main
    if alt is None or alt == main:
        alt = relative_key(key_info(main))["root_index"] + (12 if main < 12 else 0)
    return main, alt, strength


def key_info(idx):
    idx = int(idx)
    root, minor = idx % 12, idx >= 12
    flat_pref = (not minor and root in (1, 3, 5, 8, 10)) or (minor and root in (0, 2, 3, 5, 7, 10))
    name = (NOTES_FLAT if flat_pref else NOTES)[root]
    return {
        "key": f"{name} {'minor' if minor else 'major'}",
        "root": name,
        "root_index": root,
        "minor": minor,
        "camelot": (CAMELOT_MIN if minor else CAMELOT_MAJ)[root],
    }


def detect_key(path, y, sr, engine="auto"):
    if engine in ("auto", "essentia"):
        try:
            best, second, conf = detect_key_essentia(path)
            used = "essentia"
        except Exception:
            if engine == "essentia":
                raise
            engine = "librosa"
    if engine == "librosa":
        best, second, conf, _ = detect_key_librosa(y, sr)
        used = "librosa"
    out = key_info(best)
    alt = key_info(second)
    out.update(confidence=round(min(1.0, conf), 2), alt=alt["key"], alt_root=alt["root"],
               alt_minor=alt["minor"], engine=used)
    return out


def relative_key(k):
    """Параллельная тональность (C major ↔ A minor) — частая альтернатива."""
    idx = (k["root_index"] + 3) % 12 if k["minor"] else ((k["root_index"] + 9) % 12) + 12
    return key_info(idx)


def analyze(path, lo=70, hi=180, engine="auto"):
    path = Path(path).expanduser()
    if not path.exists():
        raise RuntimeError("Файл не найден. Возможно, его переместили или удалили.")
    src = decodable(path)
    y, sr = load(src)
    bpm = detect_bpm(y, sr, lo, hi)
    key = detect_key(src, y, sr, engine)
    if "alt" not in key:
        alt = relative_key(key)
        key.update(alt=alt["key"], alt_root=alt["root"], alt_minor=alt["minor"])
    res = {"file": path.name, **bpm, **key}
    res["key_confidence"] = res.pop("confidence")
    res["bpm_confidence"] = bpm["confidence"]
    res["duration"] = round(len(y) / sr, 1)
    # Огибающая для отрисовки волны в UI (360 точек, 0..1)
    n = 360
    chunks = np.array_split(y, n)
    pk = np.array([np.sqrt(np.mean(c * c)) if c.size else 0.0 for c in chunks])  # RMS — видна динамика
    pk = pk / (np.percentile(pk, 98) or 1)
    pk = np.clip(pk, 0, 1) ** 1.4  # контраст между частями трека
    res["peaks"] = [round(float(v), 3) for v in pk]
    return res


# ---------------- Logic Pro ----------------
FROZEN = bool(getattr(sys, "frozen", False))
RES = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)).resolve()  # ресурсы: рядом с кодом или внутри .app
LOGIC_SCRIPT = RES / "logic_apply.applescript"


def apply_to_logic(bpm, key):
    """key: dict с полями root, minor. Возвращает (ok, msg, code)."""
    args = ["osascript", str(LOGIC_SCRIPT), f"{bpm:g}", key["root"], "minor" if key["minor"] else "major", "/usr/bin/false" if FROZEN else sys.executable]
    r = subprocess.run(args, capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip()
    if r.returncode == 0:
        return True, out, "ok"
    if "-1719" in out or "-25211" in out or "assistive" in out.lower() or "Упрощенного доступа" in out:
        return False, "Нет доступа к управлению Logic — включи Prizma в «Универсальный доступ»", "ax"
    if "NOLOGIC" in out:
        return False, "Logic Pro не запущен — открой проект и нажми ещё раз", "nologic"
    if "-1743" in out:
        return False, "Нет разрешения на автоматизацию System Events", "auto"
    return False, out.split("execution error:")[-1].strip()[:160], "err"


def copy_clipboard(text):
    try:
        subprocess.run(["pbcopy"], input=text, text=True, check=True)
    except Exception:
        pass


def notify(title, text):
    try:
        subprocess.run(["osascript", "-e", f'display notification "{text}" with title "{title}"'],
                       capture_output=True)
    except Exception:
        pass


def main():
    ap = argparse.ArgumentParser(description="BPM и тональность бита (+ установка в Logic Pro)")
    ap.add_argument("file", nargs="?", help="аудиофайл (wav/aiff/mp3/m4a/flac)")
    ap.add_argument("--apply", action="store_true", help="выставить темп и ключ в открытом проекте Logic")
    ap.add_argument("--min", type=float, default=70, help="мин. BPM для свёртки (по умолч. 70)")
    ap.add_argument("--max", type=float, default=180, help="макс. BPM для свёртки (по умолч. 180)")
    ap.add_argument("--engine", choices=["auto", "librosa", "essentia"], default="auto")
    ap.add_argument("--json", action="store_true", help="вывод в JSON")
    ap.add_argument("--notify", action="store_true", help="уведомление macOS с результатом")
    ap.add_argument("--dump-ui", action="store_true", help="отладка: элементы UI Logic с темпом/ключом")
    a = ap.parse_args()

    if a.dump_ui:
        r = subprocess.run(["osascript", str(LOGIC_SCRIPT), "dump"], capture_output=True, text=True)
        print(r.stdout or r.stderr)
        return
    if not a.file:
        ap.error("укажи аудиофайл")

    res = analyze(a.file, a.min, a.max, a.engine)
    path = Path(a.file).expanduser()
    bpm, key = res, res
    summary = f"{bpm['bpm']:g} BPM · {key['key']} ({key['camelot']})"
    copy_clipboard(summary)

    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"Файл:         {path.name}")
        print(f"BPM:          {bpm['bpm']:g}  (½ {bpm['half']:g} / ×2 {bpm['double']:g}, уверенность {res['bpm_confidence']})")
        alt = f", альтернатива: {key['alt']}" if key.get("alt") else ""
        print(f"Тональность:  {key['key']}  [{key['camelot']}]  (уверенность {res['key_confidence']}{alt}, {key['engine']})")

    if a.apply:
        ok, msg, _ = apply_to_logic(bpm["bpm"], key)
        print(("✓ Logic: " if ok else "✗ Logic: ") + (msg or ("применено" if ok else "ошибка")))
        if not ok:
            sys.exit(2)
    if a.notify:
        notify("Prizma", summary)


if __name__ == "__main__":
    main()
