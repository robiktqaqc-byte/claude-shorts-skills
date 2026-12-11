#!/usr/bin/env python3
"""Add sound to a smooth_video.py render: sound effects per image, transition sounds and a warm original score.

Everything is synthesised here (numpy + ffmpeg), so there is nothing to license:
  cues        one sound cue per image, in words ("egg_crack_shell_drop", "intense_crispy_egg_sizzle", ...). Cues come
              from the plan ("sfx" per image) or from a pack manifest (--cues manifest.json, field sfxCue, matched by
              file name). Each cue is read by its keywords (birds, tear, chop, pour, drip, click, boil, splash, plop,
              stir, whoosh, steam, hiss, sizzle, shimmer, crack, crunch, sprinkle, place, slide, clink, chime, bell,
              tap, ooze, ...) and placed when its image takes over the screen.
  transitions whoosh on whip pans, a rising whoosh into zoom-throughs, a shimmer on the flash, a riser into the payoff
  score       painted-anime: soft felt piano arpeggios, warm strings and bells over F-G-Em-Am, swelling at the payoff
              (--music <file> uses your own track instead, --no-music for none)
Loudness -14 LUFS. Stems (sfx.wav, music.wav, mix.wav) are saved in <out>_stems/ for After Effects or CapCut.
The output is compressed for upload with compress.py (same resolution, about 4x smaller; --hevc, --no-compress,
--keep-master).

Example:
  python sound.py out/video.mp4 out/video_timeline.json --cues manifest.json --out out/video_sound.mp4
Needs ffmpeg on PATH and numpy.
"""
import argparse
import json
import math
import shutil
import subprocess
import sys
import wave
from pathlib import Path

SR = 48000
DEFAULT_PRESET = Path(__file__).resolve().parent.parent / "preset.json"


