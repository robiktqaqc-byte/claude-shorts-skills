#!/usr/bin/env python3
"""Turn a shot sheet (JSON) into copy-paste Gemini prompts (images only), and check the formula.

Writes PROMPTS.md next to the shot sheet (or --out): one block per keyframe and per cel layer, in the order to
generate them, with the file name to save it as and which earlier images to attach for consistency. Motion comes
from the images (anime-cel-motion: in-betweens, cut-out layers, effects). --clips also writes CLIPS.md with
photo-to-video prompts, for people who do use an AI video tool.

Targets: the default checks fit a 10-15 s montage. A longer formula sets its own in the sheet, e.g.
  "targets": {"shots": [24, 34], "seconds": [25, 35], "avg": [0.8, 1.3], "max_shot": 2.5}

Example:
  python build_prompts.py shotsheet.json
  python build_prompts.py shotsheet.json --check-only
"""
import argparse
import json
import math
import sys
from pathlib import Path

LETTERS = "abcdefghijkl"


def keyframe_name(shot, k):
    return f"{shot['id']}{LETTERS[k]}.png"


FX_TYPES = {"fire", "water", "heat_haze", "shimmer", "ripple", "sizzle", "steam", "smoke", "embers", "drip",
            "splash", "sparkle", "speedlines", "impact"}  # anime-cel-motion/scripts/fx.py
TWEENS = {"hold", "flow", "dissolve", "cook"}


def check_cel(s, out):
    cel = s["cel"]
    sid = s.get("id", "?")
    if cel.get("tween", "flow") not in TWEENS:
        out.append(("ERROR", f"shot {sid}: cel tween must be one of {', '.join(sorted(TWEENS))}"))
    if cel.get("tween") == "cook" and len(s.get("keyframes", [])) < 2:
        out.append(("ERROR", f"shot {sid}: tween 'cook' needs 2 keyframes (before and after)"))

    def frac_ok(v):
        return all(isinstance(x, (int, float)) and -0.01 <= x <= 1.01 for x in v)

    for e in cel.get("fx", []):
        if e.get("type") not in FX_TYPES:
            out.append(("ERROR", f"shot {sid}: unknown fx '{e.get('type')}'"))
        for key in ("region", "at"):
            if key in e and not frac_ok(e[key]):
                out.append(("ERROR", f"shot {sid}: fx {e.get('type')} {key} must be fractions 0-1 of the frame"))
    for L in cel.get("layers", []):
        if "img" not in L:
            out.append(("ERROR", f"shot {sid}: every layer needs 'img' (its file name in frames/, no extension)"))
        if not L.get("draw"):
            out.append(("WARN", f"shot {sid}: layer {L.get('img', '?')} has no 'draw' text, so no prompt for it"))
    if not cel.get("fx") and not cel.get("layers") and len(s.get("keyframes", [])) < 2:
        out.append(("WARN", f"shot {sid}: a cel shot with one drawing, no layers and no fx does not move"))


