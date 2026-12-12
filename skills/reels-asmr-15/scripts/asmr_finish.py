#!/usr/bin/env python3
"""Finish a Reel as pure ASMR: cooking sounds only, your account name, a file small enough to send.

Sound: no music, no whooshes, no chimes. Every shot gets foley chosen from the cue words in its beat,
keyframes and hands text (sizzle, fire, knife, pour, water, boil, salt, spoon, chopsticks, slurp, steam...),
over a quiet room tone with charcoal crackle, so no second is silent. A shot whose video clip
(frames/<id>.mp4, e.g. a Veo hook) has its own sound keeps that sound too. Loudness -14 LUFS (two-pass).
Picture: your account name burned in at the top left (optional), then compressed to a target size,
keeping the resolution.

Examples:
  python asmr_finish.py out/picanha.mp4 shotsheet.json --handle MyAccount --target-mb 11 --out out/final.mp4
  python asmr_finish.py out/picanha.mp4 shotsheet.json --world <WORLD_DIR> --out out/final.mp4   # name from the private world
  python asmr_finish.py recut.mp4 recut.shots.json --target-mb 11 --out final.mp4      # recut, name already in it
  python asmr_finish.py out/v.mp4 shotsheet.json --sound-only --out out/asmr.wav       # only the sound
"""
import argparse
import json
import re
import subprocess
import tempfile
import wave
from pathlib import Path

SR = 48000

CUES = {  # cue -> words that trigger it (lowercase, matched as substrings)
    "sizzle": ["sizzl", "grill", "wok", "fry", "fried", "sear", "flare", "fat side down", "hot oil"],
    "fire": ["fire", "flame", "charcoal", "anglo", "ember", "coals"],
    "strike": ["match", "light the"],
    "knife": ["chop", "slic", "knife cut", "cut the", "scor", "dice", "mince"],
    "pour": ["pour", "drizzl", "sauce", "spoon of"],
    "water": ["wash", "rinse", "water", "stream"],
    "boil": ["boil", "pot", "simmer", "bubbl", "soup", "broth"],
    "patter": ["salt", "sprinkl", "falling", "raining", "scatter", "drop", "pepper", "crumbs"],
    "thump": ["slap", "slam", "set down", "landed", "dropping the meat"],
    "clink": ["spoon", "bowl set", "fork", "plate"],
    "tick": ["chopstick", "tongs"],
    "slurp": ["slurp", "noodle", "eats", "mouth", "bite"],
    "rustle": ["brush", "herb", "parsley", "leaf", "toss", "fan"],
    "steam": ["steam", "rest", "hot", "full bowl"],
}


def parse():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", help="silent or rough video (assemble.py or recut.py output)")
    ap.add_argument("shotsheet", help="the shot sheet it was made from (or recut.py's .shots.json)")
    ap.add_argument("--out", default="final.mp4", help="output MP4 (or .wav with --sound-only)")
    ap.add_argument("--frames", help="folder with shot clips <id>.mp4 whose own sound is kept (default: frames/ next to the sheet)")
    ap.add_argument("--handle", help="account name burned in at the top left; leave out if the video already shows it")
    ap.add_argument("--world", help="world.json or its folder: takes the account name from its \"handle\" (keep it in a private world)")
    ap.add_argument("--handle-size", type=float, default=0.037, help="name height as part of the frame width (default 0.037)")
    ap.add_argument("--target-mb", type=float, default=11.0, help="target file size in MB, resolution kept (default 11)")
    ap.add_argument("--clip-gain", type=float, default=0.0, help="extra dB on clip sound (default: auto-level to the foley)")
    ap.add_argument("--seed", type=int, default=7, help="change for a different random take of the foley")
    ap.add_argument("--sound-only", action="store_true", help="only write the sound (WAV)")
    return ap.parse_args()


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=width,height",
                        "-of", "json", str(path)], capture_output=True, text=True, check=True)
    j = json.loads(r.stdout)
    st = next((s for s in j.get("streams", []) if "width" in s), {})
    return float(j["format"]["duration"]), st.get("width"), st.get("height")