def main():
    ap = argparse.ArgumentParser(description="Sound effects per image + transition sounds + a warm score.")
    ap.add_argument("video", help="the MP4 from smooth_video.py")
    ap.add_argument("timeline", help="its <video>_timeline.json")
    ap.add_argument("--cues", default=None, help="pack manifest with sfxCue per frame (else the plan's 'sfx' fields)")
    ap.add_argument("--out", default=None, help="output MP4 (default: <video>_sound.mp4)")
    ap.add_argument("--music", default=None, help="your own music file instead of the generated score")
    ap.add_argument("--no-music", action="store_true", help="no music")
    ap.add_argument("--no-sfx", action="store_true", help="no sound effects")
    ap.add_argument("--music-db", type=float, default=-7.0, help="music level against the effects (dB)")
    ap.add_argument("--seed", type=int, default=11, help="change for different random detail in the effects")
    ap.add_argument("--preset", default=str(DEFAULT_PRESET), help="look preset JSON (loudness, fades, delivery)")
    ap.add_argument("--hevc", action="store_true", help="compress the upload copy as H.265 (about 30 %% smaller)")
    ap.add_argument("--no-compress", action="store_true", help="keep the full-quality master as the output")
    ap.add_argument("--keep-master", action="store_true", help="also keep <out>_master.mp4 (full quality)")
    args = ap.parse_args()

    try:
        import numpy as np
    except ImportError:
        sys.exit("numpy is not installed: pip install numpy")
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is not on PATH")

    video = Path(args.video)
    tl = json.loads(Path(args.timeline).read_text(encoding="utf-8"))
    P = json.loads(Path(args.preset).read_text(encoding="utf-8"))
    A = P["audio"]
    out = Path(args.out) if args.out else video.with_name(video.stem + "_sound.mp4")
    total = float(tl["duration"])
    N = int((total + 0.5) * SR)
    rng = np.random.default_rng(args.seed)
    imgs = tl["images"]

    cues = [im.get("sfx") or "" for im in imgs]
    if args.cues:
        man = json.loads(Path(args.cues).read_text(encoding="utf-8"))
        by_name = {Path(f["file"]).name: f.get("sfxCue", "") for f in man.get("frames", [])}
        cues = [by_name.get(Path(im["file"]).name, cues[i]) for i, im in enumerate(imgs)]

    # ---------- helpers ----------
    def t_(d):
        return np.arange(int(d * SR)) / SR

    def noise(d):
        return rng.standard_normal(int(d * SR))

    def band(x, lo, hi):
        X = np.fft.rfft(x)
        f = np.fft.rfftfreq(len(x), 1 / SR)
        X *= 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4)
        return np.fft.irfft(X, len(x))

    def norm(x, peak=1.0):
        m = np.max(np.abs(x)) if len(x) else 0
        return x / m * peak if m > 0 else x

    def env(d, a=0.005, decay=None, r=0.05):
        t = t_(d)
        e = np.minimum(t / max(a, 1e-4), 1.0)
        if decay:
            e *= np.exp(-t / decay)
        rel = int(r * SR)
        if rel and len(e) > rel:
            e[-rel:] *= np.linspace(1, 0, rel)
        return e

    def place(track, x, at, gain=1.0):
        i = int(at * SR)
        if i < 0:
            x, i = x[-i:], 0
        j = min(len(track), i + len(x))
        if j > i:
            track[i:j] += x[:j - i] * gain

    def mixl(*xs):
        """Add sounds of different lengths."""
        y = np.zeros(max(len(x) for x in xs))
        for x in xs:
            y[:len(x)] += x
        return y

    def sine(f, d, f1=None):
        t = t_(d)
        if f1 is None:
            return np.sin(2 * np.pi * f * t)
        ph = 2 * np.pi * np.cumsum(np.linspace(f, f1, len(t))) / SR
        return np.sin(ph)

    # ---------- effects ----------
    def birds(d):
        x = np.zeros(int(d * SR))
        for _ in range(int(d * 5)):
            dd = rng.uniform(0.05, 0.12)
            f0 = rng.uniform(3200, 5200)
            c = sine(f0, dd, f0 * rng.uniform(1.1, 1.4)) * np.sin(np.pi * t_(dd) / dd) ** 2
            c *= 1 + 0.5 * np.sin(2 * np.pi * 38 * t_(dd))
            place(x, c, rng.uniform(0, max(d - dd, 0.01)), rng.uniform(0.3, 0.8))
        return norm(x, 0.35) + norm(band(noise(d), 150, 1500), 0.04) * env(d, 0.3, None, 0.4)

    def tear(d=0.45):
        x = np.zeros(int(d * SR))
        for _ in range(140):
            k = band(noise(0.004), 2000, 9000) * env(0.004, 0.0005, 0.0015, 0.0)
            place(x, k, rng.uniform(0, d * 0.9) ** 1.3 / d ** 0.3, rng.uniform(0.2, 1))
        return norm(x, 0.8) * env(d, 0.01, d * 0.6, 0.05)

    def chop_one():
        click = band(noise(0.012), 2000, 7000) * env(0.012, 0.0005, 0.004, 0.0)
        thud = sine(150, 0.09, 90) * env(0.09, 0.001, 0.03, 0.01)
        return norm(mixl(norm(click, 0.6), norm(thud, 0.9)), 0.9)

    def chops(d, step=0.13):
        x = np.zeros(int(d * SR))
        k = 0
        while k * step < d - 0.05:
            place(x, chop_one(), k * step, 1.0 if k == 0 else rng.uniform(0.6, 0.85))
            k += 1
        return x

    def settle():
        return norm(sine(110, 0.16, 70) * env(0.16, 0.002, 0.05) + 0.3 * band(noise(0.16), 100, 900)
                    * env(0.16, 0.001, 0.03), 0.55)

    def place_tap():
        tt = t_(0.25)
        x = np.sin(2 * np.pi * 920 * tt) + 0.5 * np.sin(2 * np.pi * 2310 * tt)
        return norm(x * np.exp(-tt * 28) + 0.2 * band(noise(0.25), 1500, 6000) * np.exp(-tt * 80), 0.45)

    def pour(d, thick=False):
        lo, hi = (250, 1400) if thick else (600, 2600)
        x = band(noise(d), lo, hi) * (1 + 0.5 * np.sin(2 * np.pi * rng.uniform(5, 9) * t_(d)))
        return norm(x, 0.5) * env(d, 0.08, None, 0.15)

    def drips(d, n=5):
        x = np.zeros(int(d * SR))
        for _ in range(n):
            f = rng.uniform(1100, 1700)
            p = sine(f, 0.06, f * 2.1) * env(0.06, 0.001, 0.015, 0.0)
            place(x, p, rng.uniform(0, d * 0.9), rng.uniform(0.4, 0.8))
        return norm(x, 0.5)

    def gas_click():
        x = np.zeros(int(0.9 * SR))
        for k in range(3):
            place(x, band(noise(0.006), 2500, 9000) * env(0.006, 0.0003, 0.002, 0.0), k * 0.09, 0.9)
        flame = band(noise(0.7), 80, 600) * env(0.7, 0.05, None, 0.3)
        place(x, norm(flame, 0.35), 0.22)
        return norm(x, 0.7)

    def boil(d, density=30):
        x = np.zeros(int(d * SR))
        for _ in range(int(d * density)):
            f = rng.uniform(250, 800)
            b = sine(f, 0.03, f * rng.uniform(1.5, 2.5)) * env(0.03, 0.002, 0.008, 0.0)
            place(x, b, rng.uniform(0, d), rng.uniform(0.2, 0.7))
        return norm(x + 0.07 * band(noise(d), 300, 1800), 0.45) * env(d, 0.08, None, 0.15)

    def splash():
        x = band(noise(0.45), 400, 4500) * env(0.45, 0.003, 0.09)
        return norm(norm(x, 0.8) + norm(boil(0.45, 50), 0.3), 0.8)

    def plop():
        return norm(sine(320, 0.12, 110) * env(0.12, 0.002, 0.04) + 0.3 * splash()[:int(0.12 * SR)], 0.7)

    def stir(d):
        x = band(noise(d), 500, 3000) * (0.5 + 0.5 * np.sin(2 * np.pi * 2.2 * t_(d)) ** 2)
        return norm(x, 0.4) * env(d, 0.05, None, 0.1)

    def whoosh(d=0.35, rise=False):
        t = t_(d)
        x = noise(d)
        X = np.fft.rfft(x)
        f = np.fft.rfftfreq(len(x), 1 / SR)
        X *= 1 / (1 + (f / 2500) ** 2)
        x = np.fft.irfft(X, len(x))
        shape = (t / d) ** 2 if rise else np.sin(np.pi * t / d) ** 2
        return norm(band(x, 200, 6000) * shape, 0.7)

    def steam(d):
        return norm(band(noise(d), 3000, 11000), 0.3) * env(d, d * 0.3, None, d * 0.4)

    def sizzle(d, strong=False):
        x = band(noise(d), 2500, 10000) * 0.2
        for _ in range(int(d * (500 if strong else 250))):
            place(x, band(noise(0.003), 2000, 9000) * env(0.003, 0.0003, 0.001, 0.0), rng.uniform(0, d),
                  rng.uniform(0.3, 1.0))
        return norm(x, 0.6 if strong else 0.4) * env(d, 0.03, None, 0.2)

    def shimmer(d=0.8):
        tt = t_(d)
        x = sum(np.sin(2 * np.pi * f * tt + rng.uniform(0, 6)) for f in (2093, 2637, 3136, 4186))
        return norm(x * (0.6 + 0.4 * np.sin(2 * np.pi * 9 * tt)) * np.exp(-tt * 3.5) * np.minimum(tt / 0.04, 1), 0.3)

    def crack():
        snap = band(noise(0.02), 1500, 8000) * env(0.02, 0.0005, 0.005, 0.0)
        crunch = band(noise(0.06), 1000, 5000) * env(0.06, 0.001, 0.015, 0.0)
        x = np.zeros(int(0.35 * SR))
        place(x, norm(snap, 1.0), 0)
        place(x, norm(crunch, 0.6), 0.015)
        place(x, plop(), 0.2, 0.6)
        return norm(x, 0.9)

    def crunch(d):
        x = np.zeros(int(d * SR))
        for _ in range(int(d * 40)):
            place(x, band(noise(0.008), 1500, 7000) * env(0.008, 0.0005, 0.003, 0.0), rng.uniform(0, d),
                  rng.uniform(0.3, 1))
        return norm(x, 0.5)

    def sprinkle(d):
        return norm(crunch(d), 0.3)

    def slide():
        x = np.zeros(int(0.45 * SR))
        place(x, norm(band(noise(0.3), 200, 1500) * env(0.3, 0.05, None, 0.1), 0.35), 0)
        place(x, settle(), 0.28)
        return x

    def clink():
        x = np.zeros(int(0.8 * SR))
        for k in range(3):
            tt = t_(0.5)
            f = rng.uniform(2500, 4200)
            c = (np.sin(2 * np.pi * f * tt) + 0.6 * np.sin(2 * np.pi * f * 2.76 * tt)) * np.exp(-tt * 14)
            place(x, c, k * rng.uniform(0.12, 0.2), rng.uniform(0.5, 1))
        return norm(x, 0.45)

    def bell(f=1046.5, d=2.0):
        tt = t_(d)
        x = sum(a * np.sin(2 * np.pi * f * r * tt) * np.exp(-tt * dec)
                for r, a, dec in ((1, 1, 1.8), (2.0, 0.5, 2.5), (2.76, 0.35, 3.5), (5.4, 0.15, 6)))
        return norm(x * np.minimum(tt / 0.003, 1), 0.45)

    def tap():
        tt = t_(0.15)
        return norm((np.sin(2 * np.pi * 3600 * tt) + 0.5 * np.sin(2 * np.pi * 5200 * tt)) * np.exp(-tt * 45)
                    + 0.3 * band(noise(0.15), 3000, 9000) * np.exp(-tt * 120), 0.4)

    def ooze(d=0.7):
        t = t_(d)
        x = band(noise(d), 150, 700) * (0.6 + 0.4 * np.sin(2 * np.pi * 3 * t))
        return norm(norm(x, 0.6) + norm(sine(180, d, 90) * env(d, 0.05, d * 0.5), 0.5), 0.7) * env(d, 0.04, None, 0.2)

    def riser(d=0.7):
        t = t_(d)
        return norm(band(noise(d), 400, 8000) * (t / d) ** 2.5 + 0.3 * sine(300, d, 900) * (t / d) ** 2, 0.5)

    # cue words -> sounds (each cue can trigger several; the first matches are the main sound)
    def sounds_for(cue, d):
        c = cue.lower()
        out = []

        def add(x, g=1.0, at=0.0):
            out.append((x, g, at))

        if "bird" in c:
            add(birds(max(d, 1.2)), 0.8)
        if "ambience" in c and "bird" not in c:
            add(steam(max(d, 1.0)), 0.25)
        if "tear" in c or "foil" in c:
            add(tear(), 1.0)
        if "chop" in c or "knife" in c:
            add(chops(d, 0.11 if "fast" in c else 0.16), 0.9)
        if "settle" in c:
            add(settle(), 0.8)
        if "place" in c:
            add(place_tap(), 0.8)
        if "pour" in c:
            add(pour(d, "thick" in c or "soy" in c), 0.9)
        if "drip" in c:
            add(drips(d), 0.7, 0.1)
        if "click" in c:
            add(gas_click(), 0.9)
        if "simmer" in c or "boil" in c:
            add(boil(d), 0.55)
        if "splash" in c:
            add(splash(), 0.9)
        if "plop" in c or ("drop" in c and "splash" not in c and "crack" not in c):
            add(plop(), 0.9)
        if "stir" in c or "toss" in c or "gather" in c:
            add(stir(d), 0.7)
        if "whoosh" in c or "lift" in c:
            add(whoosh(0.35), 0.6)
        if "steam" in c or "hiss" in c:
            add(steam(max(d, 0.6)), 0.3)
        if "drain" in c or "sieve" in c:
            add(pour(d), 0.7)
        if "sizzle" in c or ("oil" in c and "pour" not in c):
            add(sizzle(d + 0.2, "intense" in c or "crispy" in c), 0.9)
        if "shimmer" in c or "glisten" in c:
            add(shimmer(), 0.7)
        if "crack" in c:
            add(crack(), 1.0)
        if "crunch" in c:
            add(crunch(d), 0.8)
        elif "sprinkle" in c:
            add(sprinkle(d), 0.8)
        if "slide" in c or "landing" in c:
            add(slide(), 0.9)
        if "clink" in c or "ice" in c:
            add(clink(), 0.9)
        if "chime" in c or "bell" in c:
            add(bell(1046.5 if "outro" not in c else 784.0, 2.5), 0.9, 0.05)
        if "tap" in c:
            add(tap(), 0.9)
        if "ooze" in c or "burst" in c:
            add(ooze(min(0.9, d + 0.2)), 0.9)
        if not out and c.strip():
            add(settle(), 0.5)     # unknown cue: a soft touch, never silence on a cut
        return out

    # ---------- effects track ----------
    sfx = np.zeros(N)
    if not args.no_sfx:
        T = [im["end"] for im in imgs]
        X = [im.get("x", 0) for im in imgs]
        for i, im in enumerate(imgs):
            at = 0.0 if i == 0 else T[i - 1] - X[i - 1] * 0.5
            d = max(T[i] - at, 0.3) if i < len(imgs) - 1 else max(total - at, 0.6)
            for x, g, off in sounds_for(cues[i], d):
                place(sfx, x, at + off, g)
            kind = im.get("transition_out")
            if kind and i < len(imgs) - 1 or (kind and tl.get("loop")):
                mid = T[i] - X[i] * 0.5
                if kind == "whip":
                    w = whoosh(0.3)
                    place(sfx, w, mid - 0.15, 0.7)
                elif kind == "zoom":
                    place(sfx, whoosh(0.4, rise=True), T[i] - 0.4, 0.7)
                elif kind == "flash":
                    place(sfx, shimmer(1.0), mid - 0.05, 0.8)
        pay = T[-2] if len(T) > 1 else 0.0
        place(sfx, riser(0.8), pay - 0.8, 0.6)

    # ---------- score ----------
    music = np.zeros(N)
    if args.music and not args.no_music:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", args.music, "-t", f"{total + 0.5}",
                            "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
        m = np.frombuffer(r.stdout, dtype=np.float32).astype(float)
        music[:len(m)] = m[:N]
    elif not args.no_music:
        bpm = 80.0
        beat = 60 / bpm
        midi = lambda n: 440 * 2 ** ((n - 69) / 12)   # noqa: E731
        prog = [("F", [53, 57, 60, 65]), ("G", [55, 59, 62, 67]), ("Em", [52, 55, 59, 64]), ("Am", [57, 60, 64, 69])]
        bass = {"F": 41, "G": 43, "Em": 40, "Am": 45}
        melody = {"F": [72, 69, 72, 74], "G": [74, 71, 74, 76], "Em": [76, 71, 67, 71], "Am": [72, 76, 79, 76]}

        def piano(f, d, vel):
            tt = t_(d)
            x = sum(a * np.sin(2 * np.pi * f * k * (1 + 0.0004 * k * k) * tt) * np.exp(-tt * (1.2 + 0.9 * k))
                    for k, a in ((1, 1.0), (2, 0.45), (3, 0.2), (4, 0.1), (5, 0.05)))
            hammer = band(rng.standard_normal(len(tt)), 800, 4000) * np.exp(-tt * 200) * 0.05
            return (x + hammer) * vel * np.minimum(tt / 0.004, 1)

        def strings(freqs, d):
            tt = t_(d)
            x = sum(np.sin(2 * np.pi * f * (1 + det) * tt + ph)
                    for f in freqs for det, ph in ((-0.003, 0.0), (0.003, 1.7)))
            return x * np.minimum(tt / 0.8, 1) * np.minimum((d - tt) / 0.6, 1)

        pad = np.zeros(N)
        bar = beat * 4
        nbar = int(math.ceil(total / bar)) + 1
        pay_t = imgs[-2]["end"] if len(imgs) > 1 else total
        for b in range(nbar):
            name, chord = prog[b % 4]
            t0 = b * bar
            place(music, piano(midi(bass[name]), bar + 0.5, 0.5), t0)
            place(music, piano(midi(bass[name] + 7), bar, 0.25), t0 + beat * 2)
            arp = chord + [chord[2]] + chord[1:3] + [chord[1]]
            for k, nn in enumerate(arp):
                place(music, piano(midi(nn + 12), 1.4, 0.18 + 0.05 * (k % 2 == 0)), t0 + k * beat / 2)
            if t0 + bar > 3.0:                      # melody enters after the hook
                for k, nn in enumerate(melody[name]):
                    place(music, piano(midi(nn), 1.6, 0.3), t0 + k * beat)
            place(pad, strings([midi(n) for n in chord[:3]], bar + 0.8), t0 - 0.2, 0.06)
        swell = np.clip((np.arange(N) / SR - (pay_t - 2.0)) / 2.0, 0, 1) * 0.8 + 1.0
        music = music + pad * swell
        for k, nn in enumerate((84, 88, 91, 96)):          # bells when the payoff lands
            place(music, bell(midi(nn), 3.0), pay_t + k * 0.12, 0.5)
        ir_t = np.arange(int(1.8 * SR)) / SR                 # small hall
        ir = rng.standard_normal(len(ir_t)) * np.exp(-ir_t * 3.2)
        ir[0] = 6.0
        L = len(music) + len(ir)
        wet = np.fft.irfft(np.fft.rfft(music, L) * np.fft.rfft(ir, L), L)[:len(music)]
        music = norm(music, 1.0) * 0.7 + norm(wet, 1.0) * 0.3
        t = np.arange(N) / SR
        music *= np.minimum(t / 0.3, 1) * np.clip((total + 0.2 - t) / float(A["fade_out"]), 0, 1)

    # ---------- mix ----------
    sfx = norm(sfx, 0.9) if np.max(np.abs(sfx)) > 0 else sfx
    music = norm(music, 1.0) * 10 ** (args.music_db / 20) if np.max(np.abs(music)) > 0 else music
    mix = sfx + music
    mix = mix / max(1.0, np.max(np.abs(mix)) / 0.95)

    stems = out.with_name(out.stem + "_stems")
    stems.mkdir(parents=True, exist_ok=True)

    def write_wav(path, x):
        y = (np.clip(x, -1, 1) * 32767).astype("<i2")
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(y.tobytes())

    write_wav(stems / "sfx.wav", sfx)
    write_wav(stems / "music.wav", music)
    write_wav(stems / "mix.wav", mix)
    # master: the rendered picture untouched + the loudness-normalised mix; then the upload copy (same resolution)
    master = out.with_name(out.stem + "_master.mp4")
    r = subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(video), "-i",
                        str(stems / "mix.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af",
                        f"loudnorm=I={A['loudness_lufs']}:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a",
                        "256k", "-t", f"{total}", "-movflags", "+faststart", str(master)])
    if r.returncode != 0:
        sys.exit("ffmpeg failed")
    n_cues = sum(1 for c in cues if c)
    if args.no_compress:
        master.replace(out)
        print(f"wrote {out} ({n_cues} cues, not compressed) and stems in {stems.name}/")
        return
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from compress import deliver
    big = master.stat().st_size / 1e6
    small = deliver(master, out, P.get("delivery", {}), hevc=args.hevc)
    if not args.keep_master:
        master.unlink()
    print(f"wrote {out} ({n_cues} cues, {big:.1f} MB -> {small:.1f} MB, same resolution) and stems in {stems.name}/")


if __name__ == "__main__":
    main()
