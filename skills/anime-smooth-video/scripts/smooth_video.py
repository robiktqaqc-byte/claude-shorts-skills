#!/usr/bin/env python3
"""Join images into one smooth vertical video in the house painted-anime look, the same way every time.

All look settings come from preset.json (next to this skill), so every video matches:
  transition  per pair, picked automatically: an optical-flow MORPH when the two images are the same scene (shapes
              travel instead of ghosting), a soft warm DISSOLVE when they are different scenes
  camera      one slow push-in with a gentle sway over the whole video, so it never freezes between images
  grade       warm colour, lifted shadows, soft highlight glow, vignette, light film grain
  audio       optional --music file: faded in and out, loudness -14 LUFS
Outputs <out>.mp4, <out>_timeline.json (the timing of every image) and, with --ae, <out>_ae.jsx: a script that
builds the same timeline as an editable After Effects comp (File > Scripts > Run Script File).

Images are taken in natural name order (01.png, 2.png, 10.png ...): png/jpg/jpeg/webp, any size (cover-fitted).

Example:
  python smooth_video.py frames/ --out out/video.mp4 --ae
  python smooth_video.py frames/ --check-only
  python smooth_video.py frames/ --out out/video.mp4 --duration 20 --music song.mp3 --loop
Needs ffmpeg on PATH, numpy and Pillow; OpenCV for the morph (pip install opencv-python-headless numpy pillow).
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
HEADROOM = 1.12    # images are pre-scaled to this x output size, so the push-in stays sharp
FLOW_W = 540       # optical flow is computed at this width (faster, and smoother on painted images)
DEFAULT_PRESET = Path(__file__).resolve().parent.parent / "preset.json"


def natural_key(p):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", p.name)]


def smooth(p):
    p = min(max(p, 0.0), 1.0)
    return p * p * p * (p * (6 * p - 15) + 10)   # smootherstep: no visible start or stop


def grade_filter(g):
    """ffmpeg filter graph for the painted-anime grade (input [0:v], output [v])."""
    w = g["warmth"]
    chain = (f"[0:v]eq=saturation={g['saturation']}:gamma=1.0,"
             f"colorbalance=rs={w}:gs={w / 3:.4f}:bs={-w}:rm={w / 2:.4f}:bm={-w / 2:.4f},"
             f"curves=all='0/{g['lift_shadows']} 1/1'[base];"
             f"[base]split[a][b];[b]gblur=sigma={g['glow_radius']},curves=all='0/0 0.6/0.3 1/1'[gl];"
             f"[a][gl]blend=all_mode=screen:all_opacity={g['glow']}[gw];"
             f"[gw]vignette=angle={g['vignette'] * math.pi / 2:.4f},noise=alls={g['grain']}:allf=t,format=yuv420p[v]")
    return chain


def main():
    ap = argparse.ArgumentParser(description="Images -> one smooth vertical video in the house painted-anime look.")
    ap.add_argument("frames", help="folder with the images, in name order")
    ap.add_argument("--out", default="out/video.mp4", help="output MP4 (default out/video.mp4)")
    ap.add_argument("--preset", default=str(DEFAULT_PRESET), help="look preset JSON (default: the skill's preset)")
    ap.add_argument("--duration", type=float, default=None,
                    help="video length in seconds (default: preset seconds_per_image x number of images)")
    ap.add_argument("--transition", choices=("auto", "morph", "dissolve"), default="auto",
                    help="auto (default): morph same-scene pairs, dissolve the rest")
    ap.add_argument("--loop", action="store_true", help="the last image flows back into the first one")
    ap.add_argument("--music", default=None, help="audio file for the soundtrack (cut, faded, -14 LUFS)")
    ap.add_argument("--no-grade", action="store_true", help="skip the colour grade, glow, vignette and grain")
    ap.add_argument("--ae", action="store_true", help="also write an After Effects script that builds the comp")
    ap.add_argument("--check-only", action="store_true", help="only check the images and plan, render nothing")
    ap.add_argument("--crf", type=int, default=17, help="x264 quality (lower = better, bigger)")
    args = ap.parse_args()

    try:
        import numpy as np
        from PIL import Image
    except ImportError:
        sys.exit("needs numpy and Pillow: pip install numpy pillow")
    try:
        import cv2
    except ImportError:
        cv2 = None
        print("OpenCV not installed (pip install opencv-python-headless): every transition is a dissolve",
              file=sys.stderr)
    if not args.check_only and not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is not on PATH")

    P = json.loads(Path(args.preset).read_text(encoding="utf-8"))
    folder = Path(args.frames)
    files = sorted((p for p in folder.iterdir() if p.suffix.lower() in EXTS), key=natural_key)
    if len(files) < 2:
        sys.exit(f"need at least 2 images in {folder}")
    W, H = (int(v) for v in P["size"].lower().split("x"))
    fps = int(P["fps"])
    hw, hh = int(W * HEADROOM) // 2 * 2, int(H * HEADROOM) // 2 * 2
    n = len(files)
    n_tr = n if args.loop else n - 1
    hold = min(max(float(P["hold"]), 0.0), 0.9)
    tail = 0.0 if args.loop else float(P["last_hold"])
    total = args.duration if args.duration else float(P["seconds_per_image"]) * n_tr + tail
    seg = (total - tail) / n_tr            # seconds per image: hold, then the transition into the next
    if seg < 0.15:
        sys.exit(f"{n} images in {total} s is too fast; raise --duration")
    tr_p, cam = P["transition"], P["camera"]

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
        """How far apart two images are after aligning them (0 = the same picture)."""
        ga, gb = small_gray(a), small_gray(b)
        if flow_engine is None:
            return float(np.abs(ga.astype(np.float32) - gb).mean() / 255.0)
        fab = flow_engine.calc(ga, gb, None)
        h, w = ga.shape
        sx, sy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
        aligned = cv2.remap(gb, sx + fab[..., 0], sy + fab[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        resid = float(np.abs(aligned.astype(np.float32) - ga).mean() / 255.0)
        return resid + 0.5 * float(np.hypot(fab[..., 0], fab[..., 1]).mean() / w)

    # plan every transition first: cheap, and the user sees it before waiting for a render
    scores, kinds = [], []
    first = prev = load(0)
    for i in range(n_tr):
        nxt = first if (args.loop and i == n - 1) else load(i + 1)
        s = jump_score(prev, nxt)
        scores.append(s)
        if args.transition == "dissolve" or cv2 is None:
            kinds.append("dissolve")
        elif args.transition == "morph":
            kinds.append("morph")
        else:
            kinds.append("morph" if s <= float(tr_p["flow_max_jump"]) else "dissolve")
        prev = nxt
    n_m = kinds.count("morph")
    print(f"{n} images, {total:.1f} s, {seg:.2f} s each ({seg * hold:.2f} s hold + {seg * (1 - hold):.2f} s "
          f"transition): {n_m} morph, {n_tr - n_m} dissolve")
    median = sorted(scores)[len(scores) // 2]
    for i in range(n_tr):
        if kinds[i] == "morph" and scores[i] > max(0.02, 4 * median):
            print(f"WARN jump {scores[i]:.3f} (median {median:.3f}): {files[i].name} -> {files[(i + 1) % n].name}:"
                  f" a big step for a morph; an image in between makes it smoother")

    out = Path(args.out)
    timeline = {"preset": P["name"], "size": P["size"], "fps": fps, "duration": round(total, 4),
                "hold": hold, "loop": args.loop, "images": []}
    for i in range(n):
        start = i * seg
        end = total if (i == n - 1 and not args.loop) else start + seg
        timeline["images"].append({
            "file": str(files[i].resolve()), "start": round(start, 4), "end": round(end, 4),
            "transition_out": kinds[i] if i < n_tr else None,
            "transition_start": round(start + seg * hold, 4) if i < n_tr else None,
            "jump": round(scores[i], 4) if i < n_tr else None})
    if args.check_only:
        for im in timeline["images"]:
            print(f"  {Path(im['file']).name:24s} {im['start']:6.2f}-{im['end']:6.2f} s  -> {im['transition_out']}")
        return

    out.parent.mkdir(parents=True, exist_ok=True)
    tl_path = out.with_name(out.stem + "_timeline.json")
    tl_path.write_text(json.dumps(timeline, indent=2), encoding="utf-8")

    vf = ["-vf", "format=yuv420p"] if args.no_grade else ["-filter_complex", grade_filter(P["grade"]), "-map", "[v]"]
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(fps), "-i", "-"]
    if args.music:
        a = P["audio"]
        cmd += ["-i", args.music]
        vf += ["-map", "1:a", "-af", f"afade=t=in:d={a['fade_in']},afade=t=out:st={max(total - a['fade_out'], 0)}:"
               f"d={a['fade_out']},loudnorm=I={a['loudness_lufs']}:TP=-1.5", "-c:a", "aac", "-b:a", "192k",
               "-t", f"{total}"]
    cmd += vf + ["-c:v", "libx264", "-preset", "medium", "-crf", str(args.crf), "-movflags", "+faststart", str(out)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    frames_total = int(round(total * fps))
    if cv2 is not None:
        gx, gy = np.meshgrid(np.arange(hw, dtype=np.float32), np.arange(hh, dtype=np.float32))
    warm = np.array([255, 236, 205], dtype=np.float32)

    def flows(a, b):
        ga, gb = small_gray(a), small_gray(b)
        k = hw / ga.shape[1]
        return [cv2.resize(flow_engine.calc(x, y, None), (hw, hh), interpolation=cv2.INTER_LINEAR) * k
                for x, y in ((ga, gb), (gb, ga))]

    def blend(a, b, fl, t, kind):
        if t <= 0:
            return a
        if kind == "morph":
            # warp A forward by t and B backward by (1-t), then blend: shapes travel instead of ghosting
            fab, fba = fl
            a = cv2.remap(a, gx - t * fab[..., 0], gy - t * fab[..., 1], cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REFLECT)
            b = cv2.remap(b, gx - (1 - t) * fba[..., 0], gy - (1 - t) * fba[..., 1], cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REFLECT)
            return a * (1 - t) + b * t
        # soft dissolve through a little warm light, like sun on paper
        mix = a * (1 - t) + b * t
        k = float(tr_p["dissolve_light"]) * math.sin(math.pi * t)
        return mix * (1 - k) + warm * k

    def camera(img, p):
        """Slow push-in with a gentle sideways sway over the whole video (p = 0..1), sub-pixel smooth."""
        scale = 1 + float(cam["push_in"]) * smooth(p)
        cw, ch = hw / scale, hh / scale
        x0 = (hw - cw) / 2 + float(cam["sway"]) * math.sin(p * math.pi) * (hw - cw)
        im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
        return im.transform((W, H), Image.AFFINE, (cw / W, 0, x0, 0, ch / H, (hh - ch) / 2), resample=Image.BICUBIC)

    cur_i, a, b, fl = -1, None, None, None
    for f in range(frames_total):
        t = f / fps
        i = min(int(t // seg), n_tr) if t < seg * n_tr else n_tr
        if i >= n_tr:                     # the held last image
            frame = b if b is not None else load(n - 1)
        else:
            if i != cur_i:
                a = b if (i == cur_i + 1 and b is not None) else load(i)
                b = first if (args.loop and i == n - 1) else load(i + 1)
                fl = flows(a, b) if kinds[i] == "morph" else None
                cur_i = i
            local = (t - i * seg) / seg
            m = smooth((local - hold) / (1 - hold)) if local > hold else 0.0
            frame = blend(a, b, fl, m, kinds[i])
        ff.stdin.write(camera(frame, f / max(frames_total - 1, 1)).tobytes())
        if f % (fps * 2) == 0:
            print(f"  {t:5.1f} / {total:.1f} s", end="\r", flush=True)
    ff.stdin.close()
    if ff.wait() != 0:
        sys.exit("ffmpeg failed")
    print(f"\nwrote {out} ({total:.1f} s) and {tl_path.name}")

    if args.ae:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from ae_export import write_jsx
        jsx = write_jsx(timeline, P, out.with_name(out.stem + "_ae.jsx"), rendered=out.resolve(),
                        music=Path(args.music).resolve() if args.music else None)
        print(f"wrote {jsx.name} (After Effects: File > Scripts > Run Script File)")


if __name__ == "__main__":
    main()
