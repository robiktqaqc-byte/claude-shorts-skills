#!/usr/bin/env python3
"""Cut-by-cut edit map of a reference video: hard cuts, jump cuts and camera/motion moves.

Scene detectors miss what makes an edit feel the way it does: jump cuts inside one framing, a slow camera drift,
a move carried by an object leaving the frame. This measures the mean picture change between every pair of
frames and sorts the changes into:
  hard cut   one large spike (a new picture)
  jump cut   a smaller isolated spike (same framing, time skipped, or a cut inside an AI clip)
  motion     a run of steady change of at least --min-motion seconds (camera move, fast action, morph)

Writes <out>/cut_map.md (table per shot), <out>/cut_map.json and, for every motion run, a strip
<out>/motion_<start>.jpg (5 frames a second) to look at, so you can tell a pan from a morph from a hand move.

Examples:
  python cut_map.py reverse/lobster/source.mp4 --out reverse/lobster
  python cut_map.py clip.mp4 --hard 25 --jump 12
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

W, H = 90, 160  # small grey frames are enough to measure change


def probe_fps(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=r_frame_rate", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, encoding="utf-8").stdout.strip()
    num, _, den = out.split(",")[0].strip().partition("/")
    return float(num) / float(den or 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", help="reference video file (download it first, e.g. with video-maker's reverse_short.py)")
    ap.add_argument("--out", default=None, help="output folder (default: next to the video)")
    ap.add_argument("--hard", type=float, default=30.0, help="change that counts as a hard cut (0-255, default 30)")
    ap.add_argument("--jump", type=float, default=16.0, help="isolated change that counts as a jump cut (default 16)")
    ap.add_argument("--min-motion", type=float, default=0.5, help="shortest motion run in seconds (default 0.5)")
    args = ap.parse_args()

    import numpy as np  # optional package: imported after --help works

    video = Path(args.video)
    if not video.is_file():
        sys.exit(f"not found: {video}")
    out = Path(args.out) if args.out else video.parent
    out.mkdir(parents=True, exist_ok=True)
    fps = probe_fps(video)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"scale={W}:{H},format=gray",
                          "-f", "rawvideo", "-"], capture_output=True).stdout
    frames = np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)
    raw_diff = np.abs(np.diff(frames, axis=0)).mean(axis=(1, 2))
    dur = len(frames) / fps
    # Animation held on twos or threes repeats frames: measure only between frames that actually change,
    # or every real change looks like an isolated spike.
    idx = [i + 1 for i, v in enumerate(raw_diff) if v >= 0.8]
    times = [i / fps for i in idx]
    diff = np.array([raw_diff[i - 1] for i in idx] or [0.0], np.float32)
    base = float(np.median(diff))
    motion_level = max(6.0, base * 1.6)

    hard, jump = [], []
    for i, v in enumerate(diff):
        prev = diff[i - 1] if i > 0 else 0
        nxt = diff[i + 1] if i + 1 < len(diff) else 0
        if v < max(prev, nxt):
            continue
        t = round(times[i], 2)
        if v >= args.hard and v > 2 * max(prev, nxt, 1):
            hard.append(t)
        elif v >= args.jump and v > 1.6 * max(prev, nxt, 1):
            jump.append(t)

    motion, start = [], None
    cuts = set(hard + jump)
    for i in range(len(diff) + 1):
        on = i < len(diff) and diff[i] >= motion_level and round(times[i], 2) not in cuts
        if on and start is None:
            start = i
        elif not on and start is not None:
            a, b = times[start], times[i - 1] + 1 / fps
            if b - a >= args.min_motion:
                motion.append([round(a, 2), round(b, 2), round(float(diff[start:i].mean()), 1)])
            start = None

    bounds = [0.0] + hard + [round(dur, 2)]
    shots = []
    for n in range(len(bounds) - 1):
        a, b = bounds[n], bounds[n + 1]
        shots.append({"n": n + 1, "start": a, "end": b, "len": round(b - a, 2),
                      "jump_cuts": [t for t in jump if a < t < b],
                      "motion": [m for m in motion if a <= m[0] < b]})

    for m in motion:
        name = out / f"motion_{m[0]:05.2f}.jpg"
        n = max(2, min(12, int((m[1] - m[0]) * 5) + 1))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(max(0, m[0] - 0.2)), "-to", str(m[1] + 0.2),
                        "-i", str(video), "-vf", f"fps=5,scale=180:-1,tile={n}x1", "-frames:v", "1", str(name)])

    data = {"video": video.name, "fps": round(fps, 3), "duration": round(dur, 2), "median_change": round(base, 2),
            "hard_cuts": hard, "jump_cuts": jump, "motion": motion, "shots": shots}
    (out / "cut_map.json").write_text(json.dumps(data, indent=1), encoding="utf-8")

    lens = [s["len"] for s in shots]
    md = [f"# Cut map: {video.name}", "",
          f"{dur:.1f} s, {fps:g} fps. {len(hard)} hard cuts, {len(jump)} jump cuts, {len(motion)} motion runs. "
          f"Shots between hard cuts: avg {sum(lens) / len(lens):.2f} s, shortest {min(lens):.2f} s, "
          f"longest {max(lens):.2f} s. Hard cuts in the first 3 s: {sum(1 for t in hard if t < 3)}.", "",
          "| # | Start | End | Length | Jump cuts inside | Motion runs inside (start-end, strength) |",
          "|---|---|---|---|---|---|"]
    for s in shots:
        mv = ", ".join(f"{a:.2f}-{b:.2f} ({v})" for a, b, v in s["motion"]) or "-"
        jc = ", ".join(f"{t:.2f}" for t in s["jump_cuts"]) or "-"
        md.append(f"| {s['n']} | {s['start']:.2f} | {s['end']:.2f} | {s['len']:.2f} | {jc} | {mv} |")
    md += ["", "Next: look at each `motion_*.jpg` and name it (camera pan, push, crane to top-down, morph, object "
           "carried out of frame, hand action). Then fill the edit card in SKILL.md."]
    (out / "cut_map.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:3]))
    print("wrote", out / "cut_map.md")


if __name__ == "__main__":
    main()
