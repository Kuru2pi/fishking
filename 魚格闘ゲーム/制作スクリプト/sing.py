"""BGM の歌を作る：macOS の Kyoko の声で 1 音ずつ読ませ、メロディの高さと長さに合わせて歌わせる。

usage: python3 sing.py <fight_template.html> <out_dir>
  out_dir に title.m4a / sea.m4a / battle.m4a（1 ループぶん、曲と同じ長さ）を書き出す。
  メロディと速さはテンプレートの TRACKS から読む。歌詞はテンプレートの LYRICS（画面の歌詞と同じ）。
仕組み：1 音ずつ say で読ませ → 声の周期（ピッチ）を測る → TD-PSOLA で高さをメロディに、母音をのばして長さを音符に合わせる。
"""
import json, os, re, subprocess, sys, tempfile
import numpy as np
import scipy.io.wavfile as wavfile

SR = 22050
VOICE = "Kyoko"

# 2 小節ごとのフレーズ。1 音 = 1 拍のかな（小さい ゃゅょ ぁぃぅぇぉ は前の音につく）
def read_lyrics(template):
    """the words live in the game's HTML (const LYRICS): one copy for the voice and for the lines on screen"""
    html = open(template, encoding="utf-8").read()
    m = re.search(r"const LYRICS = (\{.*?\});", html, re.S)
    return {k: [tuple(p) for p in v] for k, v in json.loads(m.group(1)).items()}


LYRICS = read_lyrics(sys.argv[1]) if len(sys.argv) > 1 else {}
MIN_UNIT = {"title": 2, "sea": 2, "battle": 1}   # 音符を分ける時のいちばん短い長さ（16 分音符いくつ）
SMALL = set("ゃゅょぁぃぅぇぉャュョァィゥェォ")
NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi(tk):
    m = re.match(r"([A-G])([#b]?)(-?\d)", tk)
    return 12 * (int(m.group(3)) + 1) + NOTE[m.group(1)] + {"#": 1, "b": -1, "": 0}[m.group(2)]


def morae(text):
    out = []
    for ch in text.replace(" ", ""):
        if ch in SMALL and out:
            out[-1] += ch
        else:
            out.append(ch)
    return out


def read_tracks(template):
    html = open(template, encoding="utf-8").read()
    tracks = {}
    for name in LYRICS:
        m = re.search(r"\b%s: \{ bpm: (\d+).*?mel: \[(.*?)\]," % name, html, re.S)
        bars = re.findall(r"'([^']*)'", m.group(2))
        notes = []
        for i, tk in enumerate(" ".join(bars).split()):
            if tk == ".":
                if notes and notes[-1]["on"]:
                    notes[-1]["len"] += 1
            elif tk == "-":
                notes.append({"s": i, "on": False})
            else:
                notes.append({"s": i, "m": midi(tk), "len": 1, "on": True})
        tracks[name] = {"bpm": int(m.group(1)), "steps": len(bars) * 16, "notes": [n for n in notes if n["on"]]}
    return tracks


def align(name, tr):
    """each syllable gets a note (long notes are split in half until there are enough)"""
    out = []
    for bar, text in LYRICS[name]:
        syl = morae(text)
        span = [dict(n) for n in tr["notes"] if bar * 16 <= n["s"] < (bar + 2) * 16]
        while len(span) < len(syl):
            i = max(range(len(span)), key=lambda k: span[k]["len"])
            n = span[i]
            if n["len"] < 2 * MIN_UNIT[name] and n["len"] < 2:
                raise SystemExit("%s bar %d: not enough notes for %r" % (name, bar, text))
            a = max(n["len"] // 2, 1)
            span[i:i + 1] = [dict(n, len=a), dict(n, s=n["s"] + a, len=n["len"] - a)]
        for k, s in enumerate(syl):
            if k < len(syl) - 1:
                out.append((s, [span[k]]))
            else:
                out.append((s, span[k:]))   # the last syllable takes any notes left (melisma)
    return out


# ------------------------------------------------------------------ a syllable from the speech voice
_cache = {}


def speak(kana):
    if kana in _cache:
        return _cache[kana]
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "s.wav")
        subprocess.run(["say", "-v", VOICE, "-r", "200", "-o", p, "--data-format=LEI16@%d" % SR, kana], check=True)
        sr, x = wavfile.read(p)
    x = x.astype(np.float64) / 32768.0
    nz = np.where(np.abs(x) > 0.01)[0]
    x = x[max(0, nz[0] - 40):nz[-1] + 40]
    _cache[kana] = x
    return x


