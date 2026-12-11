#!/usr/bin/env python3
"""Cooking foley for a shot sheet: every shot gets the sounds of what happens in it, plus a room bed.

Everything is synthesised here (numpy), so there is nothing to license. A shot can list its sounds explicitly:
  "sfx": ["water", ["chop", 0.2], {"type": "sizzle", "at": 0.1, "dur": 1.2, "gain": 0.8}]
(a name, [name, at seconds into the shot], or a full object). Shots without "sfx" get sounds from their words
(water, rinse, knife, cut, pour, stir, match, fire, wok, sizzle, boil, noodles, sprinkle, bowl, spoon, bite...).

Sounds: water, splash, scrub, cloth, chop, knock, drop, pour, stir, sprinkle, match, ignite, crackle, sizzle, boil,
steam, clink, set, whoosh, slurp, bite, wink.
Beds: a warm room tone with far birds for the whole video; fire crackle from the first fire shot to the plating.

Writes <out>/sfx.wav, <out>/bed.wav and <out>/mix.wav (48 kHz stereo, about -14 LUFS), the stems for After
Effects, Premiere or CapCut.

Examples:
  python foley.py project/shotsheet.json --out project/audio
  python foley.py project/shotsheet.json --out project/audio --no-bed --seed 3
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

SR = 48000

KEYWORDS = [  # (regex on the shot's words, sound, at, gain)
    (r"\b(basin|rinse|rinsing|wash|water)\b", "water", 0.0, 0.7),
    (r"\b(rub|rubbing|scrub)", "scrub", 0.05, 0.6),
    (r"\b(cloth|pat)", "cloth", 0.05, 0.7),
    (r"\b(knife|cut|cutting|slic|chop)", "chop", 0.0, 0.9),
    (r"\b(dropping|dropped|drop)\b", "drop", 0.05, 0.7),
    (r"\b(pour|pouring|poured|ribbon|tipped|tipping)", "pour", 0.05, 0.8),
    (r"\b(stir|stirring|toss|tossing|turning)", "stir", 0.0, 0.6),
    (r"\b(sprinkl|falling|salt|flakes)", "sprinkle", 0.0, 0.7),
    (r"\b(match)\b", "match", 0.45, 1.0),
    (r"\b(catching|flames|ignite)", "ignite", 0.05, 0.9),
    (r"\b(wok|sizzl|oil|glaze)", "sizzle", 0.0, 0.55),
    (r"\b(boil|boiling)", "boil", 0.0, 0.5),
    (r"\b(steam)", "steam", 0.1, 0.35),
    (r"\b(set down|coming down|lands|onto the table)", "set", 0.35, 0.9),
    (r"\b(chopsticks|spoon|picking up)", "clink", 0.3, 0.6),
    (r"\b(bite|mouth)", "bite", 0.2, 0.8),
    (r"\b(pull of|lifting a long)", "slurp", 0.4, 0.7),
    (r"\bwink", "wink", 0.75, 0.6),
]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("shotsheet", help="shot sheet JSON")
    ap.add_argument("--out", default=None, help="folder for sfx.wav, bed.wav, mix.wav (default: audio/ next to the sheet)")
    ap.add_argument("--no-bed", action="store_true", help="no room tone, birds or fire bed")
    ap.add_argument("--bed-db", type=float, default=-14.0, help="bed level against the effects in dB (default -14)")
    ap.add_argument("--seed", type=int, default=7, help="change for different random textures")
    args = ap.parse_args()

    import numpy as np  # optional package: imported after --help works

    sheet_path = Path(args.shotsheet)
    if not sheet_path.is_file():
        sys.exit(f"not found: {sheet_path}")
    sheet = json.loads(sheet_path.read_text(encoding="utf-8"))
    out = Path(args.out) if args.out else sheet_path.parent / "audio"
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(args.seed)
    shots = sheet["shots"]
    total = sum(s["dur"] for s in shots) + 0.6
    N = int(total * SR)

    def t_(d):
        return np.arange(int(d * SR)) / SR

    def noise(d):
        return rng.standard_normal(int(d * SR))

    def lp(x, a):  # one-pole low-pass, a = 0..1 (higher = brighter)
        y = np.empty_like(x)
        acc = 0.0
        for i in range(len(x)):
            acc += a * (x[i] - acc)
            y[i] = acc
        return y

    def band(x, lo, hi):
        X = np.fft.rfft(x)
        f = np.fft.rfftfreq(len(x), 1 / SR)
        X[(f < lo) | (f > hi)] *= 0.05
        return np.fft.irfft(X, len(x))

    def env(d, a=0.005, r=0.08, curve=None):
        n = int(d * SR)
        e = np.ones(n)
        na, nr = min(n, max(1, int(a * SR))), min(n, max(1, int(r * SR)))
        e[:na] = np.linspace(0, 1, na)
        e[-nr:] *= np.linspace(1, 0, nr)
        if curve is not None:
            e *= np.exp(-np.arange(n) / SR * curve)
        return e

    def norm(x, peak=1.0):
        m = np.max(np.abs(x)) or 1.0
        return x / m * peak

    S = {}

    def water(d=1.0):
        x = band(noise(d), 300, 5000) * (0.5 + 0.5 * np.abs(np.sin(t_(d) * 7 + rng.random() * 6)))
        for _ in range(int(d * 9)):  # bubbles and drips
            at = rng.random() * d
            f0 = rng.uniform(500, 1400)
            dd = 0.05
            b = np.sin(2 * np.pi * (f0 + 1800 * t_(dd)) * t_(dd)) * np.exp(-t_(dd) * 60)
            i = int(at * SR)
            x[i:i + len(b)] += b[:max(0, len(x) - i)] * 1.5
        return norm(x * env(d, 0.05, 0.2), 0.7)
    S["water"] = water

    def splash(d=0.5):
        return norm(band(noise(d), 400, 7000) * env(d, 0.003, 0.3, 9), 0.9)
    S["splash"] = splash

    def scrub(d=0.8):
        strokes = np.abs(np.sin(t_(d) * np.pi * 6))
        return norm(band(noise(d), 1500, 7000) * strokes * env(d, 0.02, 0.1), 0.55)
    S["scrub"] = scrub

    def cloth(d=0.5):
        x = band(noise(d), 200, 2500) * env(d, 0.03, 0.2, 4)
        return norm(x, 0.6)
    S["cloth"] = cloth

    def chop(d=0.25):
        thud = np.sin(2 * np.pi * 140 * t_(d)) * np.exp(-t_(d) * 30)
        click = band(noise(d), 2000, 9000) * np.exp(-t_(d) * 120)
        return norm(thud * 0.8 + click, 0.95)
    S["chop"] = chop

    def knock(d=0.3):
        return norm(np.sin(2 * np.pi * 220 * t_(d)) * np.exp(-t_(d) * 25) + band(noise(d), 800, 3000) * np.exp(-t_(d) * 60) * 0.4, 0.8)
    S["knock"] = knock

    def drop(d=0.35):
        x = sum(band(noise(d), 600, 4000) * np.exp(-np.maximum(0, t_(d) - o) * 40) * (t_(d) >= o) for o in (0, 0.06, 0.13))
        return norm(x, 0.7)
    S["drop"] = drop

    def pour(d=1.0):
        x = band(noise(d), 250, 3500) * (0.7 + 0.3 * np.sin(t_(d) * 31))
        return norm(lp(x, 0.35) * env(d, 0.08, 0.25), 0.7)
    S["pour"] = pour

    def stir(d=1.0):
        x = band(noise(d), 300, 2500) * (0.5 + 0.5 * np.sin(t_(d) * np.pi * 3) ** 2)
        return norm(x * env(d, 0.05, 0.15), 0.5)
    S["stir"] = stir

    def sprinkle(d=0.8):
        x = np.zeros(int(d * SR))
        for _ in range(int(d * 60)):
            i = int(rng.random() * (len(x) - 300))
            x[i:i + 300] += band(rng.standard_normal(300), 3000, 10000) * np.exp(-np.arange(300) / 40) * rng.uniform(0.3, 1)
        return norm(x, 0.6)
    S["sprinkle"] = sprinkle

    def match(d=0.9):
        strike = band(noise(0.12), 1500, 9000) * env(0.12, 0.002, 0.05)
        flare = band(noise(d), 150, 3000) * env(d, 0.01, 0.5, 2.5)
        x = flare * 0.7
        x[:len(strike)] += strike * 1.6
        return norm(x, 1.0)
    S["match"] = match

    def ignite(d=0.9):
        x = band(noise(d), 60, 1500) * env(d, 0.15, 0.4)
        return norm(lp(x, 0.2), 0.9)
    S["ignite"] = ignite

    def crackle(d=2.0, density=14):
        x = band(noise(d), 80, 900) * 0.15
        for _ in range(int(d * density)):
            i = int(rng.random() * (len(x) - 400))
            x[i:i + 400] += band(rng.standard_normal(400), 1500, 8000) * np.exp(-np.arange(400) / 50) * rng.uniform(0.3, 1.2)
        return norm(x, 0.6)
    S["crackle"] = crackle

    def sizzle(d=1.2):
        x = band(noise(d), 2500, 12000) * (0.75 + 0.25 * rng.random(int(d * SR)))
        for _ in range(int(d * 25)):
            i = int(rng.random() * (len(x) - 200))
            x[i:i + 200] += rng.standard_normal(200) * np.exp(-np.arange(200) / 30) * 2
        return norm(x * env(d, 0.06, 0.2), 0.6)
    S["sizzle"] = sizzle

    def boil(d=1.0):
        x = band(noise(d), 100, 1200) * 0.3
        for _ in range(int(d * 30)):
            f0 = rng.uniform(200, 600)
            b = np.sin(2 * np.pi * f0 * t_(0.04)) * np.exp(-t_(0.04) * 80)
            i = int(rng.random() * (len(x) - len(b)))
            x[i:i + len(b)] += b
        return norm(x * env(d, 0.05, 0.2), 0.55)
    S["boil"] = boil

    def steam(d=1.0):
        return norm(band(noise(d), 3000, 9000) * env(d, 0.3, 0.4), 0.3)
    S["steam"] = steam

    def clink(d=0.6):
        x = sum(np.sin(2 * np.pi * f * t_(d)) * np.exp(-t_(d) * k) for f, k in ((2350, 9), (3710, 14), (5120, 20)))
        return norm(x, 0.5)
    S["clink"] = clink

    def set_(d=0.5):
        thud = np.sin(2 * np.pi * 90 * t_(d)) * np.exp(-t_(d) * 22)
        return norm(thud + clink(d) * 0.35, 0.85)
    S["set"] = set_

    def whoosh(d=0.3):
        e = np.sin(np.linspace(0, np.pi, int(d * SR))) ** 2
        return norm(band(noise(d), 300, 4000) * e, 0.6)
    S["whoosh"] = whoosh

    def slurp(d=0.6):
        x = band(noise(d), 400, 3000) * (0.5 + 0.5 * np.sin(t_(d) * 40)) * env(d, 0.05, 0.2)
        return norm(x, 0.55)
    S["slurp"] = slurp

    def bite(d=0.3):
        return norm(band(noise(d), 1500, 6000) * np.exp(-t_(d) * 25), 0.6)
    S["bite"] = bite

    def wink(d=0.5):
        x = np.sin(2 * np.pi * 1760 * t_(d)) * np.exp(-t_(d) * 9) + np.sin(2 * np.pi * 2637 * t_(d)) * np.exp(-t_(d) * 12) * 0.5
        return norm(x, 0.35)
    S["wink"] = wink

    sfx = np.zeros(N)

    def place(track, x, at, gain):
        i = int(max(0, at) * SR)
        if i >= len(track):
            return
        n = min(len(x), len(track) - i)
        track[i:i + n] += x[:n] * gain

    starts, t = [], 0.0
    for s in shots:
        starts.append(t)
        t += s["dur"]
    hook = sheet.get("hook")
    if hook:  # the finished dish flashes first: shot 1 starts later, a bowl is set down under the flash
        hd = float(hook.get("dur", 0.5))
        shots = [dict(shots[0], dur=shots[0]["dur"] - hd)] + list(shots[1:])
        starts[0] = hd
        place(sfx, S["set"](), 0.02, 0.7)
    fire_from = fire_to = None
    for s, a in zip(shots, starts):
        d = s["dur"]
        cues = []
        for c in s.get("sfx", []):
            if isinstance(c, str):
                cues.append({"type": c})
            elif isinstance(c, list):
                cues.append({"type": c[0], "at": c[1]})
            else:
                cues.append(c)
        if not cues:
            words = (" ".join(s.get("keyframes", [])) + " " + s.get("hands", "")).lower()
            for rx, name, at, gain in KEYWORDS:
                if re.search(rx, words):
                    cues.append({"type": name, "at": at * d if at < 1 else at, "gain": gain})
        for c in cues:
            name = c["type"]
            if name not in S:
                print(f"shot {s['id']}: unknown sound '{name}', skipped")
                continue
            at = float(c.get("at", 0.0))
            dur = float(c.get("dur", max(0.2, d - at)))
            fn = S[name]
            if name == "chop" and "loop" in json.dumps(s.get("cel", {})):
                for k in range(max(1, int(d / 0.33))):
                    place(sfx, fn(), a + at + k * 0.33, c.get("gain", 0.9) * (1 if k == 0 else 0.7))
                continue
            try:
                x = fn(dur)
            except TypeError:
                x = fn()
            place(sfx, x, a + at, c.get("gain", 0.8))
        words = " ".join(s.get("keyframes", [])).lower()
        if fire_from is None and re.search(r"\b(fire|flame|charcoal|stove|ember)", words) and re.search(r"catch|lit|flam|glow", words):
            fire_from = a
        if s.get("transition") == "whip":
            place(sfx, whoosh(0.3), a + d - 0.18, 0.7)
        if re.search(r"\b(wok|stove|charcoal|fire|grill)\b", words):
            fire_to = a + d

    bed = np.zeros(N)
    if not args.no_bed:
        room = lp(band(noise(total), 40, 400), 0.05)
        bed += norm(room, 0.25)
        for _ in range(int(total / 2.2)):  # far birds outside the window
            at = rng.random() * total
            f0 = rng.uniform(2600, 4200)
            n_chirp = rng.integers(2, 5)
            for k in range(n_chirp):
                dd = 0.07
                ch = np.sin(2 * np.pi * (f0 + 900 * np.sin(t_(dd) * 40)) * t_(dd)) * np.sin(np.linspace(0, np.pi, int(dd * SR)))
                place(bed, ch * 0.06, at + k * 0.11, 1)
        if fire_from is not None:
            end = fire_to or total
            place(bed, crackle(max(0.5, end - fire_from)), fire_from, 0.5)
        bed = norm(bed, 1.0) * (10 ** (args.bed_db / 20)) * (float(np.max(np.abs(sfx))) or 1.0)

    def write(path, x):
        x = np.clip(x, -1, 1)
        st = np.stack([x, x], axis=1)
        with wave.open(str(path), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((st * 32767).astype(np.int16).tobytes())

    if np.max(np.abs(sfx)) > 0:
        sfx = norm(sfx, 0.9)
    write(out / "sfx.wav", sfx)
    write(out / "bed.wav", bed)
    raw = out / "_mix_raw.wav"
    write(raw, norm(sfx + bed, 0.95))
    if shutil.which("ffmpeg"):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                        "-ar", str(SR), str(out / "mix.wav")], check=True)
        raw.unlink()
    else:
        raw.replace(out / "mix.wav")
        print("ffmpeg not found: mix.wav is not loudness-normalised")
    print(f"wrote {out / 'mix.wav'} ({total:.1f} s) + stems sfx.wav, bed.wav")


if __name__ == "__main__":
    main()