def check(sheet):
    """Formula checks. Returns a list of (level, message); level is WARN or ERROR."""
    out = []
    shots = sheet.get("shots", [])
    if not shots:
        return [("ERROR", "no shots")]
    ids = [s.get("id") for s in shots]
    if len(set(ids)) != len(ids):
        out.append(("ERROR", "shot ids must be unique"))
    for s in shots:
        for key in ("id", "beat", "dur", "keyframes"):
            if key not in s:
                out.append(("ERROR", f"shot {s.get('id', '?')}: missing '{key}'"))
        if not s.get("keyframes"):
            out.append(("ERROR", f"shot {s.get('id', '?')}: needs at least one keyframe"))
        elif s.get("play") == "flipbook":
            if len(s["keyframes"]) < 2:
                out.append(("WARN", f"shot {s['id']}: a flipbook needs 2+ drawings"))
            if len(s["keyframes"]) > len(LETTERS):
                out.append(("ERROR", f"shot {s['id']}: at most {len(LETTERS)} drawings"))
        elif "cel" in s:
            check_cel(s, out)
        elif len(s["keyframes"]) > 3:
            out.append(("WARN", f"shot {s['id']}: {len(s['keyframes'])} keyframes; 1-3 reads best "
                                "(or make it a flipbook)"))
    if any(o[0] == "ERROR" for o in out):
        return out

    total = sum(s["dur"] for s in shots)
    n = len(shots)
    tg = sheet.get("targets", {})
    n_lo, n_hi = tg.get("shots", [12, 18])
    s_lo, s_hi = tg.get("seconds", [8, 15.5])
    a_lo, a_hi = tg.get("avg", [0.55, 1.0])
    max_shot = tg.get("max_shot", 1.6)
    w, h = (int(v) for v in sheet.get("size", "1080x1920").lower().split("x"))
    if w >= h:
        out.append(("WARN", f"size {w}x{h} is not vertical; Reels/Shorts want 1080x1920"))
    if not n_lo <= n <= n_hi:
        out.append(("WARN", f"{n} shots; the formula uses {n_lo}-{n_hi}"))
    if not s_lo <= total <= s_hi:
        out.append(("WARN", f"total {total:.1f} s; the formula is {s_lo}-{s_hi} s"))
    if not a_lo <= total / n <= a_hi:
        out.append(("WARN", f"average shot {total / n:.2f} s; target {a_lo}-{a_hi} s"))
    t = 0.0
    cuts_first3 = 0
    for i, s in enumerate(shots):
        end = t + s["dur"]
        if i < n - 1 and end < 3.0:
            cuts_first3 += 1
            if s.get("transition", "cut") == "morph":
                out.append(("WARN", f"shot {s['id']} ends at {end:.1f} s with a morph; in the first 3 s use cut, "
                                    "whip, zoom or flash"))
        if s["dur"] > max_shot and "CORE" not in s["beat"].upper():
            out.append(("WARN", f"shot {s['id']} is {s['dur']} s; only CORE shots should go past {max_shot} s"))
        t = end
    if cuts_first3 < 3:
        out.append(("WARN", f"{cuts_first3} cuts in the first 3 s; target about 4"))
    if not sheet.get("promise") or not sheet.get("payoff"):
        out.append(("WARN", "fill 'promise' and 'payoff': without them there is no reason to rewatch"))
    if "PAYOFF" not in shots[-1]["beat"].upper():
        out.append(("WARN", "the last shot should be the PAYOFF; end on the action, no outro"))
    if "HOOK" not in shots[0]["beat"].upper():
        out.append(("WARN", "the first shot should be the HOOK flat lay (materials, not a character)"))
    return out


def continuity_for(sheet, text):
    text = text.lower()
    lines = []
    for c in sheet.get("continuity", []):
        name = c.split(":", 1)[0].strip().lower()
        stem = name[:-1] if name.endswith("s") and len(name) > 3 else name  # "hands" also matches "one hand"
        if stem and stem in text:
            lines.append(c)
    return lines