def foley(shots, total, seed):
    import numpy as np
    rng = np.random.default_rng(seed)
    n = int(SR * total)
    out = np.zeros(n)

    def nz(d):
        return rng.standard_normal(max(1, int(SR * d)))

    def lp(x, k):
        k = max(1, int(k))
        return np.convolve(x, np.ones(k) / k, "same")

    def hp(x, k):
        return x - lp(x, k)

    def bp(x, lo, hi):
        return lp(hp(x, SR / lo / 2), SR / hi / 2)

    def env(L, a=0.005, r=0.05):
        e = np.ones(L)
        A, R = max(1, min(L, int(a * SR))), max(1, min(L, int(r * SR)))
        e[:A] = np.linspace(0, 1, A)
        e[-R:] *= np.linspace(1, 0, R)
        return e

    def dec(L, k=6):
        return np.exp(-np.linspace(0, k, L))

    def place(x, at, g=1.0):
        i = int(at * SR)
        if 0 <= i < n:
            j = min(n, i + len(x))
            out[i:j] += x[:j - i] * g

    def clicks(d, rate, lo=0.003, hi=0.015):
        x = np.zeros(int(SR * d))
        for s in rng.uniform(0, d, int(d * rate)):
            i, L = int(s * SR), int(SR * rng.uniform(lo, hi))
            if i + L < len(x):
                x[i:i + L] += rng.standard_normal(L) * dec(L) * rng.uniform(0.3, 1)
        return x

    def sizzle(d):
        x = hp(nz(d), 4)
        t = np.arange(len(x)) / SR
        fl = 0.55 + 0.45 * np.abs(np.sin(2 * np.pi * 6.1 * t) * np.sin(2 * np.pi * 1.7 * t + 0.5))
        return (x * fl * 0.5 + hp(clicks(d, 40, 0.004, 0.008), 3)) * env(len(x), 0.03, 0.1)

    def tone(f, L, k):
        t = np.arange(L) / SR
        return np.sin(2 * np.pi * f * t) * dec(L, k)

    def thock():
        L = int(SR * 0.12)
        return tone(180, L, 14) * 0.8 + hp(rng.standard_normal(L), 3) * dec(L, 60) * 0.6

    def tick(f=2600):
        L = int(SR * 0.05)
        return tone(f, L, 30) + hp(rng.standard_normal(L), 2) * dec(L, 80) * 0.5

    def clink(f=3400):
        L = int(SR * 0.5)
        t = np.arange(L) / SR
        return (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 2.71 * t)) * dec(L, 9)

    def pour(d):
        x = bp(nz(d), 400, 4000)
        t = np.arange(len(x)) / SR
        return x * (0.7 + 0.3 * np.sin(2 * np.pi * 13 * t)) * env(len(x), 0.05, 0.12)

    def water(d):
        x = bp(nz(d), 250, 3500)
        t = np.arange(len(x)) / SR
        return x * (0.4 + 0.6 * np.abs(np.sin(2 * np.pi * 3.3 * t) * np.sin(2 * np.pi * 1.1 * t + 1))) * env(len(x), 0.05, 0.15)

    def bubbles(d):
        x = np.zeros(int(SR * d))
        for s in rng.uniform(0, d, int(d * 40)):
            i, L = int(s * SR), int(SR * 0.03)
            t = np.arange(L) / SR
            f = rng.uniform(250, 700)
            if i + L < len(x):
                x[i:i + L] += np.sin(2 * np.pi * (f + f * 3 * t / 0.03) * t) * dec(L, 8)
        return x

    def rustle(d):
        x = bp(nz(d), 800, 6000)
        t = np.arange(len(x)) / SR
        return x * (0.3 + 0.7 * np.abs(np.sin(2 * np.pi * 2.5 * t))) * env(len(x), 0.04, 0.1)

    def slurp(d):
        x, y = nz(d), None
        y = np.zeros_like(x)
        for a in range(0, len(x), 480):
            k = int(60 + (6 - 60) * a / len(x))
            seg = x[a:a + 480]
            if len(seg) > k:
                y[a:a + 480] = hp(lp(seg, k), max(2, k // 2))
        t = np.arange(len(x)) / SR
        return y * env(len(x), 0.05, 0.08) * np.sin(np.pi * t / d)

    # room tone + a little crackle under everything
    br = np.cumsum(rng.standard_normal(n))
    br -= lp(br, 4800)
    out += br / (np.abs(br).max() + 1e-9) * 0.012
    out += clicks(total, 2)[:n] * 0.06

    t0 = 0.0
    for s in shots:
        d = float(s["dur"])
        text = " ".join([s.get("beat", ""), s.get("hands", "")] + list(s.get("keyframes", []))).lower()
        hit = {c for c, words in CUES.items() if any(w in text for w in words)}
        first = "HOOK" in s.get("beat", "").upper()
        if "sizzle" in hit:
            place(sizzle(d + 0.1), t0 + 0.05, 1.0 if first or "into" in text or "hits" in text else 0.8)
        if "fire" in hit:
            place(clicks(d, 28), t0, 0.35)
            place(lp(nz(d), 40) / 3 * env(int(SR * d), 0.08, 0.3), t0, 0.5)
        if "strike" in hit:
            L = int(SR * 0.25)
            place(bp(rng.standard_normal(L), 1000, 8000) * dec(L, 7), t0 + 0.05, 0.6)
        if "knife" in hit:
            k, step = 0, 0.17
            while k * step < d - 0.06:
                place(thock(), t0 + 0.05 + k * step, 0.9 if k == 0 else 0.7)
                k += 1
        if "pour" in hit:
            place(pour(min(d, 0.9)), t0 + 0.03, 0.45)
        if "water" in hit:
            place(water(d), t0, 0.45)
        if "boil" in hit:
            place(bubbles(d), t0, 0.35)
        if "patter" in hit:
            place(clicks(min(d, 0.5), 80, 0.003, 0.01), t0 + 0.05, 0.4)
        if "thump" in hit:
            L = int(SR * 0.2)
            place(tone(95, L, 12), t0 + d * 0.4, 0.7)
        if "clink" in hit:
            place(clink(rng.uniform(2900, 3600)), t0 + d * 0.5, 0.15)
        if "tick" in hit:
            place(tick(), t0 + 0.05, 0.4)
        if "slurp" in hit:
            place(slurp(min(0.5, d * 0.6)), t0 + d * 0.3, 0.55)
            if d > 1.2:
                place(slurp(0.45), t0 + d * 0.7, 0.45)
        if "rustle" in hit:
            place(rustle(d * 0.9), t0 + 0.02, 0.25)
        if "steam" in hit or not hit:
            place(hp(nz(d), 3) * env(int(SR * d), 0.2, 0.3), t0, 0.04)
        t0 += d
    return out / (np.abs(out).max() + 1e-9) * 0.9


def clip_sound(shots, frames):
    """(path, at, start, speed, dur) for every shot whose own video clip has sound."""
    items, t0 = [], 0.0
    for s in shots:
        d = float(s["dur"])
        for ext in (".mp4", ".mov", ".webm", ".m4v"):
            p = frames / f"{s['id']}{ext}" if frames else None
            if p and p.exists():
                r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
                                    "stream=index", "-of", "csv=p=0", str(p)], capture_output=True, text=True)
                if r.stdout.strip():
                    items.append((p, t0, float(s.get("clip_start", 0)), float(s.get("clip_speed", 1)), d))
                break
        t0 += d
    return items


