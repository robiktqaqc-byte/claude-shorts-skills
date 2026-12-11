#!/usr/bin/env python3
"""Animate the Gemini keyframes of a shot sheet into one vertical MP4.

Each shot gets its duration from the shot sheet and is animated from its 1-3 still keyframes:
  motion      push_in, pull_out, pan_left, pan_right, tilt_up, tilt_down, still, shake
  keyframes   several stills in one shot dissolve into each other (the "AI morph" look)
  transition  "cut" (hard cut) or "morph" (0.25 s dissolve) into the next shot

Images are read from <frames>/<id><a|b|c>.png (also .jpg/.jpeg/.webp), any size: they are cover-fitted.
--placeholders draws labelled cards for missing images, to check timing before generating anything.

Example:
  python assemble.py shotsheet.json --frames frames --out out/short.mp4
  python assemble.py shotsheet.json --placeholders --out out/timing_test.mp4
Needs ffmpeg on PATH and Pillow (pip install pillow).
"""
import argparse
import json
import math
import random
import shutil
import subprocess
import sys
from pathlib import Path

LETTERS = "abcdefgh"
EXTS = (".png", ".jpg", ".jpeg", ".webp")
MORPH = 0.25       # seconds of dissolve between shots with transition "morph"
KF_FADE = 0.25     # seconds of dissolve between keyframes inside a shot
HEADROOM = 1.25    # keyframes are pre-scaled to this x output size, so zooms stay sharp


def ease(p):
    p = min(max(p, 0.0), 1.0)
    return p * p * (3 - 2 * p)


def motion_at(kind, p, lt, rng_seed):
    """Return zoom and offset (dx, dy as -1..1 of the free margin) at progress p / local time lt."""
    e = ease(p)
    if kind == "push_in":
        return 1.0 + 0.08 * e, 0.0, 0.0
    if kind == "pull_out":
        return 1.08 - 0.08 * e, 0.0, 0.0
    if kind == "pan_left":
        return 1.10, 0.8 - 1.6 * e, 0.0
    if kind == "pan_right":
        return 1.10, -0.8 + 1.6 * e, 0.0
    if kind == "tilt_up":
        return 1.10, 0.0, 0.8 - 1.6 * e
    if kind == "tilt_down":
        return 1.10, 0.0, -0.8 + 1.6 * e
    if kind == "shake":
        amp = math.exp(-lt * 9.0)
        r = random.Random(rng_seed + int(lt * 30))
        return 1.05 + 0.01 * e, amp * r.uniform(-0.35, 0.35), amp * r.uniform(-0.35, 0.35)
    # still: a slow breath so the frame never looks frozen
    return 1.02 + 0.01 * math.sin(lt * 2.5), 0.0, 0.0