def prompt_text(sheet, shot, k):
    st = sheet.get("style", {})
    desc = shot["keyframes"][k]
    w, h = (int(v) for v in sheet.get("size", "1080x1920").lower().split("x"))
    ratio = "vertical 9:16 portrait" if h > w else "horizontal 16:9"
    cont = continuity_for(sheet, " ".join([desc, shot.get("hands", ""), shot.get("angle", "")]))
    lines = []
    tween = shot.get("cel", {}).get("tween", "flow") if "cel" in shot else None
    flip = shot.get("play") == "flipbook" or tween in ("flow", "hold")
    if k == 0:
        lines.append(f"Create a {ratio} image.")
    elif flip:
        prev = keyframe_name(shot, k - 1)
        n = len(shot["keyframes"])
        lines.append(f"Create a {ratio} image: drawing {k + 1} of {n} of a short hand-drawn animation, a fraction "
                     f"of a second after the attached image {prev}. Keep EXACTLY the same framing, camera, background, "
                     "objects, colors and lighting, pixel for pixel where nothing moves. Move only what is described "
                     "below, by a small step.")
        if shot.get("loop") and k == n - 1:
            lines.append(f"This is the last drawing of a loop: it must lead smoothly back to {keyframe_name(shot, 0)}.")
    elif tween == "cook":
        prev = keyframe_name(shot, k - 1)
        lines.append(f"Create a {ratio} image: EXACTLY the attached image {prev}, same framing, same outlines, same "
                     "objects in the same places, same background, but the food has changed as described below "
                     "(colour, texture, char marks, gloss). Do not move or redraw anything else.")
    else:
        prev = keyframe_name(shot, k - 1)
        lines.append(f"Create a {ratio} image that is the NEXT MOMENT of the attached image {prev}: keep exactly "
                     "the same framing, camera angle, objects, colors and lighting. Change only what is described below.")
    lines.append(f"Style: {st.get('look', '')}.")
    if st.get("light"):
        lines.append(f"Light: {st['light']}.")
    if st.get("palette"):
        lines.append(f"Palette: {st['palette']}.")
    lines.append(f"Scene: {desc}.")
    lines.append(f"Camera: {shot.get('angle', 'top-down')}, the subject centered, nothing important in the top 10 % "
                 "or bottom 25 % of the frame.")
    hands = shot.get("hands", "none")
    if hands.strip().lower() == "none":
        lines.append("Hands: none.")
    else:
        lines.append(f"Hands: {hands}" + ("." if "face" in hands.lower() else "; no face, no body visible."))
    if cont:
        lines.append("Keep these exactly as described: " + "; ".join(cont) + ".")
    if shot["id"] != sheet["shots"][0]["id"] or k > 0:
        lines.append("Match the art style of the attached style anchor image exactly.")
    lines.append(f"Avoid: {st.get('negative', 'text, logo, watermark')}.")
    return "\n".join(lines)


def layer_prompt(sheet, shot, layer):
    st = sheet.get("style", {})
    w, h = (int(v) for v in sheet.get("size", "1080x1920").lower().split("x"))
    ratio = "vertical 9:16 portrait" if h > w else "horizontal 16:9"
    base = keyframe_name(shot, 0)
    cont = continuity_for(sheet, layer["draw"])
    lines = [f"Create a {ratio} image with the same size and framing as the attached image {base}.",
             f"Draw ONLY this, as it would sit in that scene (same scale, same angle, same light): {layer['draw']}.",
             "Everything else is a flat, solid, pure green background (#00FF00): no scene, no table, no shadow on "
             "the ground, no green anywhere on the object itself, crisp outline.",
             f"Style: {st.get('look', '')}."]
    if cont:
        lines.append("Keep these exactly as described: " + "; ".join(cont) + ".")
    lines.append("Match the art style of the attached style anchor image exactly.")
    lines.append(f"Avoid: {st.get('negative', 'text, logo, watermark')}.")
    if any(w in layer["draw"].lower() for w in ("herb", "leaf", "leaves", "cilantro", "coriander", "basil",
                                                "lime", "green", "bamboo", "lettuce", "spring onion")):
        lines[2] = lines[2].replace("pure green background (#00FF00)", "pure magenta background (#FF00FF)") \
                           .replace("no green anywhere", "no magenta anywhere")
    return "\n".join(lines)


def video_prompt(sheet, shot):
    kfs = shot["keyframes"]
    lines = []
    if len(kfs) > 1:
        lines.append(f"Start frame: {keyframe_name(shot, 0)}. End frame: {keyframe_name(shot, len(kfs) - 1)}.")
    lines.append("Keep the art style, the framing, the colors and every object exactly as in the "
                 + ("frames." if len(kfs) > 1 else "image."))
    lines.append(f"Action: {kfs[0].rstrip('.')}"
                 + ("; then " + "; then ".join(k[0].lower() + k[1:].rstrip(".") for k in kfs[1:]) if len(kfs) > 1 else "")
                 + ".")
    lines.append("Real-time, natural motion of the hands and the food; steam and heat move gently. "
                 + ("The camera shakes slightly with each hit." if shot.get("motion") == "shake"
                    else "The camera stays still."))
    lines.append("No new objects, no faces, no text, no cuts, no music.")
    return "\n".join(lines)


