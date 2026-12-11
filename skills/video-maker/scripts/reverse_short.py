#!/usr/bin/env python3
"""Measure a short video so it can be broken down (video-maker skill, mode A).

Takes a URL (YouTube, TikTok, Reels... via yt-dlp) or a local video file and writes, into a work folder
OUTSIDE the repo:
  meta.json        title, channel, views, likes, comments, duration, upload date (URL only)
  shots.json       every cut (scene change) with start/end/length
  words.json       word timings (faster-whisper) or caption lines (yt-dlp auto-subs) as a fallback
  frames/          one still per shot (for looking only, never commit or republish)
  contact_sheet.jpg  all shot stills in one image (needs Pillow)
  timeline.jpg     one frame every 0.5 s (catches morphs/dissolves the cut detector misses)
  measure.md       the numbers as a table, ready to paste into BREAKDOWN.md

The analysis itself (beats, hook, why it works, variants) is done by Claude from these files.

Needs: ffmpeg + ffprobe on PATH. Optional: yt-dlp (URLs), faster-whisper (word timings), Pillow (contact sheet).
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

VIDEO_EXT = {".mp4", ".mkv", ".webm", ".mov", ".m4v"}


def run(cmd, check=True):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=check)


def slugify(text):
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return s[:60] or "video"


def download(url, work, lang):
    ytdlp = [sys.executable, "-m", "yt_dlp"]
    if run(ytdlp + ["--version"], check=False).returncode != 0:
        if shutil.which("yt-dlp"):
            ytdlp = ["yt-dlp"]
        else:
            sys.exit("yt-dlp is not installed: pip install yt-dlp (or pass a local video file)")
    cmd = ytdlp + [
        "-f", "bv*[height<=1080]+ba/b[height<=1080]/b", "--merge-output-format", "mp4",
        "--write-info-json", "--write-auto-subs", "--write-subs", "--sub-langs", f"{lang}.*,{lang}",
        "--sub-format", "vtt", "--no-playlist", "-o", str(work / "source.%(ext)s"), url,
    ]
    print("downloading:", url)
    r = run(cmd, check=False)
    if r.returncode != 0:
        sys.exit("yt-dlp failed:\n" + r.stderr[-2000:])
    video = next((p for p in work.glob("source.*") if p.suffix.lower() in VIDEO_EXT), None)
    if not video:
        sys.exit("yt-dlp finished but no video file was found in " + str(work))
    meta = {}
    info = work / "source.info.json"
    if info.exists():
        d = json.loads(info.read_text(encoding="utf-8"))
        keys = ["title", "channel", "channel_follower_count", "view_count", "like_count", "comment_count",
                "duration", "upload_date", "webpage_url", "tags", "description"]
        meta = {k: d.get(k) for k in keys}
        info.unlink()  # large; the useful part is kept in meta.json
    return video, meta


def probe(video):
    r = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=width,height,r_frame_rate:format=duration", "-of", "json", str(video)])
    d = json.loads(r.stdout)
    st = d["streams"][0]
    num, den = st["r_frame_rate"].split("/")
    return {"width": st["width"], "height": st["height"],
            "fps": round(float(num) / float(den or 1), 3), "duration": float(d["format"]["duration"])}


def find_cuts(video, threshold):
    r = run(["ffmpeg", "-hide_banner", "-i", str(video), "-filter:v",
             f"select='gt(scene,{threshold})',showinfo", "-an", "-f", "null", "-"], check=False)
    return [float(m) for m in re.findall(r"pts_time:([0-9.]+)", r.stderr)]


def build_shots(cuts, duration, min_len=0.25):
    edges = [0.0]
    for c in cuts:
        if c - edges[-1] >= min_len and duration - c >= min_len:
            edges.append(c)
    edges.append(duration)
    return [{"n": i + 1, "start": round(a, 2), "end": round(b, 2), "len": round(b - a, 2)}
            for i, (a, b) in enumerate(zip(edges, edges[1:]))]


def grab_frames(video, shots, frames_dir):
    frames_dir.mkdir(exist_ok=True)
    paths = []
    for s in shots:
        t = (s["start"] + s["end"]) / 2
        out = frames_dir / f"shot{s['n']:03d}_{t:06.2f}s.jpg"
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.3f}", "-i", str(video),
             "-frames:v", "1", "-vf", "scale=360:-2", "-q:v", "4", str(out)], check=False)
        if out.exists():
            paths.append((s, out))
    return paths


def contact_sheet(frames, out, cols=6):
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        print("Pillow not installed: no contact sheet (pip install pillow)")
        return False
    if not frames:
        return False
    imgs = [(s, Image.open(p).convert("RGB")) for s, p in frames]
    w, h = imgs[0][1].size
    rows = (len(imgs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * (h + 22)), "black")
    draw = ImageDraw.Draw(sheet)
    for i, (s, im) in enumerate(imgs):
        x, y = (i % cols) * w, (i // cols) * (h + 22)
        sheet.paste(im.resize((w, h)), (x, y + 22))
        draw.text((x + 4, y + 4), f"#{s['n']} {s['start']:.1f}-{s['end']:.1f}s", fill="white")
    sheet.save(out, quality=85)
    return True


def timeline(video, duration, out, step=0.5, cols=6):
    """One frame every `step` seconds in a grid: shows morphs and dissolves that cut detection misses."""
    rows = max(1, -(-int(duration / step + 0.999) // cols))
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(video), "-vf",
         f"fps={1 / step},scale=320:-2,tile={cols}x{rows}:padding=4", "-frames:v", "1", str(out)], check=False)
    return out.exists()


def transcribe(video, lang, model_size):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return None
    print(f"transcribing with faster-whisper ({model_size})...")
    model = WhisperModel(model_size, device="auto", compute_type="int8")
    segments, info = model.transcribe(str(video), language=None if lang == "auto" else lang, word_timestamps=True)
    words = []
    for seg in segments:
        for w in seg.words or []:
            words.append({"w": w.word.strip(), "start": round(w.start, 2), "end": round(w.end, 2)})
    return {"source": "faster-whisper", "language": info.language, "words": words}


def parse_vtt(work):
    vtts = sorted(work.glob("source*.vtt"))
    if not vtts:
        return None
    lines, last = [], None
    ts = r"(\d+):(\d+):(\d+\.\d+)|(\d+):(\d+\.\d+)"

    def sec(m):
        g = m.groups()
        return int(g[0]) * 3600 + int(g[1]) * 60 + float(g[2]) if g[0] else int(g[3]) * 60 + float(g[4])

    for block in vtts[0].read_text(encoding="utf-8").split("\n\n"):
        rows = block.strip().splitlines()
        timing = next((r for r in rows if "-->" in r), None)
        if not timing:
            continue
        a, b = [re.search(ts, part) for part in timing.split("-->")[:2]]
        text = " ".join(re.sub(r"<[^>]+>", "", r) for r in rows[rows.index(timing) + 1:]).strip()
        if text and text != last and a and b:
            lines.append({"text": text, "start": round(sec(a), 2), "end": round(sec(b), 2)})
            last = text
    # auto-subs repeat the previous line as a prefix; keep only the new words of each line
    words = []
    prev = ""
    for ln in lines:
        new = ln["text"][len(prev):].strip() if ln["text"].startswith(prev) else ln["text"]
        prev = ln["text"]
        for w in new.split():
            words.append({"w": w, "start": ln["start"], "end": ln["end"]})
    return {"source": "captions (line timing only, approximate)", "language": None, "lines": lines, "words": words}


def measure_table(meta, info, shots, words):
    dur = info["duration"]
    lens = [s["len"] for s in shots]
    n_words = len(words["words"]) if words else 0
    first_word = words["words"][0]["start"] if words and words["words"] else None
    hook = ""
    if words and words["words"]:
        hook = " ".join(w["w"] for w in words["words"] if w["start"] < 3.0)
    first3 = sum(1 for s in shots if s["start"] < 3.0)
    rows = [
        ("Title", meta.get("title") or "-"),
        ("Channel", f"{meta.get('channel') or '-'} ({meta.get('channel_follower_count') or '?'} subs)"),
        ("Views / likes / comments",
         f"{meta.get('view_count') or '?'} / {meta.get('like_count') or '?'} / {meta.get('comment_count') or '?'}"),
        ("Uploaded", meta.get("upload_date") or "-"),
        ("Duration", f"{dur:.1f} s"),
        ("Frame", f"{info['width']}x{info['height']} @ {info['fps']} fps"),
        ("Shots", f"{len(shots)} (avg {sum(lens) / len(lens):.2f} s, shortest {min(lens):.2f} s, "
                  f"longest {max(lens):.2f} s)"),
        ("Cuts in first 3 s", str(max(first3 - 1, 0))),
        ("Spoken words", f"{n_words} = {n_words / dur:.2f} words/s" if n_words else "no speech found"),
        ("First word at", f"{first_word:.2f} s" if first_word is not None else "-"),
        ("Words in first 3 s", f'"{hook}"' if hook else "-"),
        ("Transcript source", words["source"] if words else "none"),
    ]
    if meta.get("view_count") and meta.get("channel_follower_count"):
        rows.append(("Views / subs", f"{meta['view_count'] / max(meta['channel_follower_count'], 1):.1f}x"))
    out = ["| Measure | Value |", "|---|---|"] + [f"| {k} | {v} |" for k, v in rows]
    out += ["", "## Shot list", "", "| # | Start | End | Length |", "|---|---|---|---|"]
    out += [f"| {s['n']} | {s['start']:.2f} | {s['end']:.2f} | {s['len']:.2f} |" for s in shots]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description="Measure a short (cuts, pace, words, stills) for a breakdown.")
    ap.add_argument("source", help="video URL (needs yt-dlp) or a local video file")
    ap.add_argument("--out", default=None,
                    help="work folder (default: ./reverse/<slug>). Keep it OUTSIDE any public repo.")
    ap.add_argument("--lang", default="en", help="spoken language for captions/whisper (en, id, ... or auto)")
    ap.add_argument("--scene", type=float, default=0.3, help="scene-change threshold 0-1 (lower = more cuts)")
    ap.add_argument("--whisper-model", default="small", help="faster-whisper model size (tiny/base/small/medium)")
    ap.add_argument("--no-whisper", action="store_true", help="skip faster-whisper, use captions only")
    args = ap.parse_args()

    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"{tool} is not on PATH")

    is_url = re.match(r"^https?://", args.source) is not None
    slug = slugify(args.source.rstrip("/").split("/")[-1].split("?")[0] if is_url else Path(args.source).stem)
    work = Path(args.out) if args.out else Path.cwd() / "reverse" / slug
    work.mkdir(parents=True, exist_ok=True)

    if is_url:
        video, meta = download(args.source, work, args.lang if args.lang != "auto" else "en")
    else:
        video = Path(args.source).expanduser().resolve()
        if not video.exists():
            sys.exit(f"file not found: {video}")
        meta = {"title": video.stem}

    info = probe(video)
    print(f"{info['width']}x{info['height']} {info['fps']} fps, {info['duration']:.1f} s")
    shots = build_shots(find_cuts(video, args.scene), info["duration"])
    print(f"{len(shots)} shots")
    frames = grab_frames(video, shots, work / "frames")
    sheet = contact_sheet(frames, work / "contact_sheet.jpg")
    strip = timeline(video, info["duration"], work / "timeline.jpg")
    long_shots = [s for s in shots if s["len"] > 3.0]
    if long_shots:
        print(f"{len(long_shots)} shot(s) longer than 3 s: check timeline.jpg for morphs/dissolves the cut detector missed")

    words = None
    if not args.no_whisper:
        try:
            words = transcribe(video, args.lang, args.whisper_model)
        except Exception as e:  # model download blocked, no GPU runtime, ...
            print(f"faster-whisper failed ({type(e).__name__}: {str(e)[:120]}), using captions instead")
    if words is None:
        words = parse_vtt(work)
        if words is None:
            print("no transcript: install faster-whisper (pip install faster-whisper) or use a video with captions")

    (work / "meta.json").write_text(json.dumps({**meta, **info}, indent=2, ensure_ascii=False), encoding="utf-8")
    (work / "shots.json").write_text(json.dumps(shots, indent=2), encoding="utf-8")
    if words:
        (work / "words.json").write_text(json.dumps(words, indent=2, ensure_ascii=False), encoding="utf-8")
    (work / "measure.md").write_text(measure_table(meta, info, shots, words), encoding="utf-8")

    print("\nwrote:", work)
    for name in ("measure.md", "meta.json", "shots.json", "words.json" if words else None, "frames/",
                 "contact_sheet.jpg" if sheet else None, "timeline.jpg" if strip else None, video.name):
        if name:
            print("  ", name)
    print("\n" + (work / "measure.md").read_text(encoding="utf-8").split("## Shot list")[0])


if __name__ == "__main__":
    main()
