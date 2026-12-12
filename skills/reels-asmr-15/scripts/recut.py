#!/usr/bin/env python3
"""Recut an existing video (e.g. an old 30 s Reel) into a faster 15 s one from a cut list.

Each cut takes src [start, end] seconds of the source and plays it in dur seconds (shorter = faster).
Writes a silent MP4 plus <out>.shots.json, a small shot sheet that asmr_finish.py reads for the sound.

Example:
  python recut.py old_reel.mp4 cuts.json --out project/recut.mp4
  python asmr_finish.py project/recut.mp4 project/recut.shots.json --out project/final.mp4 --target-mb 11
"""
import argparse
import json
import subprocess
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", help="source video")
    ap.add_argument("cuts", help="cut list JSON (see templates/recut.example.json)")
    ap.add_argument("--out", default="recut.mp4", help="output MP4 (silent)")
    ap.add_argument("--fps", type=int, default=30, help="output frame rate (default 30)")
    ap.add_argument("--strip", action="store_true", help="also write <out>_strip.jpg, 2 frames a second, to check the cuts")
    args = ap.parse_args()

    cuts = json.loads(Path(args.cuts).read_text(encoding="utf-8"))["shots"]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    parts, shots, t = [], [], 0.0
    for i, c in enumerate(cuts):
        a, b = c["src"]
        d = float(c["dur"])
        speed = (b - a) / d
        parts.append(f"[0:v]trim={a}:{b},setpts=(PTS-STARTPTS)/{speed:.5f},fps={args.fps},"
                     f"trim=duration={d},setpts=PTS-STARTPTS[v{i}]")
        shots.append({"id": f"{i + 1:02d}", "dur": d, "beat": c.get("label", "").split(" ")[0]
                      if c.get("label", "").split(" ")[0].isupper() else "", "keyframes": [c.get("label", "")]})
        t += d
    graph = ";".join(parts) + ";" + "".join(f"[v{i}]" for i in range(len(cuts))) + \
        f"concat=n={len(cuts)}:v=1:a=0,format=yuv420p[v]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", args.video, "-filter_complex", graph, "-map", "[v]",
                    "-c:v", "libx264", "-crf", "16", "-preset", "medium", str(out)], check=True)

    sheet = out.with_suffix(".shots.json")
    sheet.write_text(json.dumps({"fps": args.fps, "shots": shots}, indent=1, ensure_ascii=False), encoding="utf-8")
    if args.strip:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-vf",
                        "fps=2,scale=150:-2,drawtext=text='%{pts\\:hms}':x=2:y=2:fontcolor=yellow:fontsize=12,tile=10x3",
                        "-frames:v", "1", str(out.with_name(out.stem + "_strip.jpg"))], check=False)
    print(f"wrote {out} ({t:.2f} s, {len(cuts)} shots) and {sheet}")


if __name__ == "__main__":
    main()