def write_wav(path, x):
    import numpy as np
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def measure(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af",
                        "aformat=channel_layouts=stereo,loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    return float(json.loads(re.findall(r"\{[^{}]*\}", r.stderr)[-1])["input_i"])


def loudnorm(src, dst, target=-14.0):
    """Gain plus a limiter (peaks under -1.4 dB), repeated until the result is within 0.4 LU of target."""
    gain = target - measure(src)
    for _ in range(4):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af",
                        f"aformat=channel_layouts=stereo,volume={gain:.2f}dB,"
                        "alimiter=limit=0.85:attack=2:release=60:level=false,aresample=48000", str(dst)], check=True)
        miss = target - measure(dst)
        if abs(miss) < 0.4:
            break
        gain += miss


def handle_png(text, width, size, path):
    from PIL import Image, ImageDraw, ImageFont
    px = max(12, int(width * size))
    font = None
    for f in ("Inter-ExtraBold.otf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf", "arialbd.ttf", "Arial.ttf",
              "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf"):
        try:
            font = ImageFont.truetype(f, px)
            break
        except OSError:
            continue
    font = font or ImageFont.load_default()
    pad = px // 4
    box = ImageDraw.Draw(Image.new("RGBA", (1, 1))).textbbox((0, 0), text, font=font)
    img = Image.new("RGBA", (box[2] + pad * 2 + 4, box[3] + pad * 2 + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((pad + 2, pad + 2), text, font=font, fill=(0, 0, 0, 115))
    d.text((pad, pad), text, font=font, fill=(255, 255, 255, 220))
    img.save(path)


def main():
    args = parse()
    if args.world and not args.handle:
        wp = Path(args.world)
        wp = wp / "world.json" if wp.is_dir() else wp
        args.handle = json.loads(wp.read_text(encoding="utf-8")).get("handle") or None
    sheet_path = Path(args.shotsheet)
    sheet = json.loads(sheet_path.read_text(encoding="utf-8"))
    shots = sheet["shots"]
    dur, w, h = probe(args.video)
    frames = Path(args.frames) if args.frames else sheet_path.parent / "frames"
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        write_wav(td / "foley.wav", foley(shots, dur, args.seed))
        clips = clip_sound(shots, frames if frames.exists() else None)
        inputs, chains, labels = ["-i", str(td / "foley.wav")], [], ["[0:a]"]
        for k, (p, at, start, speed, d) in enumerate(clips, start=1):
            inputs += ["-ss", f"{start}", "-t", f"{d * speed + 0.1}", "-i", str(p)]
            tempo = []
            sp = speed
            while sp > 2.0:
                tempo.append("atempo=2.0")
                sp /= 2.0
            tempo.append(f"atempo={sp:.4f}")
            gain = f"volume={args.clip_gain}dB," if args.clip_gain else "dynaudnorm=f=150:g=15,"
            chains.append(f"[{k}:a]{','.join(tempo)},highpass=f=60,{gain}afade=t=out:st={max(0, d - 0.25)}:d=0.25,"
                          f"adelay={int(at * 1000)}:all=1,apad=whole_dur={dur}[c{k}]")
            labels.append(f"[c{k}]")
        mix = td / "mix.wav"
        graph = ";".join(chains + [f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=first,lowpass=f=13000,aformat=channel_layouts=stereo[a]"]) \
            if chains else "[0:a]lowpass=f=13000,aformat=channel_layouts=stereo[a]"
        subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", graph, "-map", "[a]",
                        "-t", f"{dur}", str(mix)], check=True)
        loud = td / "loud.wav"
        loudnorm(mix, loud)
        if args.sound_only:
            loud.replace(out)
            print(f"wrote {out}")
            return

        audio_kbps = 160
        vkbps = max(800, int(args.target_mb * 8 * 1024 / dur - audio_kbps) * 0.96)
        cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(args.video), "-i", str(loud)]
        if args.handle:
            handle_png(args.handle, w, args.handle_size, td / "handle.png")
            cmd += ["-i", str(td / "handle.png"), "-filter_complex",
                    f"[0:v][2:v]overlay=x={int(w * 0.04)}:y={int(h * 0.068)},format=yuv420p[v]", "-map", "[v]"]
        else:
            cmd += ["-map", "0:v"]
        cmd += ["-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-b:v", f"{vkbps:.0f}k",
                "-maxrate", f"{vkbps * 1.6:.0f}k", "-bufsize", f"{vkbps * 3:.0f}k", "-pix_fmt", "yuv420p",
                "-profile:v", "high", "-movflags", "+faststart", "-c:a", "aac", "-b:a", f"{audio_kbps}k",
                "-shortest", str(out)]
        subprocess.run(cmd, check=True)
    mb = out.stat().st_size / 1024 / 1024
    print(f"wrote {out} ({w}x{h}, {dur:.2f} s, {mb:.1f} MB, ASMR -14 LUFS, {len(clips)} clip sound(s) kept)")


if __name__ == "__main__":
    main()
