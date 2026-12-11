#!/usr/bin/env python3
"""Animate still drawings like an anime compositing desk: no AI video generator.

For every shot in a shot sheet that has a "cel" block, renders <cels>/<id>.mp4 from:
  drawings  the shot's keyframes <frames>/<id>a.png, b, c... (Gemini or Flow images of the same framing),
            joined by "tween": hold (hand-drawn switches), flow (optical-flow in-betweens: shapes travel),
            dissolve, or cook (the next drawing spreads over the first: browning, sauce spreading)
  layers    objects drawn on flat green (<frames>/<name>.png), cut out and moved along a path with easing,
            smear (motion blur) on fast moves and a soft contact shadow
  fx        procedural effects from fx.py: fire, water, steam, smoke, embers, sizzle, drip, splash, ripple,
            heat_haze, shimmer, sparkle, speedlines, impact
  on        animate on ones, twos or threes (1/2/3), like hand-drawn anime (camera moves stay smooth in
            assemble.py)

The clip is rendered at 1.25x the sheet size, so video-maker's assemble.py can still push in and pan; it picks
<cels>/<id>.mp4 up automatically and adds the camera, transitions and timing.

The cel block (all keys optional):
  "cel": {
    "tween": "flow", "ease": 0.6,            # ease: part of each gap used for the change (1 = all the time)
    "times": [0, 0.6],                       # seconds at which each drawing is fully shown
    "draw_fps": 8, "loop": true,             # or: flipbook timing, cycling a -> b -> c -> a
    "spread": "edges", "region": [x0, y0, x1, y1],   # tween "cook" only
    "on": 2,
    "layers": [{"img": "05k", "path": [[0, 0, -0.2, 0, 1], [0.35, 0, 0, -8, 1]],   # [t, dx, dy, deg, scale]
                "ease": "out", "smear": true, "shadow": 0.35, "pivot": [0.5, 0.6],
                "fade": [[0, 0], [0.1, 1]]}],
    "fx": [{"type": "fire", "region": [0.2, 0.55, 0.8, 0.95]}, {"type": "embers", "region": [0.3, 0.5, 0.7, 0.8]}]
  }

Examples:
  python cel_render.py shotsheet.json                       # all cel shots -> cels/<id>.mp4
  python cel_render.py shotsheet.json --only 05,17 --strip  # plus a strip of 6 frames per shot to check
  python cel_render.py shotsheet.json --regions             # draw fx regions and points on each first drawing
Needs ffmpeg on PATH, OpenCV and numpy (pip install opencv-python-headless numpy).
"""
import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

LETTERS = "abcdefghijkl"
EXTS = (".png", ".jpg", ".jpeg", ".webp")
HEADROOM = 1.25  # same as video-maker/scripts/assemble.py: clips are rendered larger so the camera stays sharp