def main():
    ap = argparse.ArgumentParser(description="Animate shot-sheet keyframes into a vertical MP4 (no AI video needed).")
    ap.add_argument("shotsheet", help="shot sheet JSON")
    ap.add_argument("--frames", default=None, help="folder with the keyframes (default: frames/ next to the sheet)")
    ap.add_argument("--out", default="out/montage.mp4", help="output MP4")
    ap.add_argument("--placeholders", action="store_true", help="draw labelled cards for missing keyframes")
    ap.add_argument("--audio", default=None, help="optional audio file to mux in (cut to the video length)")
    ap.add_argument("--crf", type=int, default=18, help="x264 quality (lower = better, bigger)")
    args = ap.parse_args()

    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        sys.exit("Pillow is not installed: pip install pillow")
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is not on PATH")

    sheet_path = Path(args.shotsheet)
    sheet = json.loads(sheet_path.read_text(encoding="utf-8"))
    W, H = (int(v) for v in sheet.get("size", "1080x1920").lower().split("x"))
    fps = int(sheet.get("fps", 30))
    frames_dir = Path(args.frames) if args.frames else sheet_path.with_name("frames")
    SW, SH = int(W * HEADROOM), int(H * HEADROOM)

    def font(size):
        try:
            return ImageFont.load_default(size=size)
        except TypeError:  # Pillow < 10.1
            return ImageFont.load_default()

    def placeholder(i, shot, k):
        hue = (i * 47) % 360
        img = Image.new("RGB", (SW, SH), f"hsl({hue},45%,35%)")
        d = ImageDraw.Draw(img)
        for x in range(0, SW, SW // 8):
            d.line([(x, 0), (x, SH)], fill=f"hsl({hue},45%,45%)", width=3)
        for y in range(0, SH, SH // 14):
            d.line([(0, y), (SW, y)], fill=f"hsl({hue},45%,45%)", width=3)
        d.text((SW * 0.08, SH * 0.40), f"#{shot['id']}{LETTERS[k]}  {shot['beat']}", fill="white", font=font(90))
        d.text((SW * 0.08, SH * 0.47), shot["keyframes"][k][:60], fill="white", font=font(40))
        return img

    def cover(img):
        img = img.convert("RGB")
        s = max(SW / img.width, SH / img.height)
        img = img.resize((max(SW, round(img.width * s)), max(SH, round(img.height * s))), Image.LANCZOS)
        x, y = (img.width - SW) // 2, (img.height - SH) // 2
        return img.crop((x, y, x + SW, y + SH))

    # load keyframes
    shots = sheet["shots"]
    missing = []
    images = []
    for i, shot in enumerate(shots):
        row = []
        for k in range(len(shot["keyframes"])):
            base = frames_dir / f"{shot['id']}{LETTERS[k]}"
            f = next((base.with_suffix(e) for e in EXTS if base.with_suffix(e).exists()), None)
            if f:
                row.append(cover(Image.open(f)))
            elif args.placeholders:
                row.append(placeholder(i, shot, k))
            else:
                missing.append(base.name + ".png")
        images.append(row)
    if missing:
        sys.exit(f"missing keyframes in {frames_dir}: {', '.join(missing)}\n(use --placeholders to test timing)")

    starts, t = [], 0.0
    for s in shots:
        starts.append(t)
        t += s["dur"]
    total = t
    n_frames = round(total * fps)

    def render_shot(i, lt):
        shot = shots[i]
        dur = shot["dur"]
        kfs = images[i]
        seg = dur / len(kfs)
        # which keyframe, with a dissolve around each keyframe boundary
        pos = min(max(lt, 0.0), dur - 1e-6) / seg
        k = int(pos)
        img = kfs[k]
        fade = min(KF_FADE, seg * 0.6)
        if k + 1 < len(kfs):
            into_next = (k + 1) * seg - lt
            if into_next < fade / 2:
                img = Image.blend(img, kfs[k + 1], 0.5 - into_next / fade)
        if k > 0:
            since = lt - k * seg
            if since < fade / 2:
                img = Image.blend(kfs[k - 1], img, 0.5 + since / fade)
        z, dx, dy = motion_at(shot.get("motion", "push_in"), lt / dur, max(lt, 0.0), i * 1000)
        # output pixel (x, y) -> source pixel
        a = HEADROOM / z
        mx, my = (SW - W * a) / 2, (SH - H * a) / 2
        cx = mx + dx * mx
        cy = my + dy * my
        return img.transform((W, H), Image.AFFINE, (a, 0, cx, 0, a, cy), resample=Image.BICUBIC)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(fps), "-i", "-"]
    if args.audio:
        cmd += ["-i", args.audio, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", str(args.crf), "-preset", "medium",
            "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    i = 0
    for f in range(n_frames):
        t = (f + 0.5) / fps
        while i + 1 < len(shots) and t >= starts[i + 1]:
            i += 1
        frame = render_shot(i, t - starts[i])
        # morph windows around shot boundaries
        if i + 1 < len(shots) and shots[i].get("transition", "cut") == "morph":
            to_end = starts[i + 1] - t
            if to_end < MORPH / 2:
                frame = Image.blend(frame, render_shot(i + 1, t - starts[i + 1]), 0.5 - to_end / MORPH)
        if i > 0 and shots[i - 1].get("transition", "cut") == "morph":
            since = t - starts[i]
            if since < MORPH / 2:
                frame = Image.blend(render_shot(i - 1, t - starts[i - 1]), frame, 0.5 + since / MORPH)
        proc.stdin.write(frame.tobytes())
        if f % fps == 0:
            print(f"\r{f / fps:4.1f} / {total:.1f} s", end="", flush=True)
    proc.stdin.close()
    if proc.wait() != 0:
        sys.exit("ffmpeg failed")
    print(f"\rwrote {out} ({W}x{H}, {fps} fps, {total:.2f} s, {len(shots)} shots)")


if __name__ == "__main__":
    main()