def pitch_marks(x):
    """analysis marks: one per voice period where the sound is voiced, every 5 ms where it is not"""
    fr, hop, lo, hi = int(0.03 * SR), int(0.004 * SR), SR // 420, SR // 75
    per = []
    for c in range(0, len(x), hop):
        seg = x[max(0, c - fr // 2):c + fr // 2]
        if len(seg) < hi * 2 or np.sqrt(np.mean(seg ** 2)) < 0.012:
            per.append(0)
            continue
        seg = seg - seg.mean()
        d = np.array([np.sum((seg[:-t] - seg[t:]) ** 2) for t in range(1, hi + 1)])
        cm = d * np.arange(1, hi + 1) / np.maximum(np.cumsum(d), 1e-12)
        t = next((k for k in range(lo, hi) if cm[k - 1] < 0.18 and cm[k - 1] <= cm[k]), 0)
        per.append(t)
    per = np.array(per)
    P = lambda i: per[min(len(per) - 1, i // hop)]
    marks, i = [], 0
    while i < len(x):
        p = P(i)
        if p:
            w = x[i:i + p]
            j = i + int(np.argmax(w)) if len(w) else i
            if marks and marks[-1][1] and j - marks[-1][0] < p * 0.6:
                j = marks[-1][0] + p
            marks.append((j, p))
            i = j + p
        else:
            marks.append((i, 110, ))
            i += 110
    out = []
    for m in marks:
        out.append((m[0], m[1], P(m[0]) > 0))
    return out


def sing(kana, notes, step):
    """TD-PSOLA: the syllable sung on the given notes (pitches in a row), as long as they last"""
    x = speak(kana)
    marks = pitch_marks(x)
    v = [m for m in marks if m[2]]
    if not v:
        return np.zeros(1)
    vs, ve = v[0][0], v[-1][0]
    dur = sum(n["len"] for n in notes) * step * 0.94
    c_in = (vs + int(0.035 * SR)) / SR                      # consonant + the start of the vowel: kept as spoken
    vow0, vow1 = vs / SR + 0.035, max(vs / SR + 0.05, ve / SR - 0.03)
    c_out = min(c_in, dur * 0.45)
    D = int(dur * SR)
    y = np.zeros(D + 2000)
    bounds = np.cumsum([0] + [n["len"] * step for n in notes])
    t = 0
    pos = np.array([m[0] for m in marks])
    while t < D:
        ts = t / SR
        if ts < c_out:
            tin = ts * c_in / c_out
        else:
            tin = vow0 + (ts - c_out) / max(1e-3, dur - c_out) * (vow1 - vow0)
        k = int(np.argmin(np.abs(pos - tin * SR)))
        a, P, voiced = marks[k]
        ni = min(len(notes) - 1, int(np.searchsorted(bounds, ts, side="right")) - 1)
        f = 440.0 * 2 ** ((notes[ni]["m"] - 12 - 69) / 12)
        if ts > 0.22 and dur > 0.35:   # a little vibrato on long notes
            f *= 2 ** (0.18 * np.sin(2 * np.pi * 5.4 * (ts - 0.22)) / 12)
        g0, g1 = max(0, a - P), min(len(x), a + P)
        g = x[g0:g1] * np.hanning(g1 - g0)
        s = t - (a - g0)
        if s >= 0 and s + len(g) <= len(y):
            y[s:s + len(g)] += g
        t += int(SR / f) if voiced and ts >= c_out * 0.6 else P
    y = y[:D]
    env = np.ones(D)
    a_, r_ = int(0.006 * SR), min(D // 3, int(0.03 * SR))
    env[:a_] = np.linspace(0, 1, a_)
    env[D - r_:] = np.linspace(1, 0, r_)
    y *= env
    rms = np.sqrt(np.mean(y[int(c_out * SR):] ** 2)) if D > int(c_out * SR) + 10 else np.sqrt(np.mean(y ** 2))
    return y * (0.16 / max(rms, 1e-4))


def render(name, tr):
    step = 60.0 / tr["bpm"] / 4
    L = int(tr["steps"] * step * SR)
    mix = np.zeros(L + SR)
    for kana, notes in align(name, tr):
        y = sing(kana, notes, step)
        s = int(notes[0]["s"] * step * SR)
        mix[s:s + len(y)] += y[:len(mix) - s]
    # a small room so the joins between syllables blur a little
    ir = np.random.default_rng(1).standard_normal(int(0.5 * SR)) * np.exp(-np.linspace(0, 7, int(0.5 * SR)))
    wet = np.convolve(mix, ir)[:len(mix)]
    mix = mix + wet * (0.12 * np.sqrt(np.mean(mix ** 2)) / max(np.sqrt(np.mean(wet ** 2)), 1e-9))
    tail = mix[L:]
    mix = mix[:L]
    mix[:len(tail)] += tail   # the reverb tail wraps round to the loop start
    return mix / max(np.max(np.abs(mix)), 1e-9) * 0.9


if __name__ == "__main__":
    template, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    for name, tr in read_tracks(template).items():
        y = render(name, tr)
        wav = os.path.join(out_dir, name + ".wav")
        wavfile.write(wav, SR, (y * 32767).astype(np.int16))
        m4a = os.path.join(out_dir, name + ".m4a")
        subprocess.run(["afconvert", wav, m4a, "-f", "m4af", "-d", "aac", "-b", "48000"], check=True)
        os.remove(wav) if "--keep-wav" not in sys.argv else None
        print(name, round(len(y) / SR, 2), "s", os.path.getsize(m4a) // 1024, "KB")
