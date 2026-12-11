#!/usr/bin/env python3
"""Turn a folder of sequential stills (e.g. ~30 Gemini images, each a small step after the previous one) into one
smooth vertical MP4: every image is held briefly, then morphs into the next one.

  morph    "flow" (default, needs OpenCV): optical-flow morph. Both images are warped toward each other while
           they blend, so shapes move instead of ghosting. "fade": a plain soft dissolve (no OpenCV needed).
  camera   one slow push-in with a gentle drift across the WHOLE video, so it never stops between images
           (--drift 0 turns it off).
  check    every pair is scored; pairs that jump too far (a new angle, a new object, a style change) are listed
           as WARN with their file names, so you can regenerate the image in between or remove one.
  --loop   the last image morphs back into the first one, for a seamless Reels/Shorts loop.
  --sheet  also writes a small shot sheet, so finish.py can add the lo-fi track, a chime on the last image
           and the warm grade.

Images are taken in natural name order (01.png, 2.png, 10.png ...); png/jpg/jpeg/webp, any size (cover-fitted).

Example:
  python sequence.py frames/ --out out/seq.mp4 --duration 15 --sheet out/seq_sheet.json
  python finish.py out/seq.mp4 out/seq_sheet.json --out out/seq_final.mp4
Needs ffmpeg on PATH, Pillow and numpy; OpenCV for the flow morph (pip install opencv-python-headless).
"""
import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

EXTS = (".png", ".jpg", ".jpeg", ".webp")
HEADROOM = 1.12    # images are pre-scaled to this x output size, so the slow push-in stays sharp
FLOW_W = 540       # optical flow is computed at this width (faster, and smoother on painted images)


def natural_key(p):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", p.name)]


def smooth(p):
    p = min(max(p, 0.0), 1.0)
    return p * p * p * (p * (6 * p - 15) + 10)   # smootherstep: no visible start or stop of the morph


