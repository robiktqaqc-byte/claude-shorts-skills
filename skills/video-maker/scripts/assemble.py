#!/usr/bin/env python3
"""Build one vertical MP4 from a shot sheet, using a video clip or stills for each shot.

For each shot, in this order:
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
  transition "cut" (hard cut) or "morph" (0.25 s dissolve) into the next shot.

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
HEADROOM = 1.25    # stills are pre-scaled to this x output size, so zooms stay sharp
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
    ap.add_argument("--placeholders", action="store_true", help="draw labelled cards for missing shots")
    ap.add_argument("--no-life", action="store_true", help="no steam, sizzle or handheld drift on stills")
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
    SW, SH = int(W * HEADROOM), int(H * HEADROOM)
    life = not args.no_life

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
    missing, images, clips = [], [], []
    for i, shot in enumerate(shots):
        clip = next((frames_dir / f"{shot['id']}{e}" for e in VIDEO_EXTS if (frames_dir / f"{shot['id']}{e}").exists()),
                    None)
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
    print(f"{n_clips} shot(s) from video clips, {len(shots) - n_clips} from stills"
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
        if not fx:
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
                                f"fps={fps},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}",
                                "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
            n = W * H * 3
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

    def render_shot(i, lt):
        shot = shots[i]
        dur = shot["dur"]
        if clips[i] is not None:
            frames = clip_frames(i)
            clip_len = len(frames) / fps
            # default: at most 3x faster (more reads as a timelapse); a start-to-end clip (2+ keyframes)
            # uses its last part so the shot ends on the end frame, a one-image clip its middle part
            to_end = len(shot["keyframes"]) > 1
            speed = shot.get("clip_speed", min(3.0, max(1.0, clip_len / dur)))
            spare = max(0.0, clip_len - dur * speed)
            start = shot.get("clip_start", spare if to_end else spare / 2)
            ct = start + max(lt, 0.0) * speed
            return Image.frombytes("RGB", (W, H), frames[min(int(ct * fps), len(frames) - 1)])
        kfs = images[i]
        seg = dur / len(kfs)
        flip = shot.get("play") == "flipbook"
        if flip:  # hand-drawn animation: hard switches between drawings
            rate = shot.get("draw_fps", len(kfs) / dur)
            n = int(max(lt, 0.0) * rate)
            k = n % len(kfs) if shot.get("loop") else min(n, len(kfs) - 1)
            img = kfs[k]
        else:
            # which keyframe, with a dissolve around each keyframe boundary
            pos = min(max(lt, 0.0), dur - 1e-6) / seg
            k = int(pos)
            img = kfs[k]
        fade = min(KF_FADE, seg * 0.6)
        if not flip and k + 1 < len(kfs):
            into_next = (k + 1) * seg - lt
            if into_next < fade / 2:
                img = Image.blend(img, kfs[k + 1], 0.5 - into_next / fade)
        if not flip and k > 0:
            since = lt - k * seg
            if since < fade / 2:
                img = Image.blend(kfs[k - 1], img, 0.5 + since / fade)
        z, dx, dy = motion_at(shot.get("motion", "push_in"), lt / dur, max(lt, 0.0), i * 1000)
        if life:  # a little room, then a slow handheld drift
            z *= 1.03
            dx = max(-1.0, min(1.0, dx + 0.35 * math.sin(lt * 1.7 + i)))
            dy = max(-1.0, min(1.0, dy + 0.35 * math.sin(lt * 1.3 + 2 * i)))
        # output pixel (x, y) -> source pixel
        a = HEADROOM / z
        mx, my = (SW - W * a) / 2, (SH - H * a) / 2
        cx = mx + dx * mx
        cy = my + dy * my
        frame = img.transform((W, H), Image.AFFINE, (a, 0, cx, 0, a, cy), resample=Image.BICUBIC)
        return add_life(frame, i, max(lt, 0.0))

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
