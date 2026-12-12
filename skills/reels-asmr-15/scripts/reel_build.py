#!/usr/bin/env python3
"""From the Gemini images to the finished Reel in one command.

Runs, in order, the steps of reels-asmr-15 Mode A after the images are in <project>/frames:
  1. check the locked world (refs_prompts.py rules) and that every image the shot sheet needs is there
  2. review_regions.jpg: every shot's fx regions drawn on its first drawing (cel_render.py --regions)
  3. cel motion for every shot (cel_render.py --strip) and review_motion.jpg (the strips stacked)
  4. assemble (video-maker/assemble.py) -> out/v.mp4
  5. ASMR foley, account name, -14 LUFS, target size (asmr_finish.py) -> out/final.mp4
  6. QA (video-maker/reverse_short.py --no-whisper) -> qa/, plus loudness and size checks
  7. CAPTION.txt from the shot sheet's "caption" (a string or a list of lines), when it has one

A shot with a video clip <frames>/<id>.mp4 (a Veo hook) uses the clip: its "cel" block is skipped
(a cel clip would win in assemble.py). Steps 2-3 need no Gemini credits, so --regions stops after step 2
to place regions first; --from starts at a later step after a change (e.g. --from finish).

Examples:
  python reel_build.py <project> --world <WORLD_DIR>
  python reel_build.py <project> --world <WORLD_DIR> --regions        # only review_regions.jpg
  python reel_build.py <project> --world <WORLD_DIR> --from assemble  # cels already rendered
Needs ffmpeg on PATH, Pillow, numpy and OpenCV <5 (pip install pillow numpy "opencv-python-headless<5").
"""
import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILLS = HERE.parents[1]
CEL = SKILLS / "anime-cel-motion" / "scripts" / "cel_render.py"
ASSEMBLE = SKILLS / "video-maker" / "scripts" / "assemble.py"
QA = SKILLS / "video-maker" / "scripts" / "reverse_short.py"
FINISH = HERE / "asmr_finish.py"
LETTERS = "abcdefghijkl"
IMG_EXTS = (".png", ".jpg", ".jpeg", ".webp")
CLIP_EXTS = (".mp4", ".mov", ".webm", ".m4v")
STEPS = ("cels", "assemble", "finish", "qa")


def run(cmd, label, timings):
    t0 = time.time()
    print(f"\n== {label}", flush=True)
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace")
    tail = [ln for ln in (r.stdout + r.stderr).splitlines() if ln.strip()][-3:]
    for ln in tail:
        print("  " + ln.split("\r")[-1][:160])
    timings.append((label, time.time() - t0))
    if r.returncode != 0:
        sys.exit(f"{label} failed (exit {r.returncode})")
    return r.stdout + r.stderr


def find(folder, stem, exts):
    return next((folder / (stem + e) for e in exts if (folder / (stem + e)).exists()), None)


