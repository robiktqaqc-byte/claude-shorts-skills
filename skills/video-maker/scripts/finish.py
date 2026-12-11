#!/usr/bin/env python3
"""Finish a video-maker render: sound effects, a relaxed lo-fi backing track and a warm look.

Everything is generated here (numpy + ffmpeg), so there is nothing to license:
  sound effects  placed from the shot sheet: whooshes on whip/zoom transitions, a shimmer on flash, sizzle on
                 oil/wok shots, hits on chopping/grinding (motion "shake"), pours, rustles, an egg crack,
                 a riser into the PAYOFF and a soft chime when it lands
  backing track  lo-fi: electric-piano chords, soft bass, swung drums, vinyl crackle (--music uses your own file)
  look           warm grade, soft highlight glow, vignette, light film grain (--no-grade skips it)
Loudness is normalised to -14 LUFS. The stems (sfx.wav, music.wav) are saved next to the output for editing
in After Effects, Premiere or CapCut.

Example:
  python finish.py out/short.mp4 shotsheet.json --out out/short_final.mp4
Needs ffmpeg on PATH and numpy (pip install numpy).
"""
import argparse
import json
import random
import shutil
import subprocess
import sys
import wave
from pathlib import Path

SR = 48000


def main():
    ap = argparse.ArgumentParser(description="Add sound effects, a lo-fi backing track and a warm look to a render.")
    ap.add_argument("video", help="the video from assemble.py")
    ap.add_argument("shotsheet", help="the shot sheet it was made from")
    ap.add_argument("--out", default=None, help="output MP4 (default: <video>_final.mp4)")
    ap.add_argument("--music", default=None, help="use this audio file as the backing track instead")
    ap.add_argument("--no-music", action="store_true", help="no backing track")
    ap.add_argument("--no-sfx", action="store_true", help="no sound effects")
    ap.add_argument("--no-grade", action="store_true", help="keep the picture as it is")
    ap.add_argument("--music-db", type=float, default=-9.0, help="backing track level against the effects (dB)")
    ap.add_argument("--bpm", type=float, default=82.0, help="backing track tempo")
    ap.add_argument("--seed", type=int, default=7, help="change for a different groove and crackle")
    args = ap.parse_args()

    try:
        import numpy as np
    except ImportError:
        sys.exit("numpy is not installed: pip install numpy")
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is not on PATH")

    video = Path(args.video)
    sheet = json.loads(Path(args.shotsheet).read_text(encoding="utf-8"))
    out = Path(args.out) if args.out else video.with_name(video.stem + "_final.mp4")
    out.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                       capture_output=True, text=True, encoding="utf-8")
    total = float(r.stdout.strip())
    N = int(total * SR) + SR // 2
    rng = np.random.default_rng(args.seed)

    # ---------- helpers ----------
    def t_(d):
        return np.arange(int(d * SR)) / SR

    def band(x, lo, hi, soft=0.15):
        """Band-pass by FFT with soft edges (lo/hi in Hz; lo=0 is a low-pass, hi=None a high-pass)."""
        X = np.fft.rfft(x)
        f = np.fft.rfftfreq(len(x), 1 / SR)
        g = np.ones_like(f)
        if lo:
            g *= 1 / (1 + np.exp(-(f - lo) / (lo * soft + 1)))
        if hi:
            g *= 1 / (1 + np.exp((f - hi) / (hi * soft + 1)))
        return np.fft.irfft(X * g, len(x))

    def noise(d):
        return rng.standard_normal(int(d * SR))

    def norm(x, peak=1.0):
        m = np.max(np.abs(x)) or 1.0
        return x / m * peak

    def env(d, attack=0.005, decay=None, release=0.05):
        n = int(d * SR)
        e = np.ones(n)
        a = max(1, int(attack * SR))
        e[:a] = np.linspace(0, 1, a)
        if decay:
            e *= np.exp(-np.arange(n) / SR / decay)
        rl = max(1, min(n, int(release * SR)))
        e[-rl:] *= np.linspace(1, 0, rl)
        return e

    def place(track, x, at, gain=1.0):
        i = int(at * SR)
        if i >= len(track):
            return
        if i < 0:
            x, i = x[-i:], 0
        n = min(len(x), len(track) - i)
        track[i:i + n] += x[:n] * gain

    def db(v):
        return 10 ** (v / 20)

    # ---------- sound effects ----------
    def whoosh(d=0.32, rise=False):
        n = noise(d)
        lo, hi = band(n, 300, 1800), band(n, 1500, 7000)
        tt = t_(d) / d
        shape = np.sin(np.pi * np.clip(tt, 0, 1)) ** 2 if not rise else tt ** 2 * (1 - np.clip((tt - 0.92) / 0.08, 0, 1))
        sweep = np.clip(tt * 1.3, 0, 1)
        return norm((lo * (1 - sweep) + hi * sweep) * shape, 0.8)

    def riser(d=0.6):
        tt = t_(d)
        n = band(noise(d), 800, 9000) * (tt / d) ** 2
        f = 180 + 600 * (tt / d) ** 2
        tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.15 * (tt / d)
        return norm(n + tone, 0.6)

    def shimmer(d=0.7):
        tt = t_(d)
        x = np.zeros_like(tt)
        for k, f in enumerate((2093.0, 2637.0, 3136.0, 4186.0)):
            x += np.sin(2 * np.pi * f * tt) * np.exp(-np.maximum(tt - k * 0.03, 0) * 6) * (tt >= k * 0.03)
        return norm(x, 0.35)

    def hit(stone=True):
        d = 0.18
        tt = t_(d)
        f = 140 * np.exp(-tt * 18) + 55
        body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 22)
        click = band(noise(d), 1500, 6000) * np.exp(-tt * (220 if stone else 400))
        grind = band(noise(d), 600, 2500) * np.exp(-tt * 30) * (0.5 if stone else 0.0)
        return norm(body * 0.9 + click * 0.5 + grind, 0.9)

    def chop():
        d = 0.12
        tt = t_(d)
        knock = np.sin(2 * np.pi * 230 * tt) * np.exp(-tt * 45)
        click = band(noise(d), 2500, 9000) * np.exp(-tt * 300)
        return norm(knock * 0.8 + click * 0.7, 0.8)

    def sizzle(d):
        hiss = band(noise(d), 2500, 12000)
        pops = (rng.random(int(d * SR)) < 0.004).astype(float)
        pops = band(pops * rng.standard_normal(len(pops)), 1500, 8000)
        e = np.ones(int(d * SR))
        fi = min(len(e), int(0.04 * SR))
        e[:fi] = np.linspace(0.3, 1, fi)
        e[-fi:] *= np.linspace(1, 0, fi)
        return norm(hiss * 0.5 + norm(pops) * 1.2, 0.55) * e

    def pour(d):
        n = band(noise(d), 180, 1400)
        tt = t_(d)
        am = 0.6 + 0.4 * np.sin(2 * np.pi * (13 + 4 * np.sin(2 * np.pi * 1.3 * tt)) * tt)
        return norm(n * am, 0.5) * env(d, 0.03, None, 0.08)

    def rustle(d):
        grains = (rng.random(int(d * SR)) < 0.02).astype(float) * rng.standard_normal(int(d * SR))
        return norm(band(grains, 2000, 9000), 0.5) * env(d, 0.02, None, 0.08)

    def crack():
        x = np.zeros(int(0.12 * SR))
        for at in (0.0, 0.018, 0.041):
            c = band(noise(0.03), 1200, 7000) * np.exp(-t_(0.03) * 250)
            place(x, c, at)
        return norm(x, 0.8)

    def ooze(d=0.6):
        tt = t_(d)
        n = band(noise(d), 90, 700) * (0.5 + 0.5 * np.sin(2 * np.pi * 5 * tt)) * env(d, 0.05, None, 0.2)
        plop_f = 320 * np.exp(-tt * 9) + 140
        plop = np.sin(2 * np.pi * np.cumsum(plop_f) / SR) * np.exp(-tt * 14)
        return norm(n * 0.6 + plop * 0.8, 0.6)

    def chime():
        d = 1.2
        tt = t_(d)
        x = np.zeros_like(tt)
        for f, a in ((1318.5, 1.0), (1975.5, 0.6), (2637.0, 0.35)):
            x += a * np.sin(2 * np.pi * f * tt + 1.2 * np.exp(-tt * 6) * np.sin(2 * np.pi * f * 2 * tt))
        return norm(x * np.exp(-tt * 3.5), 0.35)

    sfx = np.zeros(N)
    shots = sheet["shots"]
    starts, t = [], 0.0
    for s in shots:
        starts.append(t)
        t += s["dur"]
    if not args.no_sfx:
        for i, s in enumerate(shots):
            a, d = starts[i], s["dur"]
            text = (" ".join(s.get("keyframes", [])) + " " + s.get("beat", "")).lower()
            beat = s.get("beat", "").upper()
            if s.get("motion") == "shake":
                stone = any(w in text for w in ("pestle", "mortar", "grind", "crush"))
                step = 0.24 if stone else 0.21
                k = 0
                while a + k * step < a + d - 0.05:
                    place(sfx, hit(True) if stone else chop(), a + k * step, 0.9 if k == 0 else 0.6)
                    k += 1
            if any(w in text for w in ("oil", "sizzl", "wok", "fry", "fried", "toss")):
                place(sfx, sizzle(d + 0.1), a, 0.55 if "hits" in text or "sizzl" in text else 0.35)
            if "crack" in text:
                place(sfx, crack(), a + 0.03, 0.9)
            if any(w in text for w in ("pour", "ribbon", "drizzl")):
                place(sfx, pour(d), a, 0.8)
            if any(w in text for w in ("tipped", "falling", "tumbling", "sprinkl")):
                place(sfx, rustle(d), a, 0.8)
            if "PAYOFF" in beat:
                place(sfx, riser(0.6), a - 0.6, 0.5)
                place(sfx, ooze(min(0.8, d + 0.2)), a + d * 0.35, 0.9)
                place(sfx, chime(), a + d * 0.4, 0.8)
            tr = s.get("transition", "cut")
            if i + 1 < len(shots):
                b = starts[i + 1]
                if tr == "whip":
                    place(sfx, whoosh(0.3), b - 0.15, 0.7)
                elif tr == "zoom":
                    place(sfx, whoosh(0.35, rise=True), b - 0.3, 0.75)
                elif tr == "flash":
                    place(sfx, shimmer(), b - 0.06, 0.8)

    # ---------- lo-fi backing track ----------
    music = np.zeros(N)
    if args.music and not args.no_music:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", args.music, "-t", f"{total + 0.5}",
                            "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
        m = np.frombuffer(r.stdout, dtype=np.float32).astype(float)
        music[:len(m)] = m[:N]
    elif not args.no_music:
        beat_s = 60 / args.bpm
        bar = beat_s * 4
        mid = lambda n: 440 * 2 ** ((n - 69) / 12)  # noqa: E731
        chords = [(53, 57, 60, 64), (52, 55, 59, 62), (50, 53, 57, 60), (48, 52, 55, 59)]  # Fmaj7 Em7 Dm7 Cmaj7

        def epiano(f, d, vel):
            tt = t_(d)
            mod = 1.6 * np.exp(-tt * 5) * np.sin(2 * np.pi * f * tt)
            x = np.sin(2 * np.pi * f * tt + mod) + 0.25 * np.sin(2 * np.pi * 2 * f * tt) * np.exp(-tt * 3)
            trem = 1 + 0.08 * np.sin(2 * np.pi * 4.5 * tt)
            return x * np.exp(-tt * 1.1) * trem * env(d, 0.004, None, 0.08) * vel

        def kick():
            tt = t_(0.35)
            f = 110 * np.exp(-tt * 25) + 45
            return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 9)

        def snare():
            tt = t_(0.25)
            return band(noise(0.25), 900, 5000) * np.exp(-tt * 18) * 0.6 + np.sin(2 * np.pi * 185 * tt) * np.exp(-tt * 25) * 0.4

        def hat():
            tt = t_(0.06)
            return band(noise(0.06), 6000, None) * np.exp(-tt * 70)

        n_bars = int(total / bar) + 2
        for b in range(n_bars):
            c = chords[b % 4]
            t0 = b * bar
            for hit_at, vel in ((0.0, 0.5), (beat_s * 1.5, 0.32), (beat_s * 3.0, 0.25)):
                for k, note in enumerate(c):
                    place(music, epiano(mid(note), bar - hit_at + 0.3, vel), t0 + hit_at + k * 0.012)
            root = mid(c[0] - 12)
            for at in (0.0, beat_s * 2.5):
                tt = t_(beat_s * 1.4)
                place(music, np.sin(2 * np.pi * root * tt) * env(beat_s * 1.4, 0.01, 1.2, 0.1) * 0.55, t0 + at)
            place(music, kick(), t0, 0.7)
            place(music, kick(), t0 + beat_s * 2.5, 0.5)
            place(music, snare(), t0 + beat_s, 0.35)
            place(music, snare(), t0 + beat_s * 3, 0.35)
            for e8 in range(8):
                swing = 0.08 * beat_s if e8 % 2 else 0.0
                place(music, hat(), t0 + e8 * beat_s / 2 + swing, 0.12 + 0.06 * random.Random(b * 8 + e8).random())
        music = band(music, 40, 3800, 0.3)  # warm, a little dull, like tape
        crackle = (rng.random(N) < 0.0006).astype(float) * rng.standard_normal(N)
        music += band(crackle, 1000, 7000) * 0.25 + band(rng.standard_normal(N), 200, 5000) * 0.004
        fade = int(0.25 * SR)
        music[int(total * SR) - fade:int(total * SR)] *= np.linspace(1, 0.4, fade)

    # ---------- mix ----------
    if np.max(np.abs(sfx)) > 0:
        sfx = norm(sfx, 0.9)
    if np.max(np.abs(music)) > 0:
        music = norm(music, 0.9) * db(args.music_db)
    mix = sfx + music
    mix = mix[:int(total * SR)]

    def write_wav(path, x):
        x = np.clip(x, -1, 1)
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((x * 32767).astype("<i2").tobytes())

    stem_dir = out.parent
    write_wav(stem_dir / "sfx.wav", sfx[:int(total * SR)])
    write_wav(stem_dir / "music.wav", music[:int(total * SR)])
    write_wav(stem_dir / "mix.wav", norm(mix, 0.95))

    vf = ("eq=contrast=1.12:saturation=1.15:gamma=0.97,"
          "colorbalance=rs=0.03:gs=0.01:bs=-0.03:rh=0.02:bh=-0.03,"
          "split[a][b];[b]gblur=sigma=14,curves=all='0/0 0.72/0 1/0.55'[g];"
          "[a][g]blend=all_mode=screen:all_opacity=0.22,vignette=PI/5,noise=alls=4:allf=t")
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(video), "-i", str(stem_dir / "mix.wav")]
    if not args.no_grade:
        cmd += ["-filter_complex", f"[0:v]{vf}[v]", "-map", "[v]"]
    else:
        cmd += ["-map", "0:v"]
    cmd += ["-map", "1:a", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-crf", "18", "-preset", "medium", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest",
            "-movflags", "+faststart", str(out)]
    if subprocess.run(cmd).returncode != 0:
        sys.exit("ffmpeg failed")
    print(f"wrote {out} (+ stems sfx.wav, music.wav, mix.wav in {stem_dir})")


if __name__ == "__main__":
    main()