def clip_priority(shot):
    beat = shot["beat"].upper()
    if "PAYOFF" in beat:
        return 0
    if "CORE" in beat:
        return 1
    if len(shot["keyframes"]) > 1:
        return 2
    if shot.get("motion") == "shake" or "ACTION" in beat:
        return 3
    return 4


def build_clips(sheet, have=None):
    have = have or set()
    shots = sorted(sheet["shots"], key=clip_priority)
    md = [f"# Video clips: {sheet.get('title', 'untitled')}", "",
          "Make these in **Google Flow** (Veo, Fast model is enough) or the Gemini app, most important first. "
          "A shot with two images uses **Frames to Video** (start + end frame); a shot with one image uses "
          "**image to video**. Portrait 9:16 if offered (a landscape clip is cropped to the centre). Save each "
          "clip as `frames/<id>.mp4`. Shots without a clip fall back to their stills, so stop whenever the "
          "credits run out.", ""]
    for n, shot in enumerate(shots, 1):
        name = f"{shot['id']}.mp4"
        if name in have:
            md += [f"{n}. `frames/{name}`: already made, skip.", ""]
            continue
        mode = "Frames to Video" if len(shot["keyframes"]) > 1 else "Image to Video"
        frames = ", ".join(f"`{keyframe_name(shot, k)}`" for k in
                           ((0, len(shot["keyframes"]) - 1) if len(shot["keyframes"]) > 1 else (0,)))
        md.append(f"{n}. **Shot {shot['id']} · {shot['beat']} · {shot['dur']} s in the video** · {mode} · "
                  f"frames {frames} · save as `frames/{name}`")
        md += ["```", video_prompt(sheet, shot), "```", ""]
    return "\n".join(md)


def build(sheet, have=None):
    have = have or set()
    first = sheet["shots"][0]
    anchor = keyframe_name(first, 0)
    md = [f"# Prompts: {sheet.get('title', 'untitled')}", "",
          "Generate in this order in Gemini. Save each image under `frames/` with the exact file name given.",
          f"`{anchor}` is the **style anchor**: generate it first, regenerate until you love it, then attach it to "
          "every later prompt. Start a new chat if the style drifts, attaching the anchor again.", "",
          "**Motion (no AI video):** shots with a `cel` block move with anime-cel-motion: in-betweens between "
          "drawings, cut-out layers on flat green (or magenta) and effects (fire, water, steam...). Flipbook shots "
          "play their drawings like hand-drawn anime. Every image here is a normal image run.",
          "",
          f"Promise: {sheet.get('promise', '-')}  ", f"Payoff: {sheet.get('payoff', '-')}", ""]
    t = 0.0
    for shot in sheet["shots"]:
        md.append(f"## Shot {shot['id']} · {shot['beat']} · {t:.1f}-{t + shot['dur']:.1f} s · "
                  f"motion {shot.get('motion', 'push_in')} · then {shot.get('transition', 'cut')}")
        if shot.get("play") == "flipbook":
            md.append(f"Flipbook: {len(shot['keyframes'])} drawings"
                      + (", looped" if shot.get("loop") else "")
                      + f" at {shot.get('draw_fps', 'even spacing')} per second. Make each drawing from the previous "
                        "one, so only the moving part changes.")
            md.append("")
        for k in range(len(shot["keyframes"])):
            name = keyframe_name(shot, k)
            if name in have:
                md += [f"`frames/{name}`: already made, skip.", ""]
                continue
            attach = []
            if name != anchor:
                attach.append(f"`{anchor}` (style anchor)")
            if k > 0:
                attach.append(f"`{keyframe_name(shot, k - 1)}` (previous moment)")
            md.append(f"**Save as `frames/{name}`**" + (f" · attach {', '.join(attach)}" if attach else ""))
            md += ["```", prompt_text(sheet, shot, k), "```", ""]
        cel = shot.get("cel", {})
        if cel:
            parts = [f"tween {cel.get('tween', 'flow' if len(shot['keyframes']) > 1 else 'hold')}"]
            if cel.get("fx"):
                parts.append("fx " + ", ".join(e["type"] for e in cel["fx"]))
            md.append("Cel: " + "; ".join(parts) + ".")
            md.append("")
        for L in cel.get("layers", []):
            name = f"{L['img']}.png"
            if name in have:
                md += [f"`frames/{name}`: already made, skip.", ""]
                continue
            if not L.get("draw"):
                continue
            scene = keyframe_name(shot, 0)
            md.append(f"**Layer · save as `frames/{name}`** · attach "
                      + (f"`{anchor}` (style anchor), `{scene}` (the scene)" if scene != anchor
                         else f"`{anchor}` (style anchor and the scene)"))
            md += ["```", layer_prompt(sheet, shot, L), "```", ""]
        t += shot["dur"]
    return "\n".join(md)


