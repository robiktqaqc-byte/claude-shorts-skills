#!/usr/bin/env python3
"""Join images into one cinematic vertical video in the house painted-anime look, the same way every time.

Cinematography (all values in preset.json, so every video matches):
  shots       consecutive images of the same scene form one SHOT with one continuous camera move; the images inside
              a shot morph into each other with optical flow (shapes travel, no double image)
  camera      a move per shot: push_in, pull_out, pan_left/right, tilt_up/down, push_pan (diagonal dolly), orbit (pan
              with a slight roll), crash_in (fast zoom that settles), drift. Moves head for the shot's FOCUS point
              (found automatically: where the detail and the action are), directions alternate shot to shot, the hook
              opens with a reveal and the payoff gets a crash zoom
  depth       shallow depth of field: everything away from the focus is softly blurred, more as the camera pushes in
  life        handheld micro-movement on every frame, a punch-in on every hard cut
  transitions between shots: hard cuts in the first seconds, whip pans after a pan, zoom-throughs, warm dissolves,
              a flash into the payoff
  rhythm      short hook, quick middle, a slower beat before the payoff, the payoff held longest
  look        warm grade, soft glow, vignette, film grain; optional --music (faded, -14 LUFS)

Every run writes <out>_plan.json (the shot list: per image its shot, move, focus, transition and duration) and
<out>_storyboard.jpg. Edit the plan and render again with --plan to direct the video by hand. A pack manifest with
per-frame camera data (scaleFrom/To, translateX/Y, startFrame, crossfadeFrames) can also be passed as --plan.

Outputs: <out>.mp4, <out>_plan.json, <out>_storyboard.jpg, <out>_timeline.json and, with --ae, <out>_ae.jsx
(After Effects: File > Scripts > Run Script File).

Examples:
  python smooth_video.py frames/ --check-only --out out/video.mp4     (plan + storyboard only, no render)
  python smooth_video.py frames/ --out out/video.mp4 --ae
  python smooth_video.py frames/ --plan out/video_plan.json --out out/video.mp4 --music song.mp3
Needs ffmpeg on PATH and numpy, Pillow and OpenCV (pip install opencv-python-headless numpy pillow).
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
HEADROOM = 1.15    # images are loaded at this x output size, so push-ins stay sharp
FLOW_W = 540       # optical flow and focus finding work at this width
DEFAULT_PRESET = Path(__file__).resolve().parent.parent / "preset.json"
MOVES = ("push_in", "pull_out", "pan_left", "pan_right", "tilt_up", "tilt_down", "push_pan", "orbit", "crash_in",
         "drift")
KINDS = ("cut", "morph", "dissolve", "whip", "zoom", "flash")
WARM = (255.0, 236.0, 205.0)


def natural_key(p):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", p.name)]


def smooth(p):
    p = min(max(p, 0.0), 1.0)
    return p * p * p * (p * (6 * p - 15) + 10)


def ease(kind, p):
    p = min(max(p, 0.0), 1.0)
    if kind == "linear":
        return p
    if kind == "out":
        return 1 - (1 - p) ** 3
    if kind == "in":
        return p ** 3
    if kind == "expo_out":
        return (1 - 2 ** (-10 * p)) / (1 - 2 ** -10)
    return smooth(p)


def lerp(a, b, t):
    return a + (b - a) * t


def move_spec(move, focus, max_zoom):
    """Start and end of a named camera move: zoom, view centre (0-1 of the image), roll (degrees), easing."""
    fx, fy = focus
    d = (0.5 - 0.5 / 1.14) * 0.9
    specs = {
        "push_in": ([1.0, min(1.16, max_zoom)], [[0.5, 0.5], [fx, fy]], [0, 0], "inout"),
        "pull_out": ([min(1.2, max_zoom), 1.0], [[fx, fy], [0.5, 0.5]], [0, 0], "out"),
        "pan_left": ([1.14, 1.14], [[0.5 + d, fy], [0.5 - d, fy]], [0, 0], "inout"),
        "pan_right": ([1.14, 1.14], [[0.5 - d, fy], [0.5 + d, fy]], [0, 0], "inout"),
        "tilt_up": ([1.14, 1.14], [[fx, 0.5 + d], [fx, 0.5 - d]], [0, 0], "inout"),
        "tilt_down": ([1.14, 1.14], [[fx, 0.5 - d], [fx, 0.5 + d]], [0, 0], "inout"),
        "push_pan": ([1.04, min(1.18, max_zoom)], [[0.5 + (0.5 - fx) * 0.6, 0.5 + (0.5 - fy) * 0.6], [fx, fy]],
                     [0, 0], "inout"),
        "orbit": ([1.1, 1.14], [[0.54, fy], [0.46, fy]], [-1.2, 1.2], "inout"),
        "crash_in": ([1.0, max_zoom], [[0.5, 0.5], [fx, fy]], [0, 0], "expo_out"),
        "drift": ([1.05, 1.08], [[0.5, 0.5], [0.5, 0.5]], [0, 0], "inout"),
    }
    z, c, r, e = specs.get(move, specs["push_in"])
    return {"move": move, "zoom": z, "center": c, "roll": r, "ease": e}


def cam_at(spec, t):
    p = (t - spec["t0"]) / max(spec["t1"] - spec["t0"], 1e-6)
    e = ease(spec.get("ease", "inout"), p)
    (x0, y0), (x1, y1) = spec["center"]
    return [lerp(spec["zoom"][0], spec["zoom"][1], e), lerp(x0, x1, e), lerp(y0, y1, e),
            lerp(spec["roll"][0], spec["roll"][1], e), min(max(p, 0.0), 1.0)]


def main():
    ap = argparse.ArgumentParser(description="Images -> one cinematic vertical video in the house painted-anime look.")
    ap.add_argument("frames", help="folder with the images, in name order")
    ap.add_argument("--out", default="out/video.mp4", help="output MP4 (default out/video.mp4)")
    ap.add_argument("--plan", default=None, help="shot plan to follow: an edited <out>_plan.json or a pack manifest")
    ap.add_argument("--preset", default=str(DEFAULT_PRESET), help="look preset JSON (default: the skill's preset)")
    ap.add_argument("--duration", type=float, default=None, help="stretch or squeeze the automatic plan to this length")
    ap.add_argument("--loop", action="store_true", help="the last image flows back into the first one")
    ap.add_argument("--music", default=None, help="audio file for the soundtrack (cut, faded, -14 LUFS)")
    ap.add_argument("--no-grade", action="store_true", help="skip the colour grade, glow, vignette and grain")
    ap.add_argument("--handle", default=None, help="account name to show, e.g. @name (default: preset handle.text)")
    ap.add_argument("--ae", action="store_true", help="also write an After Effects script that builds the comp")
    ap.add_argument("--check-only", action="store_true", help="write the plan and storyboard only, render nothing")
    ap.add_argument("--crf", type=int, default=19, help="x264 quality (lower = better, bigger)")
    args = ap.parse_args()

    try:
        import numpy as np
        from PIL import Image, ImageDraw
    except ImportError:
        sys.exit("needs numpy and Pillow: pip install numpy pillow")
    try:
        import cv2
    except ImportError:
        sys.exit("needs OpenCV for the camera work: pip install opencv-python-headless")
    if not args.check_only and not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is not on PATH")

    P = json.loads(Path(args.preset).read_text(encoding="utf-8"))
    TM, TR, CM = P["timing"], P["transitions"], P["camera"]
    W, H = (int(v) for v in P["size"].lower().split("x"))
    fps = int(P["fps"])
    hw, hh = int(W * HEADROOM) // 2 * 2, int(H * HEADROOM) // 2 * 2
    folder = Path(args.frames)
    all_files = sorted((p for p in folder.iterdir() if p.suffix.lower() in EXTS), key=natural_key)
    by_name = {p.name: p for p in all_files}

    plan_in = json.loads(Path(args.plan).read_text(encoding="utf-8")) if args.plan else None
    manifest = bool(plan_in and plan_in.get("frames") and "scaleFrom" in plan_in["frames"][0])
    if plan_in:
        rows = sorted(plan_in["frames"], key=lambda f: f.get("index", 0)) if manifest else plan_in["images"]
        missing = [Path(r["file"]).name for r in rows if Path(r["file"]).name not in by_name]
        if missing:
            sys.exit(f"not in {folder}: {', '.join(missing)}")
        files = [by_name[Path(r["file"]).name] for r in rows]
    else:
        files = all_files
    n = len(files)
    if n < 2:
        sys.exit(f"need at least 2 images in {folder}")

    # ---------- images, flow, focus ----------
    cache = {}

    def load(i):
        i %= n
        if i not in cache:
            if len(cache) > 3:
                cache.pop(next(iter(cache)))
            img = Image.open(files[i]).convert("RGB")
            s = max(hw / img.width, hh / img.height)
            img = img.resize((max(hw, round(img.width * s)), max(hh, round(img.height * s))), Image.LANCZOS)
            x, y = (img.width - hw) // 2, (img.height - hh) // 2
            cache[i] = np.asarray(img.crop((x, y, x + hw, y + hh)), dtype=np.float32)
        return cache[i]

    def small_gray(a):
        g = cv2.cvtColor(a.astype(np.uint8), cv2.COLOR_RGB2GRAY)
        return cv2.resize(g, (FLOW_W, round(FLOW_W * hh / hw)), interpolation=cv2.INTER_AREA)

    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    sh_, sw_ = small_gray(load(0)).shape
    gyy, gxx = np.mgrid[0:sh_, 0:sw_].astype(np.float32)
    ny, nx = gyy / sh_, gxx / sw_
    prior = np.exp(-((nx - 0.5) ** 2 / (2 * 0.26 ** 2) + (ny - 0.5) ** 2 / (2 * 0.28 ** 2)))
    prior[(ny < 0.12) | (ny > 0.78)] *= 0.3            # keep the focus out of the Reels/Shorts UI

    def pair(ga, gb):
        fab = dis.calc(ga, gb, None)
        al = cv2.remap(gb, gxx + fab[..., 0], gyy + fab[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        mag = np.hypot(fab[..., 0], fab[..., 1])
        score = float(np.abs(al.astype(np.float32) - ga).mean() / 255) + 0.5 * float(mag.mean() / sw_)
        return score, np.abs(al.astype(np.float32) - ga) + mag

    def focus_of(g, action=None):
        sal = cv2.GaussianBlur(np.abs(cv2.Laplacian(g, cv2.CV_32F, ksize=3)), (0, 0), sw_ * 0.06)
        if action is not None:
            act = cv2.GaussianBlur(action, (0, 0), sw_ * 0.05)
            sal = sal / (sal.max() + 1e-6) + 1.5 * act / (act.max() + 1e-6)
        y, x = np.unravel_index(np.argmax(sal * prior), sal.shape)
        return [round(min(max(x / sw_, 0.22), 0.78), 3), round(min(max(y / sh_, 0.25), 0.72), 3)]

    grays = [small_gray(load(i)) for i in range(n)]
    scores, actions = [], []
    for i in range(n if args.loop else n - 1):
        s, act = pair(grays[i], grays[(i + 1) % n])
        scores.append(s)
        actions.append(act)
    if not args.loop:
        scores.append(None)
    focus = []
    for i in range(n):
        acts = [a for k, a in ((i - 1, actions[i - 1] if i > 0 else None), (i, actions[i] if i < len(actions) else None))
                if a is not None and scores[k] is not None and scores[k] <= TR["morph_max_jump"]]
        focus.append(focus_of(grays[i], sum(acts) if acts else None))

    # ---------- the plan ----------
    if plan_in and not manifest:
        rows = plan_in["images"]
        plan = [{"file": files[i].name, "dur": float(r["dur"]), "shot": int(r["shot"]), "move": r.get("move", "push_in"),
                 "focus": r.get("focus", focus[i]), "transition": r.get("transition", "cut"),
                 "jump": round(scores[i], 4) if scores[i] is not None else None, "note": r.get("note", ""),
                 "sfx": r.get("sfx", ""), **({"x": float(r["x"])} if "x" in r else {})}
                for i, r in enumerate(rows)]
    elif manifest:
        mfps = float(plan_in.get("fps", fps))
        ease_map = {"linear": "linear", "easeoutcubic": "out", "easeout": "out", "easeincubic": "in", "easein": "in"}
        plan, shot = [], 0
        for i, f in enumerate(rows):
            kind = "cut" if f.get("transition") == "cut" else "dissolve"
            if kind == "dissolve" and scores[i] is not None and scores[i] <= TR["morph_max_jump"]:
                kind = "morph"
            if i and plan[-1]["transition"] != "morph":
                shot += 1
            cam = {"move": f.get("cameraMove", "manifest"), "t0": f["startFrame"] / mfps, "t1": f["endFrame"] / mfps,
                   "zoom": [f["scaleFrom"], f["scaleTo"]],
                   "center": [[0.5 - f["translateXFrom"] / W, 0.5 - f["translateYFrom"] / H],
                              [0.5 - f["translateXTo"] / W, 0.5 - f["translateYTo"] / H]],
                   "roll": [0, 0], "ease": ease_map.get(str(f.get("easing", "")).lower(), "inout")}
            plan.append({"file": files[i].name, "dur": round((f["endFrame"] - (rows[i - 1]["endFrame"] if i else 0))
                                                             / mfps, 4),
                         "shot": shot, "move": cam["move"], "focus": focus[i], "transition": kind,
                         "jump": round(scores[i], 4) if scores[i] is not None else None,
                         "note": f.get("description", ""), "sfx": f.get("sfxCue", ""), "camera": cam,
                         "end": f["endFrame"] / mfps, "x": f.get("crossfadeFrames", 0) / mfps if kind != "cut" else 0})
    else:
        same = [scores[i] is not None and scores[i] <= TR["morph_max_jump"] for i in range(n)]
        shot_of, s = [], 0
        for i in range(n):
            if i and not same[i - 1]:
                s += 1
            shot_of.append(s)
        dur = [float(TM["seconds_per_image"])] * n
        dur[0] = float(TM["hook_seconds"])
        if n > 2:
            dur[-2] = float(TM["before_payoff_seconds"])
        dur[-1] = float(TM["payoff_seconds"])
        if args.duration:
            k = args.duration / sum(dur)
            dur = [d * k for d in dur]
        n_shots = shot_of[-1] + 1
        members = [[i for i in range(n) if shot_of[i] == k] for k in range(n_shots)]
        moves, cyc, longs = [], 0, 0
        for k, mem in enumerate(members):
            if k == n_shots - 1 and n_shots > 1:
                mv = CM["payoff_move"]
            elif k == 0:
                mv = CM["hook_move"]
            elif len(mem) >= 3:
                mv = CM["long_shot_moves"][longs % len(CM["long_shot_moves"])]
                longs += 1
            else:
                mv = CM["cycle"][cyc % len(CM["cycle"])]
                cyc += 1
                if moves and mv == moves[-1]:
                    mv = CM["cycle"][cyc % len(CM["cycle"])]
                    cyc += 1
            moves.append(mv)
        plan, t, tcyc = [], 0.0, 0
        for i in range(n):
            t += dur[i]
            k = shot_of[i]
            if i == n - 1:
                kind = ("morph" if same[i] else "dissolve") if args.loop else None
            elif same[i]:
                kind = "morph"
            elif t < TR["hook_cuts_until"]:
                kind = "cut"
            elif k + 1 == n_shots - 1:
                kind = TR["before_payoff"]
            elif moves[k] in ("pan_left", "pan_right"):
                kind = TR["after_pan"]
            else:
                kind = TR["cycle"][tcyc % len(TR["cycle"])]
                tcyc += 1
            beat = "HOOK" if i == 0 else ("PAYOFF" if i == n - 1 else "")
            plan.append({"file": files[i].name, "dur": round(dur[i], 4), "shot": k, "move": moves[k],
                         "focus": focus[members[k][-1]] if moves[k] != "drift" else focus[i],
                         "transition": kind, "jump": round(scores[i], 4) if scores[i] is not None else None,
                         "note": beat, "sfx": ""})

    # ---------- resolve: times, transition lengths, one camera per shot ----------
    T, X, t = [], [], 0.0
    for i, r in enumerate(plan):
        t = r["end"] if "end" in r else t + r["dur"]
        T.append(t)
    for i, r in enumerate(plan):
        kind = r["transition"]
        if kind not in KINDS or (i == n - 1 and not args.loop):
            kind = None if (i == n - 1 and not args.loop) else "cut"
        r["transition"] = kind
        d = T[i] - (T[i - 1] if i else 0.0)
        if "x" in r:
            x = float(r["x"])
        elif kind in ("morph", "dissolve"):
            x = (1 - float(TM["hold"])) * d
        elif kind in ("whip", "zoom", "flash"):
            x = min(float(TR[kind + "_seconds"]), 0.85 * d)
        else:
            x = 0.0
        X.append(x)
    total = T[-1]
    start = [0.0] + [T[i - 1] - X[i - 1] for i in range(1, n)]
    cams = [None] * n
    for k in sorted({r["shot"] for r in plan}):
        mem = [i for i in range(n) if plan[i]["shot"] == k]
        for i in mem:
            if "camera" in plan[i]:
                cams[i] = plan[i]["camera"]
        if all(cams[i] is not None for i in mem):
            continue
        spec = move_spec(plan[mem[-1]]["move"], plan[mem[-1]]["focus"], float(CM["max_zoom"]))
        spec.update(t0=start[mem[0]], t1=T[mem[-1]])
        for i in mem:
            cams[i] = cams[i] or spec

    print(f"{n} images, {total:.1f} s, {len({r['shot'] for r in plan})} shots | transitions: "
          + ", ".join(f"{k} {sum(1 for r in plan if r['transition'] == k)}" for k in KINDS
                      if any(r["transition"] == k for r in plan)))
    med = sorted(s for s in scores if s is not None)[len([s for s in scores if s is not None]) // 2]
    for i, r in enumerate(plan):
        if r["transition"] == "morph" and scores[i] is not None and scores[i] > max(0.02, 4 * med):
            print(f"WARN {files[i].name} -> {files[(i + 1) % n].name}: big step for a morph (jump {scores[i]:.3f})")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    stem = out.with_suffix("")
    plan_doc = {"about": "Shot plan. Edit dur, shot (same number = one continuous camera move), move, focus [x, y] "
                         "(0-1), transition and sfx (a sound cue in words, for sound.py), then render again with "
                         "--plan this file.",
                "moves": list(MOVES), "transitions": list(KINDS), "images": plan}
    Path(f"{stem}_plan.json").write_text(json.dumps(plan_doc, indent=1), encoding="utf-8")

    # storyboard: every image with its shot, move, transition and focus
    cols, tw = 6, 200
    th = round(tw * H / W)
    sb = Image.new("RGB", (cols * tw, math.ceil(n / cols) * (th + 44)), (20, 20, 24))
    dr = ImageDraw.Draw(sb)
    for i, r in enumerate(plan):
        x0, y0 = (i % cols) * tw, (i // cols) * (th + 44)
        th_img = Image.fromarray(load(i).astype(np.uint8)).resize((tw, th))
        sb.paste(th_img, (x0, y0))
        fx, fy = r["focus"]
        dr.ellipse((x0 + fx * tw - 6, y0 + fy * th - 6, x0 + fx * tw + 6, y0 + fy * th + 6), outline=(255, 60, 60),
                   width=3)
        dr.text((x0 + 4, y0 + th + 2), f"{i + 1:02d} S{r['shot']} {r['move']}", fill=(255, 255, 255))
        dr.text((x0 + 4, y0 + th + 16), f"{T[i] - (T[i - 1] if i else 0):.2f}s -> {r['transition'] or 'end'}",
                fill=(255, 210, 120))
    sb.save(f"{stem}_storyboard.jpg", quality=85)
    print(f"wrote {stem.name}_plan.json and {stem.name}_storyboard.jpg")
    if args.check_only:
        return

    # ---------- render ----------
    k_src = hw / W
    oy, ox = np.mgrid[0:H // 4, 0:W // 4].astype(np.float32) * 4

    def matrix(cam):
        z, cx, cy, r = cam[:4]
        rr = math.radians(r)
        c, s = abs(math.cos(rr)), abs(math.sin(rr))
        z = max(z, c + (H / W) * s, c + (W / H) * s, 1.0)
        hx, hy = (c + (H / W) * s) / (2 * z), ((W / H) * s + c) / (2 * z)
        cx, cy = min(max(cx, hx), 1 - hx), min(max(cy, hy), 1 - hy)
        a, b = k_src / z * math.cos(rr), k_src / z * math.sin(rr)
        return np.float32([[a, -b, cx * hw - a * W / 2 + b * H / 2], [b, a, cy * hh - b * W / 2 - a * H / 2]])

    def warp(img, cam, out_dx=0.0, oz=1.0, oc=(W / 2, H / 2)):
        M = matrix(cam).astype(np.float64)
        if out_dx or oz != 1.0:   # extra output-space move (whip slide, zoom-through) before sampling
            pre = np.array([[1 / oz, 0, oc[0] - oc[0] / oz - out_dx], [0, 1 / oz, oc[1] - oc[1] / oz], [0, 0, 1]])
            M = (np.vstack([M, [0, 0, 1]]) @ pre)[:2]
        return cv2.warpAffine(img, M.astype(np.float32), (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                              borderMode=cv2.BORDER_REFLECT)

    def to_out(cam, f):
        M = matrix(cam)
        a, b = M[0, 0], M[1, 0]
        sx, sy = f[0] * hw - M[0, 2], f[1] * hh - M[1, 2]
        det = a * a + b * b
        return (a * sx + b * sy) / det, (-b * sx + a * sy) / det

    def dof(frame, fo, strength):
        if strength <= 0.01:
            return frame
        blur = cv2.GaussianBlur(frame, (0, 0), float(CM["dof_blur_px"]))
        d = np.hypot((ox - fo[0]) / W, (oy - fo[1]) / W * 0.85)
        w = np.clip((d - 0.22) / 0.5, 0, 1)
        w = cv2.resize((w * w * (3 - 2 * w) * strength).astype(np.float32), (W, H))[..., None]
        return frame + (blur - frame) * w

    def dof_strength(spec, p):
        base = float(CM["depth_of_field"])
        mv = spec.get("move", "")
        if mv in ("push_in", "push_pan", "crash_in"):
            return base * (0.45 + 0.55 * p)
        if mv == "pull_out":
            return base * (1 - 0.6 * p)
        return base * 0.6

    def handheld(t):
        a = float(CM["handheld_px"])
        dx = a * (math.sin(2 * math.pi * 0.31 * t + 1.3) + 0.5 * math.sin(2 * math.pi * 0.77 * t + 0.4))
        dy = a * (math.sin(2 * math.pi * 0.27 * t + 2.1) + 0.5 * math.sin(2 * math.pi * 0.69 * t + 5.0))
        dr = float(CM["handheld_roll_deg"]) * math.sin(2 * math.pi * 0.19 * t + 0.7)
        return dx, dy, dr

    def cam_base(i, t):
        c = cam_at(cams[i], t)
        if i > 0 and plan[i - 1]["transition"] == "cut" and t >= T[i - 1]:
            c[0] *= 1 + float(CM["punch_on_cut"]) * math.exp(-(t - T[i - 1]) * 9)
        return c

    def cam_for(i, t):
        c = cam_base(i, t)
        dx, dy, dr = handheld(t)
        c[1] += dx / (W * c[0])
        c[2] += dy / (H * c[0])
        c[3] += dr
        return c

    def zoom_blur(img, amt, oc):
        """Radial blur toward oc: 12 scaled copies at half size (no visible steps), sharp at the centre."""
        if amt < 0.01:
            return img
        small = cv2.resize(img, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
        c2 = (oc[0] / 2, oc[1] / 2)
        acc = small.copy()
        for k in range(1, 12):
            s = 1 + amt * k / 11
            M = np.float32([[s, 0, c2[0] - s * c2[0]], [0, s, c2[1] - s * c2[1]]])
            acc += cv2.warpAffine(small, M, (W // 2, H // 2), borderMode=cv2.BORDER_REFLECT)
        up = cv2.resize(acc / 12, (W, H), interpolation=cv2.INTER_LINEAR)
        w = np.clip(np.hypot(ox - oc[0], oy - oc[1]) / (0.35 * W), 0, 1)
        w = cv2.resize(w.astype(np.float32), (W, H))[..., None]
        return img * (1 - w) + up * w

    def warm_mix(img, k):
        return img * (1 - k) + np.float32(WARM) * k

    def grade_filter(g):
        w = g["warmth"]
        return (f"[0:v]eq=saturation={g['saturation']},"
                f"colorbalance=rs={w}:gs={w / 3:.4f}:bs={-w}:rm={w / 2:.4f}:bm={-w / 2:.4f},"
                f"curves=all='0/{g['lift_shadows']} 1/1'[base];"
                f"[base]split[a][b];[b]gblur=sigma={g['glow_radius']},curves=all='0/0 0.6/0.3 1/1'[gl];"
                f"[a][gl]blend=all_mode=screen:all_opacity={g['glow']}[gw];"
                f"[gw]vignette=angle={g['vignette'] * math.pi / 2:.4f},noise=alls={g['grain']}:allf=t,"
                f"format=yuv420p[v]")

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

    # account name: drawn once as an RGBA patch, blended into every frame
    HD = P.get("handle", {})
    handle = args.handle if args.handle is not None else HD.get("text", "")
    patch = None
    if handle:
        from PIL import ImageFont, ImageFilter
        font = None
        for fp in ("/usr/share/fonts/opentype/inter/Inter-SemiBold.otf",
                   "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                   "/Library/Fonts/Arial Bold.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                   "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeuib.ttf"):
            if Path(fp).exists():
                font = ImageFont.truetype(fp, int(HD.get("size", 38)))
                break
        font = font or ImageFont.load_default(int(HD.get("size", 38)))
        bx = ImageDraw.Draw(Image.new("L", (1, 1))).textbbox((0, 0), handle, font=font)
        pw, ph = bx[2] + 24, bx[3] + 24
        txt = Image.new("L", (pw, ph), 0)
        ImageDraw.Draw(txt).text((12, 12), handle, font=font, fill=255)
        shadow = txt.filter(ImageFilter.GaussianBlur(5))
        a_txt = np.asarray(txt, dtype=np.float32)[..., None] / 255 * float(HD.get("opacity", 0.85))
        a_sh = np.asarray(shadow, dtype=np.float32)[..., None] / 255 * 0.8
        hx, hy = int(HD.get("x", 60)), int(HD.get("y", 270))
        patch = (hy, hx, ph, pw, a_txt, a_sh)

    def draw_handle(frame):
        if patch is None:
            return frame
        y, x, ph, pw, a_txt, a_sh = patch
        reg = frame[y:y + ph, x:x + pw]
        reg = reg * (1 - a_sh) + 0.0 * a_sh
        frame[y:y + ph, x:x + pw] = reg * (1 - a_txt) + 255.0 * a_txt
        return frame

    flow_key, flows = None, None
    gx, gy = np.meshgrid(np.arange(hw, dtype=np.float32), np.arange(hh, dtype=np.float32))
    whip_dir = {}
    for i, r in enumerate(plan):
        if r["transition"] == "whip":
            whip_dir[i] = -1.0 if r["move"] == "pan_left" else 1.0

    frames_total = int(round(total * fps))
    for f in range(frames_total):
        t = f / fps
        i = next((k for k in range(n) if t < T[k]), n - 1)
        kind = plan[i]["transition"]
        A = load(i)
        cA = cam_for(i, t)
        m = (t - (T[i] - X[i])) / X[i] if kind and X[i] > 0 and t >= T[i] - X[i] else None
        if m is None:
            frame = dof(warp(A, cA), to_out(cA, plan[i]["focus"]), dof_strength(cams[i], cA[4]))
        else:
            j = (i + 1) % n
            B = load(j)
            tb = t if j > 0 else cams[0]["t0"]
            cB = cam_for(j, tb)
            ms = smooth(m)
            if kind == "morph":
                if flow_key != i:
                    ga, gb = grays[i], grays[j]
                    kf = hw / ga.shape[1]
                    flows = [cv2.resize(dis.calc(x, y, None), (hw, hh)) * kf for x, y in ((ga, gb), (gb, ga))]
                    flow_key = i
                fab, fba = flows
                wa = cv2.remap(A, gx - ms * fab[..., 0], gy - ms * fab[..., 1], cv2.INTER_LINEAR,
                               borderMode=cv2.BORDER_REFLECT)
                wb = cv2.remap(B, gx - (1 - ms) * fba[..., 0], gy - (1 - ms) * fba[..., 1], cv2.INTER_LINEAR,
                               borderMode=cv2.BORDER_REFLECT)
                cam = [lerp(a, b, ms) for a, b in zip(cA, cB)]
                fo = [lerp(a, b, ms) for a, b in zip(plan[i]["focus"], plan[j]["focus"])]
                frame = dof(warp(wa * (1 - ms) + wb * ms, cam), to_out(cam, fo), dof_strength(cams[i], cam[4]))
            elif kind == "dissolve":
                fa = dof(warp(A, cA), to_out(cA, plan[i]["focus"]), dof_strength(cams[i], cA[4]))
                fb = dof(warp(B, cB), to_out(cB, plan[j]["focus"]), dof_strength(cams[j], cB[4]))
                frame = warm_mix(fa * (1 - ms) + fb * ms, float(TR["dissolve_light"]) * math.sin(math.pi * ms))
            elif kind == "whip":
                d = whip_dir.get(i, 1.0)
                if m < 0.5:
                    e = (m / 0.5) ** 2
                    fr = warp(A, cA, out_dx=-d * W * 0.55 * e)
                else:
                    e = 1 - ((m - 0.5) / 0.5)
                    e = e * e
                    fr = warp(B, cB, out_dx=d * W * 0.55 * e)
                L = int(6 + 160 * e)
                frame = cv2.blur(fr, (L, 1))
            elif kind == "zoom":
                if m < 0.5:
                    e = (m / 0.5) ** 2
                    oc = to_out(cA, plan[i]["focus"])
                    frame = zoom_blur(warp(A, cA, oz=1 + 0.9 * e, oc=oc), 0.25 * e, oc)
                else:
                    e = (1 - (m - 0.5) / 0.5) ** 2
                    oc = to_out(cB, plan[j]["focus"])
                    frame = zoom_blur(warp(B, cB, oz=1 + 0.5 * e, oc=oc), 0.2 * e, oc)
            else:   # flash
                base = warp(A, cA) if m < 0.5 else warp(B, cB)
                frame = warm_mix(base, 0.9 * math.sin(math.pi * m) ** 2)
        ff.stdin.write(np.clip(draw_handle(np.array(frame, dtype=np.float32)), 0, 255).astype(np.uint8).tobytes())
        if f % (fps * 2) == 0:
            print(f"  {t:5.1f} / {total:.1f} s", end="\r", flush=True)
    ff.stdin.close()
    if ff.wait() != 0:
        sys.exit("ffmpeg failed")

    def bake(i):
        """The camera of image i sampled 10x a second over the time it is visible: [t, zoom, cx, cy, roll]."""
        t_end = T[i] if (i < n - 1 or args.loop) else total
        steps = max(2, int((t_end - start[i]) * 10) + 1)
        return [[round(t, 4)] + [round(v, 5) for v in cam_base(i, t)[:4]]
                for t in (start[i] + (t_end - start[i]) * k / (steps - 1) for k in range(steps))]

    timeline = {"preset": P["name"], "handheld_px": CM["handheld_px"], "handle": handle, "handle_style": HD,
                "size": P["size"], "fps": fps, "duration": round(total, 4), "loop": args.loop,
                "images": [{"file": str(files[i].resolve()), "start": round(start[i], 4), "end": round(T[i], 4),
                            "transition_out": plan[i]["transition"], "x": round(X[i], 4), "shot": plan[i]["shot"],
                            "focus": plan[i]["focus"], "sfx": plan[i].get("sfx", ""),
                            "camera": {k: cams[i][k] for k in ("move", "t0", "t1", "zoom", "center", "roll", "ease")},
                            "keys": bake(i)}
                           for i in range(n)]}
    tl_path = Path(f"{stem}_timeline.json")
    tl_path.write_text(json.dumps(timeline, indent=1), encoding="utf-8")
    print(f"\nwrote {out} ({total:.1f} s) and {tl_path.name}")
    if args.ae:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from ae_export import write_jsx
        jsx = write_jsx(timeline, P, Path(f"{stem}_ae.jsx"), rendered=out.resolve(),
                        music=Path(args.music).resolve() if args.music else None)
        print(f"wrote {jsx.name} (After Effects: File > Scripts > Run Script File)")


if __name__ == "__main__":
    main()
