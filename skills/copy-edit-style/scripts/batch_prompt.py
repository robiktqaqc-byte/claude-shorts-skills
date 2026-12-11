#!/usr/bin/env python3
"""Shot sheet -> ONE Gemini message that makes every image of the video, in order.

The user pastes one message, attaches the reference images once, and types "lanjut" (continue) whenever Gemini
stops. Each item says either its camera ([wide shot], [macro close-up]...) or "SAME framing as <image>" for
drawings of one shot and for jump cuts, so in-betweens and jump cuts stay on one framing.

Shot sheet: video-maker format (see video-maker/templates/shotsheet.example.json), plus optional:
  "refs": [{"file": "ref/character.png", "what": "character image", "for": "the man"}]
      reference images the user attaches; "for" = the continuity name that needs it (items that mention it
      get a note)
  per shot "same_as_prev": true   force "SAME framing as the previous image" (otherwise: drawings b/c of a shot,
      and shots whose beat says "jump cut" with the same angle as the shot before)

Images already in --frames are left out. Writes PROMPT-BATCH.md next to the sheet.

Examples:
  python batch_prompt.py project/shotsheet.json --frames project/frames
  python batch_prompt.py project/shotsheet.json --lang en
"""
import argparse
import json
import sys
from pathlib import Path

LETTERS = "abcdefghij"
HOWTO = {
    "id": ["# Prompt sekaligus (Gemini)", "",
           "1. Buka chat baru di Gemini, lampirkan: {attach}.",
           "2. Salin seluruh isi kotak di bawah, kirim.",
           "3. Setiap kali Gemini berhenti, ketik `lanjut`.",
           "4. Kirim semua gambar ke Claude: tanpa perlu diberi nama atau diurutkan.",
           "Kalau gaya atau wajah mulai berubah: chat baru, lampirkan gambar yang sama, tempel pesan ini lagi, lalu "
           "tulis `mulai dari <nama>`.", ""],
    "en": ["# One-message prompt (Gemini)", "",
           "1. Open a new Gemini chat and attach: {attach}.",
           "2. Copy everything in the box below and send it.",
           "3. Whenever Gemini stops, type `continue`.",
           "4. Send all the images to Claude: no need to name or sort them.",
           "If the style or the face drifts: new chat, attach the same images, paste this again, then write "
           "`start from <name>`.", ""],
}


def name_of(shot, k):
    return f"{shot['id']}{LETTERS[k]}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("shotsheet", help="shot sheet JSON")
    ap.add_argument("--frames", default=None, help="frames folder: images already there are left out")
    ap.add_argument("--out", default=None, help="output file (default: PROMPT-BATCH.md next to the sheet)")
    ap.add_argument("--lang", choices=["id", "en"], default="id", help="language of the how-to lines (default id)")
    args = ap.parse_args()

    path = Path(args.shotsheet)
    if not path.is_file():
        sys.exit(f"not found: {path}")
    sheet = json.loads(path.read_text(encoding="utf-8"))
    have = set()
    if args.frames and Path(args.frames).is_dir():
        have = {p.stem for p in Path(args.frames).iterdir()
                if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")}

    st = sheet.get("style", {})
    refs = sheet.get("refs", [])
    shots = sheet["shots"]
    anchor = name_of(shots[0], 0)
    items, prev_name, prev_angle = [], None, None
    for shot in shots:
        for k, desc in enumerate(shot["keyframes"]):
            name = name_of(shot, k)
            same = k > 0 or shot.get("same_as_prev") or (
                "jump cut" in shot.get("beat", "").lower() and shot.get("angle") == prev_angle)
            if name not in have:
                text = desc.rstrip(".")
                for lead in ("Same framing as before: ", "Same framing: ", "Same wide framing: ",
                             "Same top-down framing: ", "Same framing, "):
                    if text.startswith(lead):
                        text = text[len(lead)].upper() + text[len(lead) + 1:]
                hands = shot.get("hands", "none")
                if same and prev_name:
                    line = f"{name}: SAME framing as {prev_name}, only this changes: {text}."
                else:
                    line = f"{name}: [{shot.get('angle', 'medium shot')}] {text}."
                if not (same and prev_name) and hands.lower() != "none" and hands.lower() not in text.lower():
                    line += f" Hands: {hands}."
                for r in refs:
                    if r.get("for") and r["for"].lower() in (desc + " " + hands).lower():
                        line += f" (use the attached {r.get('what', r['file'])})"
                items.append(line)
            prev_name, prev_angle = name, shot.get("angle")

    if not items:
        print("every image is already in", args.frames)
        return
    attach = [f"`{anchor}` (style anchor)" if anchor in have else None] + \
             [f"`{r['file']}` ({r.get('what', 'reference')})" for r in refs]
    attach = [a for a in attach if a]
    rules = [f"Make a series of {len(items)} images for one short video, ONE image per item, in the order of "
             "the list. Write the item name (e.g. \"" + items[0].split(":")[0] + "\") above each image. Make as "
             "many as you can per reply; when I write \"lanjut\" or \"continue\", go on with the next item.", "",
             "RULES FOR EVERY IMAGE",
             "- Vertical 9:16 portrait." if "x" in sheet.get("size", "1080x1920") and
             int(sheet.get("size", "1080x1920").split("x")[1]) > int(sheet.get("size", "1080x1920").split("x")[0])
             else "- Horizontal 16:9.",
             f"- Style: {st.get('look', '')}. Copy the style of the attached images exactly."]
    if st.get("light"):
        rules.append(f"- Light: {st['light']}.")
    if st.get("palette"):
        rules.append(f"- Palette: {st['palette']}.")
    for c in sheet.get("continuity", []):
        key, _, desc = c.partition(":")
        rules.append(f"- {key.strip().capitalize()}, identical in every image: {desc.strip() or key}.")
    rules += ["- \"SAME framing as X\" means: identical camera, background and objects as image X; change only "
              "what is described.",
              "- Keep the subject in the middle; nothing important in the bottom quarter.",
              f"- Avoid: {st.get('negative', 'text, logo, watermark')}.", "", "THE LIST"] + items

    md = [line.format(attach=", ".join(attach) or "the reference images") for line in HOWTO[args.lang]]
    md += ["```", "\n".join(rules), "```", ""]
    out = Path(args.out) if args.out else path.with_name("PROMPT-BATCH.md")
    out.write_text("\n".join(md), encoding="utf-8")
    print(f"{len(items)} images in one message -> {out}")


if __name__ == "__main__":
    main()