def main():
    ap = argparse.ArgumentParser(description="Shot sheet JSON -> Gemini image prompts (PROMPTS.md) + formula check.")
    ap.add_argument("shotsheet", help="shot sheet JSON (see templates/shotsheet.example.json)")
    ap.add_argument("--out", default=None, help="output file (default: PROMPTS.md next to the shot sheet)")
    ap.add_argument("--check-only", action="store_true", help="only run the formula checks")
    ap.add_argument("--frames", default=None, help="frames folder: images/clips already in it are marked 'skip'")
    ap.add_argument("--clips", action="store_true",
                    help="also write CLIPS.md: AI video prompts per shot (Google Flow / Veo), only if you use one")
    args = ap.parse_args()

    path = Path(args.shotsheet)
    sheet = json.loads(path.read_text(encoding="utf-8"))
    issues = check(sheet)
    total = sum(s.get("dur", 0) for s in sheet.get("shots", []))
    n_kf = sum(len(s.get("keyframes", [])) + sum(1 for L in s.get("cel", {}).get("layers", []) if L.get("draw"))
               for s in sheet.get("shots", []))
    print(f"{len(sheet.get('shots', []))} shots, {total:.1f} s, {n_kf} images to generate")
    for level, msg in issues:
        print(f"{level}: {msg}")
    if not issues:
        print("formula check: OK")
    if any(level == "ERROR" for level, _ in issues):
        sys.exit(1)
    if args.check_only:
        return
    out = Path(args.out) if args.out else path.with_name("PROMPTS.md")
    have = set()
    if args.frames and Path(args.frames).is_dir():
        files = list(Path(args.frames).iterdir())
        have = {p.stem + ".png" for p in files if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")}
        have |= {p.stem + ".mp4" for p in files if p.suffix.lower() in (".mp4", ".mov", ".webm", ".m4v")}
    done = sum(1 for s in sheet["shots"] for k in range(len(s["keyframes"])) if keyframe_name(s, k) in have)
    done += sum(1 for s in sheet["shots"] for L in s.get("cel", {}).get("layers", [])
                if L.get("draw") and f"{L['img']}.png" in have)
    todo = n_kf - done
    if have:
        print(f"{n_kf - todo} images already in {args.frames}, {todo} still to make")
    out.write_text(build(sheet, have), encoding="utf-8")
    print("wrote", out)
    if args.clips:
        clips_out = out.with_name("CLIPS.md")
        clips_out.write_text(build_clips(sheet, have), encoding="utf-8")
        print("wrote", clips_out)


if __name__ == "__main__":
    main()