def ease_fn(name):
    return {
        "linear": lambda p: p,
        "in": lambda p: p ** 3,
        "out": lambda p: 1 - (1 - p) ** 3,
        "snap": lambda p: 1 - (1 - p) ** 5,  # anime: most of the move in the first frames, then settles
    }.get(name, lambda p: p * p * (3 - 2 * p))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("shotsheet", help="shot sheet JSON (video-maker format, shots with a 'cel' block)")
    ap.add_argument("--frames", default=None, help="folder with the drawings (default: frames/ next to the sheet)")
    ap.add_argument("--out", default=None, help="folder for the clips (default: cels/ next to the sheet)")
    ap.add_argument("--only", default=None, help="comma-separated shot ids to render")
    ap.add_argument("--strip", action="store_true", help="also write <id>_strip.jpg: 6 frames to check")
    ap.add_argument("--regions", action="store_true", help="only draw fx regions/points on the first drawings")
    ap.add_argument("--crf", type=int, default=15, help="x264 quality of the clips (lower = better)")
    args = ap.parse_args()

    try:
        import cv2
        import numpy as np
    except ImportError:
        sys.exit("needs OpenCV and numpy: pip install opencv-python-headless numpy")
    if not args.regions and not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is not on PATH")
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here))
    import fx as fxlib
    from cel_key import key_rgb
    from tween import FlowPair, cook, spread_field

    sheet_path = Path(args.shotsheet)
    sheet = json.loads(sheet_path.read_text(encoding="utf-8"))
    W0, H0 = (int(v) for v in sheet.get("size", "1080x1920").lower().split("x"))
    W, H = round(W0 * HEADROOM / 2) * 2, round(H0 * HEADROOM / 2) * 2
    fps = int(sheet.get("fps", 30))
    frames_dir = Path(args.frames) if args.frames else sheet_path.with_name("frames")
    out_dir = Path(args.out) if args.out else sheet_path.with_name("cels")
    out_dir.mkdir(parents=True, exist_ok=True)
    only = set(args.only.split(",")) if args.only else None
    shots = [s for s in sheet["shots"] if "cel" in s and (only is None or s["id"] in only)]
    if not shots:
        sys.exit("no shots with a 'cel' block" + (f" among {args.only}" if only else ""))

    def find(stem):
        return next((frames_dir / f"{stem}{e}" for e in EXTS if (frames_dir / f"{stem}{e}").exists()), None)

    def cover(img):
        s = max(W / img.shape[1], H / img.shape[0])
        img = cv2.resize(img, (max(W, round(img.shape[1] * s)), max(H, round(img.shape[0] * s))),
                         interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
        x, y = (img.shape[1] - W) // 2, (img.shape[0] - H) // 2
        return img[y:y + H, x:x + W]

    def load_rgb(path):
        return cover(cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)).astype(np.float32)

    def load_cel(name):
        p = find(name)
        if p is None:
            return None
        cut = out_dir / "_cut" / f"{name}.png"
        if cut.exists() and cut.stat().st_mtime >= p.stat().st_mtime:
            rgba = cv2.cvtColor(cv2.imread(str(cut), cv2.IMREAD_UNCHANGED), cv2.COLOR_BGRA2RGBA)
        else:
            src = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
            if src.ndim == 3 and src.shape[2] == 4 and src[..., 3].min() < 250:  # already transparent
                rgba = cv2.cvtColor(src, cv2.COLOR_BGRA2RGBA)
            else:
                rgba = np.clip(key_rgb(cv2.cvtColor(src[..., :3], cv2.COLOR_BGR2RGB)), 0, 255).astype(np.uint8)
            cut.parent.mkdir(exist_ok=True)
            cv2.imwrite(str(cut), cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA))
        rgba = cover(rgba).astype(np.float32)
        rgba[..., :3] *= rgba[..., 3:4] / 255  # premultiplied: smears and soft edges stay clean
        return rgba

    # ---------- check every file first ----------
    missing = []
    for s in shots:
        for k in range(len(s.get("keyframes", [])) or 1):
            if find(f"{s['id']}{LETTERS[k]}") is None:
                missing.append(f"{s['id']}{LETTERS[k]}")
        for L in s["cel"].get("layers", []):
            if find(L["img"]) is None:
                missing.append(L["img"])
    if missing:
        sys.exit(f"missing images in {frames_dir}: {', '.join(missing)}")

    for shot in shots:
        sid, dur, cel = shot["id"], float(shot["dur"]), shot["cel"]
        drawings = [load_rgb(find(f"{sid}{LETTERS[k]}")) for k in range(len(shot.get("keyframes", [])) or 1)]

        if args.regions:
            img = np.clip(drawings[0], 0, 255).astype(np.uint8).copy()  # OpenCV 5 draws on 8-bit only
            for e in cel.get("fx", []):
                r = e.get("region")
                if r:
                    cv2.rectangle(img, (int(r[0] * W), int(r[1] * H)), (int(r[2] * W), int(r[3] * H)),
                                  (255, 0, 255), 4)
                    cv2.putText(img, e["type"], (int(r[0] * W) + 8, int(r[1] * H) + 40), cv2.FONT_HERSHEY_SIMPLEX,
                                1.3, (255, 0, 255), 3)
                for p in e.get("points", []) + ([e["at"]] if "at" in e else []):
                    cv2.circle(img, (int(p[0] * W), int(p[1] * H)), 14, (0, 255, 255), 4)
            p = out_dir / f"{sid}_regions.jpg"
            cv2.imwrite(str(p), cv2.cvtColor(np.clip(img, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR))
            print("wrote", p)
            continue

        # ---------- drawing timing ----------
        K = len(drawings)
        mode = cel.get("tween", "flow" if K > 1 else "hold")
        loop = bool(cel.get("loop")) and K > 1
        if "draw_fps" in cel:
            times = [k / float(cel["draw_fps"]) for k in range(K)]
        elif "times" in cel:
            times = [float(v) for v in cel["times"]][:K]
        else:
            times = [dur * 0.8 * k / max(1, K - 1) for k in range(K)]
        period = (times[-1] + (times[1] - times[0] if K > 1 else 1)) if loop else None
        ease_part = float(cel.get("ease", 1.0 if mode == "cook" else 0.6))
        pairs, fields = {}, {}

        def drawing_at(t):
            if K == 1:
                return drawings[0]
            if loop:
                t = t % period
            nxt_times = times[1:] + ([period] if loop else [])
            i = 0
            while i < len(nxt_times) and t >= nxt_times[i]:
                i += 1
            if i >= K - (0 if loop else 1):
                return drawings[-1] if not loop else drawings[i % K]
            j = (i + 1) % K
            span = nxt_times[i] - times[i]
            p = (t - times[i]) / max(span, 1e-6)
            q = min(max((p - (1 - ease_part)) / max(ease_part, 1e-6), 0.0), 1.0)
            if mode == "hold" or q <= 0:
                return drawings[i]
            if mode == "cook":
                if (i, j) not in fields:
                    fields[(i, j)] = spread_field(H, W, cel.get("spread", "edges"), cel.get("region"), seed=i)
                return cook(drawings[i], drawings[j], fields[(i, j)], q)
            q = q * q * (3 - 2 * q)
            if mode == "dissolve":
                return drawings[i] * (1 - q) + drawings[j] * q
            if (i, j) not in pairs:
                pairs[(i, j)] = FlowPair(drawings[i], drawings[j])
            return pairs[(i, j)].at(q)

        # ---------- layers ----------
        layers = []
        for L in cel.get("layers", []):
            rgba = load_cel(L["img"])
            a = rgba[..., 3]
            if "pivot" in L:
                pv = (L["pivot"][0] * W, L["pivot"][1] * H)
            else:
                m = cv2.moments((a > 128).astype(np.uint8))
                pv = (m["m10"] / m["m00"], m["m01"] / m["m00"]) if m["m00"] else (W / 2, H / 2)
            path = sorted(L.get("path", [[0, 0, 0, 0, 1]]), key=lambda k: k[0])
            layers.append((L, rgba, pv, path, ease_fn(L.get("ease", "inout"))))

        def pose_of(k):
            k = list(k[1:]) + [0, 0, 0, 1][len(k) - 1:]
            return tuple(float(v) for v in k[:4])  # dx, dy, degrees, scale

        def layer_pose(path, ef, t):
            if t <= path[0][0]:
                return pose_of(path[0])
            for a, b in zip(path, path[1:]):
                if t <= b[0]:
                    p = ef((t - a[0]) / max(b[0] - a[0], 1e-6))
                    return tuple(x + (y - x) * p for x, y in zip(pose_of(a), pose_of(b)))
            return pose_of(path[-1])

        def fade_at(L, t):
            fk = L.get("fade")
            if not fk:
                return 1.0
            fk = sorted(fk)
            if t <= fk[0][0]:
                return fk[0][1]
            for a, b in zip(fk, fk[1:]):
                if t <= b[0]:
                    return a[1] + (b[1] - a[1]) * (t - a[0]) / max(b[0] - a[0], 1e-6)
            return fk[-1][1]

        def place(rgba, pv, pose):
            dx, dy, rot, sc = pose
            M = cv2.getRotationMatrix2D(pv, -rot, sc)
            M[0, 2] += dx * W
            M[1, 2] += dy * H
            return cv2.warpAffine(rgba, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                                  borderValue=(0, 0, 0, 0))

        on = max(1, int(cel.get("on", 2)))
        dt = on / fps

        def composite_layers(img, t):
            for L, rgba, pv, path, ef in layers:
                alpha_k = fade_at(L, t)
                if alpha_k <= 0.001:
                    continue
                pose = layer_pose(path, ef, t)
                prev = layer_pose(path, ef, max(0.0, t - dt))
                move = math.hypot((pose[0] - prev[0]) * W, (pose[1] - prev[1]) * H)
                if L.get("smear", True) and move > 6:
                    n = min(16, 3 + int(move / 6))
                    acc = None
                    for k in range(n):
                        f = k / (n - 1)
                        pk = tuple(a + (b - a) * f for a, b in zip(prev, pose))
                        w = place(rgba, pv, pk)
                        acc = w if acc is None else acc + w
                    lay = acc / n
                    # streak, not copies: blur along the move
                    ang = math.atan2((pose[1] - prev[1]) * H, (pose[0] - prev[0]) * W)
                    klen = max(3, int(move / n * 2) | 1)
                    kern = np.zeros((klen, klen), np.float32)
                    c = klen // 2
                    cv2.line(kern, (int(c - c * math.cos(ang)), int(c - c * math.sin(ang))),
                             (int(c + c * math.cos(ang)), int(c + c * math.sin(ang))), 1.0, 1)
                    lay = cv2.filter2D(lay, -1, kern / kern.sum())
                else:
                    lay = place(rgba, pv, pose)
                a = lay[..., 3:4] / 255 * alpha_k
                sh = float(L.get("shadow", 0.0))
                if sh > 0:
                    sa = cv2.GaussianBlur(lay[..., 3], (0, 0), W * 0.012) / 255
                    sa = np.roll(sa, (int(H * 0.012), int(W * 0.008)), axis=(0, 1))
                    img = img * (1 - (sa * sh * 0.7 * alpha_k)[..., None])
                img = img * (1 - a) + lay[..., :3] * alpha_k
            return img

        effects = fxlib.make(cel.get("fx", []), W, H, fps, dur, seed=int("".join(c for c in sid if c.isdigit())
                                                                             or 0))
        under = [e for e in effects if not e.over]
        over = [e for e in effects if e.over]

        n_frames = math.ceil(dur * fps) + 1
        out = out_dir / f"{sid}.mp4"
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p",
               "-crf", str(args.crf), "-preset", "medium", str(out)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        strip_at = {round(k * (n_frames - 1) / 5) for k in range(6)}
        strip, last_q, last_frame = [], None, None
        for f in range(n_frames):
            t = f / fps
            tq = math.floor(t * fps / on) * on / fps  # hand-drawn timing: a new picture every `on` frames
            if tq != last_q:
                img = drawing_at(tq).copy()
                for e in under:
                    img = e.apply(img, tq)
                img = composite_layers(img, tq)
                for e in over:
                    img = e.apply(img, tq)
                last_frame = np.clip(img, 0, 255).astype(np.uint8)
                last_q = tq
            proc.stdin.write(last_frame.tobytes())
            if args.strip and f in strip_at:
                th = 640
                strip.append(cv2.resize(last_frame, (round(th * W / H), th), interpolation=cv2.INTER_AREA))
        proc.stdin.close()
        if proc.wait() != 0:
            sys.exit(f"ffmpeg failed on shot {sid}")
        print(f"wrote {out} ({W}x{H}, {n_frames} frames, {K} drawing(s), {len(layers)} layer(s), "
              f"{len(effects)} effect(s), on {on}s)")
        if strip:
            p = out_dir / f"{sid}_strip.jpg"
            cv2.imwrite(str(p), cv2.cvtColor(np.concatenate(strip, axis=1), cv2.COLOR_RGB2BGR))
            print("wrote", p)


if __name__ == "__main__":
    main()