def tile(paths, out, cols, width):
    """Labelled grid of images, for one look at all shots."""
    from PIL import Image, ImageDraw
    if not paths:
        return None
    ims = [Image.open(p).convert("RGB") for p in paths]
    w = width // cols
    ims = [im.resize((w, int(im.size[1] * w / im.size[0]))) for im in ims]
    h = max(im.size[1] for im in ims)
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (w * cols, h * rows), "black")
    d = ImageDraw.Draw(sheet)
    for i, (p, im) in enumerate(zip(paths, ims)):
        x, y = (i % cols) * w, (i // cols) * h
        sheet.paste(im, (x, y))
        d.rectangle((x, y, x + 34, y + 16), fill="black")
        d.text((x + 4, y + 3), Path(p).name[:2], fill="yellow")
    sheet.save(out, quality=85)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", help="project folder with shotsheet.json and frames/")
    ap.add_argument("--world", required=True, help="world.json or its folder (the locked world: refs and account name)")
    ap.add_argument("--sheet", default="shotsheet.json", help="shot sheet file name in the project (default shotsheet.json)")
    ap.add_argument("--target-mb", type=float, default=11.0, help="final file size in MB (default 11)")
    ap.add_argument("--regions", action="store_true", help="only check the images and write review_regions.jpg")
    ap.add_argument("--from", dest="start", choices=STEPS, default="cels", help="start at this step (default cels)")
    args = ap.parse_args()

    sys.path.insert(0, str(HERE))
    from refs_prompts import load_world, verify  # noqa: E402

    proj = Path(args.project).resolve()
    sheet_path = proj / args.sheet
    frames, cels, out, qa = proj / "frames", proj / "cels", proj / "out", proj / "qa"
    if not sheet_path.exists():
        sys.exit(f"no shot sheet: {sheet_path}")
    out.mkdir(exist_ok=True)
    timings, warns = [], []
    t_all = time.time()

    # 1. world and images
    wfile, world = load_world(args.world)
    _, fatal, _ = verify(wfile, world)
    if fatal:
        sys.exit("LOCKED: " + "; ".join(fatal))
    sheet = json.loads(sheet_path.read_text(encoding="utf-8"))
    missing, clip_shots = [], []
    for s in sheet["shots"]:
        if find(frames, s["id"], CLIP_EXTS):
            clip_shots.append(s["id"])
            continue
        for k in range(max(1, len(s.get("keyframes", [])))):
            if not find(frames, f"{s['id']}{LETTERS[k]}", IMG_EXTS):
                missing.append(f"{s['id']}{LETTERS[k]}")
    if missing:
        sys.exit(f"missing images in {frames}: {', '.join(missing)}")
    print(f"world OK, {sum(max(1, len(s.get('keyframes', []))) for s in sheet['shots'])} images found"
          + (f", video clip for shot {', '.join(clip_shots)}" if clip_shots else ""))

    # a build copy of the sheet next to the original (same folder, so the scripts' default paths still hold)
    build = proj / (sheet_path.stem + ".build.json")
    for s in sheet["shots"]:
        if s["id"] in clip_shots:
            s.pop("cel", None)
            stale = cels / f"{s['id']}.mp4"
            if stale.exists():
                stale.unlink()
    build.write_text(json.dumps(sheet, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    # 2. regions
    run([sys.executable, CEL, build, "--frames", frames, "--out", cels, "--regions"], "regions", timings)
    ids = [s["id"] for s in sheet["shots"] if "cel" in s]
    reg = tile([cels / f"{i}_regions.jpg" for i in ids if (cels / f"{i}_regions.jpg").exists()],
               out / "review_regions.jpg", cols=7, width=2520)
    print(f"  -> {reg}")
    if args.regions:
        return

    start = STEPS.index(args.start)
    # 3. cels
    if start <= 0:
        run([sys.executable, CEL, build, "--frames", frames, "--out", cels, "--strip"], "cel motion", timings)
        mot = tile([cels / f"{i}_strip.jpg" for i in ids if (cels / f"{i}_strip.jpg").exists()],
                   out / "review_motion.jpg", cols=1, width=1600)
        print(f"  -> {mot}")
    # 4. assemble
    rough, final = out / "v.mp4", out / "final.mp4"
    if start <= 1:
        run([sys.executable, ASSEMBLE, build, "--frames", frames, "--cels", cels, "--out", rough], "assemble", timings)
    # 5. finish
    if start <= 2:
        run([sys.executable, FINISH, rough, build, "--frames", frames, "--world", args.world,
             "--target-mb", args.target_mb, "--out", final], "ASMR finish", timings)
    # 6. QA
    run([sys.executable, QA, final, "--no-whisper", "--out", qa], "QA", timings)
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(final)],
                           capture_output=True, text=True)
    dur = float(probe.stdout.strip() or 0)
    loud = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(final), "-af", "ebur128", "-f", "null", "-"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", loud)
    lufs = float(lufs[-1]) if lufs else None
    mb = final.stat().st_size / 1024 / 1024
    if not 13 <= dur <= 16:
        warns.append(f"duration {dur:.1f} s (aim for 13-16 s)")
    if lufs is None or abs(lufs + 14) > 1:
        warns.append(f"loudness {lufs} LUFS (aim for -14)")
    if mb > args.target_mb + 1:
        warns.append(f"size {mb:.1f} MB above the {args.target_mb} MB target")
    fire = next((i for i, s in enumerate(sheet["shots"]) if any(
        f.get("type") == "fire" for f in s.get("cel", {}).get("fx", []))), None)
    if fire is not None and sum(s["dur"] for s in sheet["shots"][:fire]) > 5:
        warns.append("first fire shot starts after 5 s")

    # 7. caption
    cap = sheet.get("caption")
    if cap:
        (proj / "CAPTION.txt").write_text((cap if isinstance(cap, str) else "\n".join(cap)) + "\n", encoding="utf-8")

    print("\n== done")
    for label, t in timings:
        print(f"  {label:<12} {t:6.1f} s")
    print(f"  total        {time.time() - t_all:6.1f} s")
    print(f"final: {final}  ({dur:.1f} s, {mb:.1f} MB, {lufs} LUFS)")
    print(f"look at: {out / 'review_regions.jpg'}, {out / 'review_motion.jpg'}, {qa / 'contact_sheet.jpg'}")
    for w in warns:
        print(f"WARN: {w}")


if __name__ == "__main__":
    main()
