#!/usr/bin/env python3
"""Shot sheet + images -> the finished video, in one command: foley, Remotion edit at 60 fps, After Effects script.

Steps (each can be skipped):
  1. edit.json   timing of every shot at --fps, its source (cels/<id>.mp4 from anime-cel-motion, else the first
                 drawing frames/<id>a.*, else a labelled placeholder card), the eased camera move, dissolves
                 ("morph") and whips ("whip"), the grade
  2. foley       foley.py: cooking sounds per shot + room/fire bed -> audio/mix.wav (+ stems)
  3. Remotion    engines/anime-edit renders out/<name>.mp4 (H.264, 1080x1920, smooth eased camera, motion-blurred
                 whips, warm grade, vignette, the sheet's "watermark" (account name), the mix)
  4. AE          ae_export.py writes out/<name>_ae.jsx: the same edit as an editable After Effects comp

The Remotion project is found at $ANIME_EDIT_DIR, else engines/anime-edit in this repo. Its node_modules are
installed on first use (npm). The browser is $CHROME_PATH, else Chrome/Chromium where it usually lives, else
Remotion's own download.

Examples:
  python render.py project/shotsheet.json
  python render.py project/shotsheet.json --placeholders --no-ae --out project/out/timing.mp4
  python render.py project/shotsheet.json --fps 30 --no-foley
"""
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")
WHIP_DIR = {"tilt_up": "up", "tilt_down": "down", "pan_left": "left", "pan_right": "right"}


def find_engine():
    env = os.environ.get("ANIME_EDIT_DIR")
    cands = [Path(env)] if env else []
    cands += [HERE.parents[2] / "engines" / "anime-edit", Path.home() / "anime-edit"]
    for c in cands:
        if (c / "package.json").is_file():
            return c
    sys.exit("Remotion project not found: set ANIME_EDIT_DIR to the engines/anime-edit folder of "
             "claude-shorts-skills")