def main():
    ap = argparse.ArgumentParser(description="Sequential stills -> one smooth vertical MP4 (optical-flow morphs).")
    ap.add_argument("frames", help="folder with the images, in name order")
    ap.add_argument("--out", default="out/sequence.mp4", help="output MP4")
    ap.add_argument("--duration", type=float, default=15.0, help="video length in seconds (default 15)")
    ap.add_argument("--hold", type=float, default=0.3,
                    help="part of each image's time it stands still before morphing, 0-0.9 (default 0.3)")
    ap.add_argument("--last-hold", type=float, default=0.6, help="extra seconds on the last image (not with --loop)")
    ap.add_argument("--morph", choices=("flow", "fade"), default="flow", help="flow (OpenCV) or a plain dissolve")
    ap.add_argument("--drift", type=float, default=0.06, help="total slow push-in over the video (0 = static)")
    ap.add_argument("--loop", action="store_true", help="morph the last image back into the first one")
    ap.add_argument("--size", default="1080x1920", help="output size WxH (default 1080x1920)")
    ap.add_argument("--fps", type=int, default=30, help="frames per second (default 30)")
    ap.add_argument("--crf", type=int, default=18, help="x264 quality (lower = better, bigger)")
    ap.add_argument("--warn", type=float, default=4.0,
                    help="a pair is a WARN when its jump is this many times the median jump (default 4)")
    ap.add_argument("--sheet", default=None, help="also write a shot sheet JSON here, for finish.py")
    ap.add_argument("--check-only", action="store_true", help="only score the pairs, render nothing")
    args = ap.parse_args()

    try:
        import numpy as np
        from PIL import Image
    except ImportError:
        sys.exit("needs numpy and Pillow: pip install numpy pillow")
    cv2 = None
    if args.morph == "flow":
        try:
            import cv2
        except ImportError:
            print("OpenCV not installed (pip install opencv-python-headless): using --morph fade", file=sys.stderr)
            args.morph = "fade"
    if not args.check_only and not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is not on PATH")

    folder = Path(args.frames)
    files = sorted((p for p in folder.iterdir() if p.suffix.lower() in EXTS), key=natural_key)
    if len(files) < 2:
        sys.exit(f"need at least 2 images in {folder}")
    W, H = (int(v) for v in args.size.lower().split("x"))
    hw, hh = int(W * HEADROOM) // 2 * 2, int(H * HEADROOM) // 2 * 2
    n = len(files)
    n_tr = n if args.loop else n - 1
    hold = min(max(args.hold, 0.0), 0.9)
    tail = 0.0 if args.loop else max(args.last_hold, 0.0)
    seg = (args.duration - tail) / n_tr          # seconds per image: hold, then morph to the next
    if seg < 0.15:
        sys.exit(f"{n} images in {args.duration} s is too fast; raise --duration")

    def load(i):
        img = Image.open(files[i % n]).convert("RGB")
        s = max(hw / img.width, hh / img.height)
        img = img.resize((max(hw, round(img.width * s)), max(hh, round(img.height * s))), Image.LANCZOS)
        x, y = (img.width - hw) // 2, (img.height - hh) // 2
        return np.asarray(img.crop((x, y, x + hw, y + hh)), dtype=np.float32)

    def small_gray(a):
        g = a @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
        h = round(FLOW_W * hh / hw)
        return np.asarray(Image.fromarray(g.astype(np.uint8)).resize((FLOW_W, h), Image.BILINEAR))

    flow_engine = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM) if cv2 else None

    def jump_score(a, b):
        """How far apart two images are after aligning them (0 = same picture). Without OpenCV: plain difference."""
        ga, gb = small_gray(a), small_gray(b)
        if flow_engine is None:
            return float(np.abs(ga.astype(np.float32) - gb).mean() / 255.0)
        fab = flow_engine.calc(ga, gb, None)
        h, w = ga.shape
        sx, sy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
        aligned = cv2.remap(gb, sx + fab[..., 0], sy + fab[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        resid = float(np.abs(aligned.astype(np.float32) - ga).mean() / 255.0)
        motion = float(np.hypot(fab[..., 0], fab[..., 1]).mean() / w)
        return resid + 0.5 * motion

    def flows(a, b):
        """Optical flow both ways, computed small and scaled up to the working size (None for --morph fade)."""
        if args.morph != "flow":
            return None
        ga, gb = small_gray(a), small_gray(b)
        k = hw / ga.shape[1]
        return [cv2.resize(flow_engine.calc(x, y, None), (hw, hh), interpolation=cv2.INTER_LINEAR) * k
                for x, y in ((ga, gb), (gb, ga))]

    # score every pair first: cheap, and the user sees bad pairs before waiting for a render
    print(f"{n} images, {seg:.2f} s each ({seg * hold:.2f} s hold + {seg * (1 - hold):.2f} s {args.morph} morph)")
    scores = []
    prev = load(0)
    first = prev
    for i in range(n_tr):
        nxt = first if (args.loop and i == n - 1) else load(i + 1)
        scores.append(jump_score(prev, nxt))
        prev = nxt
    worst = sorted(range(n_tr), key=lambda i: -scores[i])
    median = sorted(scores)[len(scores) // 2]
    limit = max(0.02, args.warn * median)
    bad = [i for i in worst if scores[i] > limit]
    for i in bad:
        print(f"WARN jump {scores[i]:.3f} (median {median:.3f}): {files[i].name} -> {files[(i + 1) % n].name}")
    for i in range(n):   # an image in two WARN pairs is the odd one out
        if i in bad and (i - 1) % n_tr in bad and i - 1 >= -int(args.loop):
            print(f"  -> {files[i].name} is the odd one out: regenerate it as a step between its neighbours")
    if bad:
        print("  fix: regenerate one image of each pair as a smaller step, or add an image in between")
    if not bad:
        print(f"all pairs smooth (worst {scores[worst[0]]:.3f}: {files[worst[0]].name})")
    if args.check_only:
        return

    if args.sheet:
        shots = []
        for i in range(n):
            d = seg if (i < n - 1 or args.loop) else tail
            beat = "PAYOFF" if i == n - 1 else "SEQUENCE"
            if d > 0:
                shots.append({"id": f"{i + 1:02d}", "beat": beat, "dur": round(d, 4), "motion": "still",
                              "transition": "morph", "keyframes": [files[i].stem]})
        if not args.loop and tail == 0:
            shots[-1]["beat"] = "PAYOFF"
        sheet = {"title": folder.name, "size": f"{W}x{H}", "fps": args.fps, "shots": shots}
        Path(args.sheet).parent.mkdir(parents=True, exist_ok=True)
        Path(args.sheet).write_text(json.dumps(sheet, indent=2), encoding="utf-8")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(args.fps), "-i", "-", "-c:v", "libx264", "-preset", "medium",
           "-crf", str(args.crf), "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    total = args.duration
    frames_total = int(round(total * args.fps))
    if cv2 is not None:
        gx, gy = np.meshgrid(np.arange(hw, dtype=np.float32), np.arange(hh, dtype=np.float32))

    def morph(a, b, fl, t):
        if t <= 0:
            return a
        if flows is None:
            return a * (1 - t) + b * t
        fab, fba = fl
        # warp A forward by t and B backward by (1-t), then blend: shapes travel instead of ghosting
        wa = cv2.remap(a, gx - t * fab[..., 0], gy - t * fab[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        wb = cv2.remap(b, gx - (1 - t) * fba[..., 0], gy - (1 - t) * fba[..., 1], cv2.INTER_LINEAR,
                       borderMode=cv2.BORDER_REFLECT)
        return wa * (1 - t) + wb * t

    def camera(img, p):
        """Slow push-in with a gentle sideways drift over the whole video (p = 0..1), sub-pixel smooth."""
        # crop size in source pixels: the full headroom image at p=0, shrinking by the drift
        scale = 1 + args.drift * smooth(p) if args.drift > 0 else 1.0
        cw, ch = hw / scale, hh / scale
        sway = 0.25 * math.sin(p * math.pi) * (hw - cw) if args.drift > 0 else 0.0
        x0, y0 = (hw - cw) / 2 + sway, (hh - ch) / 2
        im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
        return im.transform((W, H), Image.AFFINE, (cw / W, 0, x0, 0, ch / H, y0), resample=Image.BICUBIC)

    cur_i, a, b, fl = -1, None, None, None
    for f in range(frames_total):
        t = f / args.fps
        i = min(int(t // seg), n_tr - 1) if t < seg * n_tr else n_tr
        if i >= n_tr:                     # the held last image
            frame = b if b is not None else load(n - 1)
        else:
            if i != cur_i:
                a = load(i) if i != cur_i + 1 or b is None else b
                b = first if (args.loop and i == n - 1) else load(i + 1)
                fl = flows(a, b)
                cur_i = i
            local = (t - i * seg) / seg
            m = smooth((local - hold) / (1 - hold)) if local > hold else 0.0
            frame = morph(a, b, fl, m)
        ff.stdin.write(camera(frame, f / max(frames_total - 1, 1)).tobytes())
        if f % (args.fps * 2) == 0:
            print(f"  {t:5.1f} / {total:.1f} s", end="\r", flush=True)
    ff.stdin.close()
    if ff.wait() != 0:
        sys.exit("ffmpeg failed")
    print(f"\nwrote {out} ({total:.1f} s, {frames_total} frames)")


if __name__ == "__main__":
    main()
