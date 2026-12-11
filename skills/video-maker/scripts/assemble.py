#!/usr/bin/env python3
"""Build one vertical MP4 from a shot sheet, using a video clip or stills for each shot.

For each shot, in this order:
  0. a cel clip <cels>/<id>.mp4 made by anime-cel-motion/scripts/cel_render.py from the shot's "cel" block
     (drawings + in-betweens + cut-out layers + fire/water/steam effects, no AI video): played at 1x from its
     start, with the camera and transitions below added on top.
  1. a video clip <frames>/<id>.mp4 (.mov/.webm/.m4v), e.g. made in Google Flow (Veo) from the shot's keyframes:
     real motion. Cover-fitted and fitted to the shot at up to 3x speed: a start-to-end clip (shot with 2+
     keyframes) uses its last part, so the shot ends on the end frame; a one-image clip uses its middle part.
     "clip_start" (seconds into the clip) and "clip_speed" override this.
  2. otherwise its stills <frames>/<id><a|b|c>.png (.jpg/.jpeg/.webp), animated:
     motion      push_in, pull_out, pan_left, pan_right, tilt_up, tilt_down, still, shake
     keyframes   several stills in one shot dissolve into each other
     flipbook    "play": "flipbook": the stills are drawings played like hand-drawn anime (no dissolve), at
                 "draw_fps" drawings per second (default: spread over the shot), holding the last one;
                 add "loop": true to cycle them (chopping, stirring, bubbling oil)
     life layers rising steam, oil sizzle sparks and a slight handheld drift, picked from the keyframe text
                 (or set "fx": ["steam", "sizzle"] / [] in the shot); --no-life turns them off
  camera     dynamic by default: each shot gets a camera move from its beat and motion (punch-in on hits,
             push with a slight roll, pans, a crash zoom onto "focus" [x, y] (0-1) in the PAYOFF), directions
             alternate shot to shot, clips get it too. --calm goes back to gentle zooms and pans.
  transition into the next shot: "cut" (with a small punch-in when dynamic), "morph" (0.25 s dissolve),
             "whip" (whip pan with motion blur), "zoom" (zoom-through), "flash" (white flash).

--placeholders draws labelled cards for shots with no clip and no stills, to check timing first.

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

LETTERS = "abcdefghijkl"
EXTS = (".png", ".jpg", ".jpeg", ".webp")
VIDEO_EXTS = (".mp4", ".mov", ".webm", ".m4v")
MORPH = 0.25       # seconds of dissolve between shots with transition "morph"
KF_FADE = 0.25     # seconds of dissolve between keyframes inside a shot
HEADROOM = 1.25    # stills and clips are pre-scaled to this x output size, so zooms stay sharp
WHIP, ZOOMT, FLASH = 0.18, 0.20, 0.12   # transition lengths in seconds
STEAM_WORDS = ("steam", "sizzl", "hot oil", "boil", "wok", "pan", "smok")
SIZZLE_WORDS = ("oil", "sizzl", "fried", "fry", "frying")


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
    ap = argparse.ArgumentParser(description="Shot sheet + clips or stills -> one vertical MP4.")
    ap.add_argument("shotsheet", help="shot sheet JSON")
    ap.add_argument("--frames", default=None, help="folder with clips/keyframes (default: frames/ next to the sheet)")
    ap.add_argument("--out", default="out/montage.mp4", help="output MP4")
    ap.add_argument("--cels", default=None, help="folder with cel_render.py clips (default: cels/ next to the sheet)")
    ap.add_argument("--placeholders", action="store_true", help="draw labelled cards for missing shots")
    ap.add_argument("--no-life", action="store_true", help="no steam, sizzle or handheld drift on stills")
    ap.add_argument("--calm", action="store_true", help="gentle zooms and pans instead of the dynamic camera")
    ap.add_argument("--audio", default=None, help="optional audio file to mux in (cut to the video length)")
    ap.add_argument("--crf", type=int, default=18, help="x264 quality (lower = better, bigger)")
    args = ap.parse_args()

    try:
        from PIL import Image, ImageDraw, ImageFilter, ImageFont
    except ImportError:
        sys.exit("Pillow is not installed: pip install pillow")
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is not on PATH")

    sheet_path = Path(args.shotsheet)
    sheet = json.loads(sheet_path.read_text(encoding="utf-8"))
    W, H = (int(v) for v in sheet.get("size", "1080x1920").lower().split("x"))
    fps = int(sheet.get("fps", 30))
    frames_dir = Path(args.frames) if args.frames else sheet_path.with_name("frames")
    cels_dir = Path(args.cels) if args.cels else sheet_path.with_name("cels")
    SW, SH = int(W * HEADROOM), int(H * HEADROOM)
    life = not args.no_life
    dynamic = not args.calm
    try:
        import numpy as np
    except ImportError:
        np = None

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

    # find a clip or the stills for every shot
    shots = sheet["shots"]
    missing, images, clips, is_cel = [], [], [], []
    for i, shot in enumerate(shots):
        cel = cels_dir / f"{shot['id']}.mp4"
        is_cel.append(cel.exists())
        clip = cel if cel.exists() else next(
            (frames_dir / f"{shot['id']}{e}" for e in VIDEO_EXTS if (frames_dir / f"{shot['id']}{e}").exists()), None)
        if "cel" in shot and not cel.exists():
            print(f"shot {shot['id']} has a 'cel' block but no {cel}: run anime-cel-motion/scripts/cel_render.py "
                  "first (using its stills for now)")
        clips.append(clip)
        row = []
        if clip is None:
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
    n_clips = sum(c is not None for c in clips)
    print(f"{sum(is_cel)} shot(s) from cel clips, {n_clips - sum(is_cel)} from video clips, "
          f"{len(shots) - n_clips} from stills"
          + (" with life layers" if life and n_clips < len(shots) else ""))

    # which life layers each still shot gets
    def fx_for(shot):
        if "fx" in shot:
            return set(shot["fx"])
        text = (" ".join(shot["keyframes"]) + " " + shot.get("beat", "")).lower()
        fx = set()
        if any(w in text for w in STEAM_WORDS):
            fx.add("steam")
        if any(w in text for w in SIZZLE_WORDS):
            fx.add("sizzle")
        return fx

    fxs = [fx_for(s) if life else set() for s in shots]

    # steam sprites: soft white puffs in a few sizes and strengths
    sprite_sizes = [int(W * f) for f in (0.12, 0.17, 0.23, 0.30, 0.38)]
    sprites = {}
    if life:
        for sz in sprite_sizes:
            base = Image.new("L", (sz, sz), 0)
            ImageDraw.Draw(base).ellipse((sz * 0.2, sz * 0.2, sz * 0.8, sz * 0.8), fill=255)
            base = base.filter(ImageFilter.GaussianBlur(sz * 0.12))
            for lvl in range(1, 6):
                a = base.point(lambda v, lvl=lvl: int(v * 0.07 * lvl))
                spr = Image.new("RGBA", (sz, sz), (255, 252, 245, 0))
                spr.putalpha(a)
                sprites[(sz, lvl)] = spr

    def add_life(img, i, lt):
        fx = fxs[i]
        if not fx or clips[i] is not None:  # clips have their own steam
            return img
        base = img.convert("RGBA")
        rng = random.Random(i * 7919)
        if "steam" in fx:
            period = 1.8
            for p in range(9):
                x0 = rng.uniform(0.30, 0.70) * W
                y0 = rng.uniform(0.42, 0.55) * H
                sway = rng.uniform(0.02, 0.05) * W
                age = ((lt + p * period / 9) % period) / period
                x = x0 + sway * math.sin(age * 5 + p)
                y = y0 - age * 0.30 * H
                sz = sprite_sizes[min(int(age * len(sprite_sizes)), len(sprite_sizes) - 1)]
                lvl = max(1, min(5, round(5 * math.sin(math.pi * age))))
                spr = sprites[(sz, lvl)]
                base.alpha_composite(spr, (int(x - sz / 2), int(y - sz / 2)))
        if "sizzle" in fx:
            over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(over)
            fr = random.Random(i * 104729 + int(lt * fps))
            for _ in range(14):
                x = fr.uniform(0.28, 0.72) * W
                y = fr.uniform(0.36, 0.60) * H
                r = fr.uniform(2, 6)
                d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 244, 210, fr.randint(120, 230)))
            base.alpha_composite(over)
        return base.convert("RGB")

    # video clips: decoded per shot, kept only while needed
    clip_cache = {}

    def clip_frames(i):
        if i not in clip_cache:
            for k in [k for k in clip_cache if k < i - 1]:
                del clip_cache[k]
            r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(clips[i]), "-an", "-vf",
                                f"fps={fps},scale={SW}:{SH}:force_original_aspect_ratio=increase,crop={SW}:{SH}",
                                "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
            n = SW * SH * 3
            frames = [r.stdout[o:o + n] for o in range(0, len(r.stdout) - n + 1, n)]
            if not frames:
                sys.exit(f"could not read video clip {clips[i]}")
            clip_cache[i] = frames
        return clip_cache[i]

    starts, t = [], 0.0
    for s in shots:
        starts.append(t)
        t += s["dur"]
    total = t
    n_frames = round(total * fps)

    def camera(i, lt):
        """Dynamic camera: zoom, roll (degrees) and view centre (0-1 of the source) for shot i at time lt."""
        shot = shots[i]
        dur = shot["dur"]
        p = min(max(lt / dur, 0.0), 1.0)
        e = ease(p)
        eo = 1 - (1 - p) ** 3
        d = 1 if i % 2 == 0 else -1
        beat = shot.get("beat", "").upper()
        motion = shot.get("motion", "push_in")
        fx, fy = shot.get("focus", [0.5, 0.45])
        cx, cy = 0.5, 0.5
        if "PAYOFF" in beat:  # crash zoom onto the focus, then hold
            q = ease(min(1.0, p / 0.45))
            z, rot = 1.08 + 0.42 * q, d * (-1.5 + 1.5 * q)
            cx, cy = 0.5 + (fx - 0.5) * q, 0.5 + (fy - 0.5) * q
        elif motion == "shake":  # punch-in on the hit, then a decaying shake
            amp = math.exp(-lt * 8.0)
            r = random.Random(i * 1000 + int(lt * 30))
            z = 1.35 - 0.20 * eo
            rot = d * 1.0 + amp * r.uniform(-1.5, 1.5)
            cx, cy = fx + amp * r.uniform(-0.02, 0.02), fy + amp * r.uniform(-0.02, 0.02)
        elif motion == "pull_out" or "RESULT" in beat:
            z, rot = 1.32 - 0.24 * e, d * (1.5 - 1.5 * e)
            cx, cy = fx + (0.5 - fx) * e, fy + (0.5 - fy) * e
        elif motion in ("pan_left", "pan_right", "tilt_up", "tilt_down"):
            s = 1 if motion in ("pan_right", "tilt_down") else -1
            z, rot = 1.22, d * 1.0
            if motion.startswith("pan"):
                cx, cy = 0.5 + s * (-0.07 + 0.14 * e), fy
            else:
                cx, cy = fx, 0.5 + s * (-0.06 + 0.12 * e)
        elif "DETAIL" in beat:
            z, rot = 1.35 + 0.08 * e, d * 0.8
            cx, cy = fx, fy
        elif "CORE" in beat:  # a slow orbit feel: push and roll through
            z, rot = 1.12 + 0.18 * e, d * (-2.0 + 4.0 * e)
            cx, cy = 0.5 + (fx - 0.5) * e, 0.5 + (fy - 0.5) * e
        elif motion == "still":
            z, rot = 1.2 + 0.03 * math.sin(lt * 2.0), d * 0.6
            cx, cy = fx, fy
        else:  # push_in
            z, rot = 1.05 + 0.17 * e, d * 1.5 * e
            cx, cy = 0.5 + (fx - 0.5) * e, 0.5 + (fy - 0.5) * e
        # handheld
        cx += 0.006 * math.sin(lt * 1.9 + i)
        cy += 0.006 * math.sin(lt * 1.4 + 2 * i)
        rot += 0.3 * math.sin(lt * 1.2 + i)
        return z, rot, cx, cy

    def source(i, lt):
        """The shot's picture at time lt, at source size (SW x SH), before the camera."""
        shot = shots[i]
        dur = shot["dur"]
        if clips[i] is not None:
            frames = clip_frames(i)
            if is_cel[i]:  # rendered for this shot: real time from the start
                return Image.frombytes("RGB", (SW, SH), frames[min(int(max(lt, 0.0) * fps), len(frames) - 1)])
            clip_len = len(frames) / fps
            # default: at most 3x faster (more reads as a timelapse); a start-to-end clip (2+ keyframes)
            # uses its last part so the shot ends on the end frame, a one-image clip its middle part
            to_end = len(shot["keyframes"]) > 1
            speed = shot.get("clip_speed", min(3.0, max(1.0, clip_len / dur)))
            spare = max(0.0, clip_len - dur * speed)
            start = shot.get("clip_start", spare if to_end else spare / 2)
            ct = start + max(lt, 0.0) * speed
            return Image.frombytes("RGB", (SW, SH), frames[min(int(ct * fps), len(frames) - 1)])
        kfs = images[i]
        seg = dur / len(kfs)
        flip = shot.get("play") == "flipbook"
        if flip:  # hand-drawn animation: hard switches between drawings
            rate = shot.get("draw_fps", len(kfs) / dur)
            n = int(max(lt, 0.0) * rate)
            k = n % len(kfs) if shot.get("loop") else min(n, len(kfs) - 1)
            return kfs[k]
        # which keyframe, with a dissolve around each keyframe boundary
        k = int(min(max(lt, 0.0), dur - 1e-6) / seg)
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
        return img

    def render_shot(i, lt, ez=1.0, ex=0.0):
        """Shot i at time lt through the camera; ez / ex add zoom and sideways travel for transitions."""
        shot = shots[i]
        img = source(i, lt)
        if dynamic:
            z, rot, fx, fy = camera(i, max(lt, 0.0))
        else:
            z, dx, dy = motion_at(shot.get("motion", "push_in"), lt / shot["dur"], max(lt, 0.0), i * 1000)
            rot, fx, fy = 0.0, 0.5, 0.5
            if life:  # a little room, then a slow handheld drift
                z *= 1.03
                m = (1 - 1 / z) / 2
                fx = 0.5 + m * max(-1.0, min(1.0, dx + 0.35 * math.sin(lt * 1.7 + i)))
                fy = 0.5 + m * max(-1.0, min(1.0, dy + 0.35 * math.sin(lt * 1.3 + 2 * i)))
            else:
                m = (1 - 1 / z) / 2
                fx, fy = 0.5 + m * dx, 0.5 + m * dy
        z *= ez
        th = math.radians(rot)
        c, s = abs(math.cos(th)), abs(math.sin(th))
        z = max(z, (W / 2 * c + H / 2 * s) / (W / 2), (W / 2 * s + H / 2 * c) / (H / 2))  # no empty corners
        a = HEADROOM / z
        hx, hy = a * (W / 2 * c + H / 2 * s), a * (W / 2 * s + H / 2 * c)
        cxs = min(max((fx + ex) * SW, hx), SW - hx)
        cys = min(max(fy * SH, hy), SH - hy)
        cs, sn = math.cos(th), math.sin(th)
        data = (a * cs, -a * sn, cxs - a * cs * W / 2 + a * sn * H / 2,
                a * sn, a * cs, cys - a * sn * W / 2 - a * cs * H / 2)
        frame = img.transform((W, H), Image.AFFINE, data, resample=Image.BICUBIC)
        return add_life(frame, i, max(lt, 0.0))

    def motion_blur(img, amount):
        """Horizontal motion blur, amount 0-1 (needs numpy; otherwise unchanged)."""
        if np is None or amount < 0.05:
            return img
        arr = np.asarray(img, dtype=np.float32)
        length = int(amount * W * 0.12)
        acc = np.zeros_like(arr)
        steps = 7
        for k in range(steps):
            acc += np.roll(arr, int(length * (k / (steps - 1) - 0.5)), axis=1)
        return Image.fromarray((acc / steps).astype(np.uint8))

    def zoom_blur(i, lt, ez, amount):
        """Average of a few slightly different zooms: a cheap radial blur."""
        if amount < 0.05:
            return render_shot(i, lt, ez)
        frames = [render_shot(i, lt, ez * (1 + 0.04 * amount * k)) for k in range(3)]
        out = Image.blend(frames[0], frames[1], 0.5)
        return Image.blend(out, frames[2], 1 / 3)

    def transition_frame(kind, a_i, b_i, t, b, n):
        """Frame at time t inside the transition of kind from shot a_i to b_i around boundary b."""
        w = {"whip": WHIP, "zoom": ZOOMT, "flash": FLASH}[kind]
        p = (t - (b - w / 2)) / w
        first = p < 0.5
        q = p * 2 if first else (p - 0.5) * 2
        i, lt = (a_i, t - starts[a_i]) if first else (b_i, t - starts[b_i])
        if kind == "whip":
            d = 1 if n % 2 == 0 else -1
            if first:
                return motion_blur(render_shot(i, lt, 1.0, d * 0.05 * ease(q)), ease(q))
            return motion_blur(render_shot(i, lt, 1.0, -d * 0.05 * (1 - ease(q))), 1 - ease(q))
        if kind == "zoom":
            if first:
                return zoom_blur(i, lt, 1 + 0.5 * q * q, q)
            return zoom_blur(i, lt, 1 + 0.4 * (1 - q) ** 2, 1 - q)
        white = Image.new("RGB", (W, H), (255, 250, 240))
        return Image.blend(render_shot(i, lt), white, 0.85 * (q if first else 1 - q))

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(fps), "-i", "-"]
    if args.audio:
        cmd += ["-i", args.audio, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", str(args.crf), "-preset", "medium",
            "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    WINDOWS = {"whip": WHIP, "zoom": ZOOMT, "flash": FLASH}
    i = 0
    for f in range(n_frames):
        t = (f + 0.5) / fps
        while i + 1 < len(shots) and t >= starts[i + 1]:
            i += 1
        nxt = shots[i].get("transition", "cut") if i + 1 < len(shots) else None
        prv = shots[i - 1].get("transition", "cut") if i > 0 else None
        if nxt in WINDOWS and starts[i + 1] - t < WINDOWS[nxt] / 2:
            frame = transition_frame(nxt, i, i + 1, t, starts[i + 1], i)
        elif prv in WINDOWS and t - starts[i] < WINDOWS[prv] / 2:
            frame = transition_frame(prv, i - 1, i, t, starts[i], i - 1)
        else:
            since = t - starts[i]
            punch = 1.0
            if dynamic and prv == "cut" and since < 0.15:  # a small punch-in on every hard cut
                punch = 1 + 0.07 * (1 - ease(since / 0.15))
            frame = render_shot(i, since, punch)
            # morph windows around shot boundaries
            if nxt == "morph":
                to_end = starts[i + 1] - t
                if to_end < MORPH / 2:
                    frame = Image.blend(frame, render_shot(i + 1, t - starts[i + 1]), 0.5 - to_end / MORPH)
            if prv == "morph":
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
