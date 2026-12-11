#!/usr/bin/env python3
"""Compress a video for upload WITHOUT changing its resolution or frame rate: small enough to send and upload easily,
visually the same as the master.

Default (from preset.json "delivery"): H.264 High, CRF 23 with a 4.5 Mb/s cap (what Reels/Shorts/TikTok re-encode to
anyway), x264 "slow" + adaptive quantisation, AAC 160 kb/s, faststart. A 16 s 1080x1920 painted video goes from
about 44 MB to about 10 MB.
  --hevc          H.265 instead (about 30 % smaller again; Instagram, TikTok, YouTube, iPhone and recent Android play
                  it, some older players and editors do not)
  --target-mb N   two-pass encode to about N MB (for a hard size limit, e.g. a chat app)

Example:
  python compress.py out/video_final_master.mp4 --out out/video_final.mp4
  python compress.py big.mp4 --target-mb 8
Needs ffmpeg on PATH.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_PRESET = Path(__file__).resolve().parent.parent / "preset.json"
DEFAULTS = {"crf": 23, "maxrate_kbps": 4500, "bufsize_kbps": 9000, "x264_preset": "slow", "audio_kbps": 160,
            "hevc_crf": 26}


def duration_of(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, encoding="utf-8")
    return float(r.stdout.strip())


def has_audio(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of",
                        "csv=p=0", str(path)], capture_output=True, text=True, encoding="utf-8")
    return bool(r.stdout.strip())


def deliver(src, dst, settings=None, hevc=False, target_mb=None, audio_filter=None):
    """Encode src to dst at the same resolution and frame rate. Returns the output size in MB."""
    s = dict(DEFAULTS, **(settings or {}))
    src, dst = Path(src), Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    audio = has_audio(src)
    a_args = (["-c:a", "aac", "-b:a", f"{s['audio_kbps']}k", "-ar", "48000"]
              + (["-af", audio_filter] if audio_filter else [])) if audio else ["-an"]
    if hevc:
        v_args = ["-c:v", "libx265", "-preset", "medium", "-tag:v", "hvc1", "-x265-params", "log-level=error"]
    else:
        v_args = ["-c:v", "libx264", "-preset", s["x264_preset"], "-profile:v", "high", "-x264-params", "aq-mode=3"]
    base = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(src)]
    tail = ["-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    if target_mb:
        kbps = int(target_mb * 8192 / duration_of(src) - (s["audio_kbps"] if audio else 0))
        if kbps < 300:
            sys.exit(f"{target_mb} MB is too small for {duration_of(src):.0f} s at this resolution")
        rate = ["-b:v", f"{kbps}k", "-maxrate", f"{int(kbps * 1.5)}k", "-bufsize", f"{kbps * 2}k"]
        base = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(src.resolve())]
        out_abs = str(dst.resolve())
        with tempfile.TemporaryDirectory() as tmp:   # pass logs by relative name: no "C:" inside x265 params
            null = ["-an", "-f", "mp4", os.devnull]
            if hevc:
                p1 = v_args[:-1] + ["log-level=error:pass=1:stats=pass.log"]
                p2 = v_args[:-1] + ["log-level=error:pass=2:stats=pass.log"]
                cmds = [base + p1 + rate + null, base + p2 + rate + a_args + tail + [out_abs]]
            else:
                cmds = [base + v_args + rate + ["-pass", "1", "-passlogfile", "pass"] + null,
                        base + v_args + rate + ["-pass", "2", "-passlogfile", "pass"] + a_args + tail + [out_abs]]
            for c in cmds:
                if subprocess.run(c, cwd=tmp).returncode != 0:
                    sys.exit("ffmpeg failed")
    else:
        q = ["-crf", str(s["hevc_crf"] if hevc else s["crf"]), "-maxrate", f"{s['maxrate_kbps']}k",
             "-bufsize", f"{s['bufsize_kbps']}k"]
        if subprocess.run(base + v_args + q + a_args + tail + [str(dst)]).returncode != 0:
            sys.exit("ffmpeg failed")
    return dst.stat().st_size / 1e6


def main():
    ap = argparse.ArgumentParser(description="Compress a video for upload, same resolution and frame rate.")
    ap.add_argument("video", help="input video")
    ap.add_argument("--out", default=None, help="output MP4 (default: <video>_small.mp4)")
    ap.add_argument("--hevc", action="store_true", help="H.265: about 30 %% smaller, a little less compatible")
    ap.add_argument("--target-mb", type=float, default=None, help="two-pass encode to about this many MB")
    ap.add_argument("--preset", default=str(DEFAULT_PRESET), help="preset JSON with a 'delivery' section")
    args = ap.parse_args()
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is not on PATH")
    src = Path(args.video)
    out = Path(args.out) if args.out else src.with_name(src.stem + "_small.mp4")
    settings = json.loads(Path(args.preset).read_text(encoding="utf-8")).get("delivery", {})
    before = src.stat().st_size / 1e6
    after = deliver(src, out, settings, args.hevc, args.target_mb)
    print(f"wrote {out}: {before:.1f} MB -> {after:.1f} MB, same resolution")


if __name__ == "__main__":
    main()