def find_browser():
    env = os.environ.get("CHROME_PATH")
    if env and Path(env).exists():
        return env
    system = platform.system()
    cands = []
    if system == "Windows":
        for base in (os.environ.get("PROGRAMFILES", ""), os.environ.get("PROGRAMFILES(X86)", ""),
                     os.environ.get("LOCALAPPDATA", "")):
            if base:
                cands.append(Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe")
    elif system == "Darwin":
        cands.append(Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"))
    else:
        for name in ("google-chrome", "chromium", "chromium-browser"):
            w = shutil.which(name)
            if w:
                cands.append(Path(w))
    for c in cands:
        if c.exists():
            return str(c)
    return None


def first_image(frames, sid):
    for ext in IMG_EXT:
        p = frames / f"{sid}a{ext}"
        if p.is_file():
            return p
    return None


def placeholder(path, shot, size):
    from PIL import Image, ImageDraw, ImageFont  # optional package
    w, h = size
    img = Image.new("RGB", (w, h), (52, 46, 40))
    d = ImageDraw.Draw(img)
    try:
        f1 = ImageFont.truetype("DejaVuSans-Bold.ttf", 110)
        f2 = ImageFont.truetype("DejaVuSans.ttf", 40)
    except OSError:
        f1 = f2 = ImageFont.load_default()
    d.text((80, 420), shot["id"], fill=(240, 200, 120), font=f1)
    d.text((80, 580), f"{shot.get('beat', '')}  ·  {shot.get('angle', '')}", fill=(220, 220, 220), font=f2)
    words, line, y = shot["keyframes"][0].split(), "", 680
    for wd in words:
        if len(line) + len(wd) > 38:
            d.text((80, y), line, fill=(200, 200, 200), font=f2)
            y, line = y + 56, ""
        line += wd + " "
    d.text((80, y), line, fill=(200, 200, 200), font=f2)
    img.save(path)


def build_edit(sheet, project, fps, placeholders, audio_rel):
    w, h = (int(v) for v in sheet.get("size", "1080x1920").lower().split("x"))
    frames, cels = project / "frames", project / "cels"
    fade = round(0.25 * fps)
    whip = max(4, round(0.13 * fps))
    shots, t, missing = [], 0.0, []
    prev = None
    for i, s in enumerate(sheet["shots"]):
        start, dur = round(t * fps), round((t + s["dur"]) * fps) - round(t * fps)
        t += s["dur"]
        clip = cels / f"{s['id']}.mp4"
        if clip.is_file():
            src, kind = clip, "video"
        else:
            img = first_image(frames, s["id"])
            if img is None:
                missing.append(s["id"])
                if not placeholders:
                    continue
                ph = project / "_placeholders"
                ph.mkdir(exist_ok=True)
                img = ph / f"{s['id']}.png"
                placeholder(img, s, (w, h))
            src, kind = img, "image"
        shot = {"id": s["id"], "from": start, "dur": dur, "src": src.relative_to(project).as_posix(), "kind": kind,
                "camera": s.get("motion", "push_in"), "focus": s.get("focus", [0.5, 0.45]), "fadeIn": 0}
        if prev is not None and prev[0].get("transition") == "morph":
            shot["from"] -= fade
            shot["dur"] += fade
            shot["fadeIn"] = fade
        if prev is not None and prev[0].get("transition") == "whip":
            # both pictures move as one strip across the cut, so they overlap by whip frames on each side
            # (no black gap between the one going out and the one coming in)
            d = WHIP_DIR.get(prev[0].get("motion"), "up")
            prev[1]["whipOut"] = d
            prev[1]["dur"] += whip
            shot["whipIn"] = d
            shot["from"] -= whip
            shot["dur"] += whip
        shots.append(shot)
        prev = (s, shot)
    hook = sheet.get("hook")
    if hook and shots:
        # Reels hook: the finished dish flashes before the first shot (taken out of shot 1, length unchanged)
        hf = round(float(hook.get("dur", 0.5)) * fps)
        src = next((x for x in shots if x["id"] == str(hook.get("shot", ""))), None)
        img = project / hook["image"] if hook.get("image") else None
        if img is not None and img.is_file():
            src_rel, kind = img.relative_to(project).as_posix(), "image"
        elif src is not None:
            src_rel, kind = src["src"], src["kind"]
        else:
            sys.exit(f"hook: no shot '{hook.get('shot')}' and no image '{hook.get('image')}'")
        first = shots[0]
        first["from"] += hf
        first["dur"] -= hf
        shots.insert(0, {"id": "hook", "from": 0, "dur": hf, "src": src_rel, "kind": kind, "camera": "push_in",
                         "focus": (src or {}).get("focus", [0.5, 0.5]), "fadeIn": 0})
    total = round(t * fps)
    edit = {"title": sheet.get("title", "video"), "fps": fps, "width": w, "height": h, "durationInFrames": total,
            "whipFrames": whip,
            "grade": sheet.get("grade", {"saturate": 1.06, "contrast": 1.04, "warmth": 0.06, "vignette": 0.28}),
            "shots": shots}
    if audio_rel:
        edit["audio"] = audio_rel
    wm = sheet.get("watermark")
    if wm:
        if isinstance(wm, str):
            wm = {"text": wm}
        # top left, clear of the Reels/Shorts buttons (right side) and caption area (bottom 25 %)
        edit["watermark"] = {"text": wm["text"], "x": wm.get("x", 0.06), "y": wm.get("y", 0.075),
                             "size": wm.get("size", round(w * 0.036)), "opacity": wm.get("opacity", 0.82)}
    return edit, missing


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("shotsheet", help="shot sheet JSON (project folder = its folder: frames/, cels/, audio/, out/)")
    ap.add_argument("--out", default=None, help="output MP4 (default: out/<folder name>.mp4 in the project)")
    ap.add_argument("--fps", type=int, default=60, help="frame rate of the final video (default 60: smooth camera)")
    ap.add_argument("--placeholders", action="store_true", help="labelled cards for shots that have no image yet")
    ap.add_argument("--no-foley", action="store_true", help="no sound (or keep an existing audio/mix.wav)")
    ap.add_argument("--no-ae", action="store_true", help="do not write the After Effects script")
    ap.add_argument("--crf", type=int, default=18, help="H.264 quality (lower = better, bigger)")
    ap.add_argument("--no-light", action="store_true",
                    help="do not write the light copy out/<name>_fb.mp4 (same size and fps, ~40 %% of the bytes)")
    args = ap.parse_args()

    sheet_path = Path(args.shotsheet).resolve()
    if not sheet_path.is_file():
        sys.exit(f"not found: {sheet_path}")
    project = sheet_path.parent
    sheet = json.loads(sheet_path.read_text(encoding="utf-8"))
    out = Path(args.out).resolve() if args.out else project / "out" / f"{project.name}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)

    audio_rel = None
    if not args.no_foley:
        subprocess.run([sys.executable, str(HERE / "foley.py"), str(sheet_path), "--out", str(project / "audio")],
                       check=True)
    if (project / "audio" / "mix.wav").is_file():
        audio_rel = "audio/mix.wav"

    edit, missing = build_edit(sheet, project, args.fps, args.placeholders, audio_rel)
    if missing and not args.placeholders:
        sys.exit("no image yet for shot(s) " + ", ".join(missing) + " (use --placeholders for a timing test)")
    if missing:
        print("placeholder cards for:", ", ".join(missing))
    edit_path = project / "edit.json"
    edit_path.write_text(json.dumps({"edit": edit}, indent=1), encoding="utf-8")

    engine = find_engine()
    if not (engine / "node_modules").is_dir():
        npm = shutil.which("npm") or sys.exit("npm not found: install Node.js 20 or newer")
        subprocess.run([npm, "install", "--no-audit", "--no-fund"], cwd=engine, check=True)
    npx = shutil.which("npx") or sys.exit("npx not found: install Node.js 20 or newer")
    cmd = [npx, "remotion", "render", "src/index.ts", "CookReel", str(out), f"--props={edit_path}",
           f"--public-dir={project}", "--codec=h264", f"--crf={args.crf}", "--audio-codec=aac", "--log=error"]
    browser = find_browser()
    if browser:
        cmd.append(f"--browser-executable={browser}")
    print(f"rendering {edit['durationInFrames']} frames at {args.fps} fps -> {out}")
    subprocess.run(cmd, cwd=engine, check=True)

    if not args.no_ae:
        subprocess.run([sys.executable, str(HERE / "ae_export.py"), str(edit_path), "--project", str(project),
                        "--out", str(out.with_name(out.stem + "_ae.jsx"))], check=True)
    if not args.no_light:
        # The copy to send and upload: Facebook/Instagram re-encode every upload, so the full file looks no better
        # there and only downloads slower. Same size, fps, sound and watermark.
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg:
            light = out.with_name(out.stem + "_fb.mp4")
            subprocess.run([ffmpeg, "-loglevel", "error", "-y", "-i", str(out), "-c:v", "libx264", "-preset", "slow",
                            "-tune", "animation", "-crf", "23", "-maxrate", "5M", "-bufsize", "10M",
                            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
                            str(light)], check=True)
            print(f"light copy: {light} ({light.stat().st_size / 1e6:.1f} MB)")
        else:
            print("ffmpeg not found: no light copy")
    print("done:", out)


if __name__ == "__main__":
    main()
