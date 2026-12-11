#!/usr/bin/env python3
"""Sequence plan (JSON, ~30 frames) -> checks + copy-paste Gemini prompts, one per image, in SEQUENCE_PROMPTS.md.

Gemini makes every image. The example image (e.g. made in Google Flow) only sets the look. Each image after the
first is an EDIT of the previous image ("same picture, only this changed"), with the example attached again, so the
30 images stay one continuous scene and sequence.py can morph them smoothly.

Example:
  python sequence_prompts.py project/sequence.json --frames project/frames
Images that already exist in --frames are marked "skip", so a revision only asks for the missing ones.
See templates/sequence.example.json for the plan format.
"""
import argparse
import json
import sys
from pathlib import Path

EXTS = (".png", ".jpg", ".jpeg", ".webp")
FRESH_CHAT_EVERY = 8   # start a new Gemini chat this often, so the style does not drift


def check(plan):
    warns = []
    frames = plan.get("frames", [])
    if not 20 <= len(frames) <= 40:
        warns.append(f"{len(frames)} frames: aim for 24-36 (about 30 for 15 s)")
    for key in ("style", "stage"):
        if not plan.get(key):
            warns.append(f"no '{key}': every prompt repeats it, so the images match")
    if not plan.get("reference"):
        warns.append("no 'reference' image: without the example the look is up to Gemini")
    beats = [f.get("beat", "").upper() for f in frames]
    if frames and beats[0] != "HOOK":
        warns.append("frame 01 is not the HOOK: open on the subject, not a scene-setter")
    if frames and beats[-1] != "PAYOFF":
        warns.append("the last frame is not the PAYOFF: end on the satisfying moment")
    for i, f in enumerate(frames, 1):
        t = f.get("text", "")
        if not t:
            warns.append(f"frame {i:02d} has no text")
        elif t.count(",") + t.count(" and ") > 4 and i > 1:
            warns.append(f"frame {i:02d} changes many things: one small change per frame morphs best")
        if any(w in t.lower() for w in ("new angle", "close-up", "cut to", "zoom", "another room")):
            warns.append(f"frame {i:02d} moves the camera: keep the camera fixed, change only the subject")
    return warns


def continuity_for(plan, text):
    t = text.lower()
    return [c for c in plan.get("continuity", []) if c.split(":")[0].strip().lower() in t]


def existing(folder, i):
    if not folder:
        return None
    for ext in EXTS:
        p = Path(folder) / f"{i:02d}{ext}"
        if p.exists():
            return p
    return None


def build(plan, folder):
    st = plan.get("style", {})
    ref = plan.get("reference", "reference.png")
    frames = plan["frames"]
    style = ", ".join(v for v in (st.get("look"), st.get("light"), "palette: " + st["palette"]
                                  if st.get("palette") else "") if v)
    out = [f"# {plan.get('title', 'Sequence')}: {len(frames)} Gemini images", "",
           f"Attach `{ref}` ({plan.get('reference_note', 'the example image')}) to every prompt. Save each image "
           f"as `frames/NN.png` (01-{len(frames):02d}). Make `01` first and check it before the rest.",
           f"Start a new Gemini chat every {FRESH_CHAT_EVERY} images (attach the example and the last image again).",
           "If an image changes the camera, the room or the style, ask Gemini again with the same prompt "
           "before going on: every later image builds on it.", ""]
    for i, f in enumerate(frames, 1):
        done = existing(folder, i)
        head = f"## {i:02d}" + (f" ({f['beat'].upper()})" if f.get("beat") else "")
        if done:
            out += [head + f": skip ({done.name} exists)", ""]
            continue
        cont = continuity_for(plan, f["text"])
        if i == 1:
            attach = f"`{ref}`"
            body = [f"Create one image in the exact style, light and colours of the attached example "
                    f"(copy the look only, not its content).",
                    f"STYLE: {style}",
                    f"CAMERA: {plan.get('stage', '')}",
                    f"IMAGE: {f['text']}"]
        else:
            attach = f"`{ref}` + `frames/{i - 1:02d}.png`"
            body = [f"Edit the attached image {i - 1:02d}: keep everything the same - camera position, framing, "
                    f"zoom, background, light, colours and style (as in the example image). "
                    f"Change only this, as a small step forward in time:",
                    f"CHANGE: {f['text']}",
                    f"STYLE: {style}"]
        if cont:
            body.append("KEEP EXACTLY: " + "; ".join(cont))
        body.append("NEGATIVE: " + st.get("negative", "text, logo, watermark"))
        if i > 1 and (i - 1) % FRESH_CHAT_EVERY == 0:
            out.append(f"_New chat here: attach the example and `frames/{i - 1:02d}.png`._")
            out.append("")
        out += [head, f"Attach: {attach}", "```", *body, "```", ""]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description="Sequence plan -> checks + Gemini prompts for every image.")
    ap.add_argument("plan", help="sequence plan JSON (see templates/sequence.example.json)")
    ap.add_argument("--frames", default=None, help="frames folder: images already in it (NN.png) are marked 'skip'")
    ap.add_argument("--out", default=None, help="output file (default: SEQUENCE_PROMPTS.md next to the plan)")
    ap.add_argument("--check-only", action="store_true", help="only run the checks")
    args = ap.parse_args()

    plan_path = Path(args.plan)
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if not plan.get("frames"):
        sys.exit("the plan has no 'frames'")
    warns = check(plan)
    for w in warns:
        print("WARN", w)
    if not warns:
        print(f"OK: {len(plan['frames'])} frames")
    if args.check_only:
        return
    out = Path(args.out) if args.out else plan_path.with_name("SEQUENCE_PROMPTS.md")
    out.write_text(build(plan, args.frames), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
