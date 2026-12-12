#!/usr/bin/env python3
"""Pack PROMPTS.md into a zip for Gemini, with the reference images to attach.

Text alone is not enough for Gemini to keep a character and a kitchen the same, so the zip carries the
actual reference images (character sheet, kitchen set). The locked world is checked first (same rules as
refs_prompts.py): no pack without the locked references.

--mode chat (default, fastest): the zip is uploaded to Gemini as it is. GEMINI_INSTRUCTIONS.txt tells
Gemini to study the reference images in lampiran/, keep the rules (style, character, kitchen) and draw the
images in order, one per reply; the user only types "next" (or "redo ..."). 00_BACA.txt says what to type.
A second drawing ("b") comes right after its "a", so "the previous image" is the one to change. A new chat
starts once at --restart-at (default: the first "a" image past the middle), with the zip and 01a, so the
style does not drift. CHAT.txt is the manual fallback: the same images as messages to paste into one chat.

--mode folders: one folder per image with prompt.txt, its attachments and BACA.txt (a new upload per image).

Example:
  python gemini_pack.py project/PROMPTS.md --world <WORLD_DIR> --frames project/frames --out project/gemini_pack.zip
  python gemini_pack.py project/PROMPTS.md --world <WORLD_DIR> --mode folders
"""
import argparse
import re
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from refs_prompts import load_world, verify  # noqa: E402

NAMES = {"character sheet": "karakter", "kitchen set": "dapur", "style anchor": "gaya_01a", "previous moment": "sebelumnya"}


def to_jpeg(src, dst):
    """Small, high-quality JPEG copy so the zip stays easy to download on a phone."""
    from PIL import Image
    im = Image.open(src).convert("RGB")
    if max(im.size) > 2048:
        im.thumbnail((2048, 2048))
    im.save(dst, "JPEG", quality=92)


DROP = ("Style:", "Light:", "Palette:", "Match the art style", "Avoid:")  # said once in the opening rules


def chat_text(prompt):
    """A prompt as a follow-up message: the per-video rules are in the first message, so keep only what changes."""
    lines = []
    for ln in prompt.strip().splitlines():
        if ln.startswith(DROP):
            continue
        if ln.startswith("Create a vertical 9:16 portrait image"):
            ln = ln[len("Create a vertical 9:16 portrait image"):].lstrip(".: ")
            if not ln:
                continue
        ln = re.sub(r"the attached image (\w+)\.png", r"the previous image (\1)", ln)
        ln = ln.replace("the attached ", "the ")
        lines.append(ln)
    return "\n".join(lines)


def rules_text(world, anchor):
    st = world.get("style", {})
    man = re.sub(r"^\w+:\s*", "", world.get("character", ""))
    rules = [
        "I am making one short vertical cooking video, one image per message. Rules for EVERY image in this chat:",
        "1. A vertical 9:16 portrait image, one image per reply, no text, letters, logo or watermark.",
        f"2. Style: {st.get('look', '')}. Light: {st.get('light', '')}. Palette: {st.get('palette', '')}.",
        f"3. The man and his hands are always exactly the man in the attached character sheet ({man}). "
        "Never change his face, hair, glasses or clothes. In hand shots only his hands and forearms show.",
        "4. The kitchen is always exactly the attached kitchen set image: same walls, shelves, window, stove and red table.",
        "5. " + ("Match the art style of the attached style anchor image (image 1 of this video) exactly."
                 if anchor else "Every later image matches the art style of the first image in this chat exactly."),
        f"6. Avoid: {st.get('negative', '')}.",
    ]
    return "\n".join(rules)


START = "Open this zip, read GEMINI_INSTRUCTIONS.txt and follow it exactly. Start with image {img}."


def instructions(world, items, refs, anchor):
    """The file Gemini reads from the zip: references, rules, how to take turns, then every image in order."""
    st = world.get("style", {})
    man = re.sub(r"^\w+:\s*", "", world.get("character", ""))
    names = {"karakter": "the character sheet of the man (his face, hair, glasses, skin and clothes)",
             "dapur": "the kitchen set, the only background of this video"}
    lines = [f"You are my illustrator for one short vertical cooking video: {len(items)} images, drawn one by one.",
             "", "REFERENCE IMAGES in this zip (open and study them before drawing anything):"]
    for r in refs:
        tag = re.sub(r"^\d+_", "", Path(r).stem)
        lines.append(f"- {r}: {names.get(tag, tag)}")
    if anchor:
        lines.append(f"- {anchor}: image 01a, the style anchor; every image matches its art style")
    lines += ["",
              "RULES for EVERY image:",
              "1. A vertical 9:16 portrait image. No text, letters, logo or watermark in the image.",
              f"2. Style: {st.get('look', '')}. Light: {st.get('light', '')}. Palette: {st.get('palette', '')}.",
              f"3. The man and his hands are always exactly the man in the character sheet ({man}). Never change "
              "his face, hair, glasses, skin or clothes. In hand shots only his hands and forearms show, with the "
              "same sleeves as in the sheet.",
              "4. The kitchen is always exactly the kitchen set image: same walls, shelves, window, stove and red table.",
              "5. Every image matches the art style of image 01a" + (" (" + anchor + ")." if anchor else
                                                                     ", the first image you draw."),
              f"6. Avoid: {st.get('negative', '')}.",
              "",
              "HOW WE WORK:",
              "- Draw exactly ONE image per reply, in the order below, starting with the image I name.",
              "- Under the image write only its name (for example: 01a). No other text.",
              "- Then wait. When I write \"next\", draw the following image. When I write \"redo\", draw the same",
              "  image again and fix what I say.",
              "- A \"b\" image is its \"a\" image (the previous one) with only the described change: same framing,",
              "  same objects in the same places.",
              "", "IMAGES:"]
    for img, _, prompt in items:
        lines += ["", f"### {img}", chat_text(prompt)]
    return "\n".join(lines) + "\n"


def baca(items, refs, restart_at, zipname):
    first = items[0][0]
    out = [f"PAKET GEMINI: {len(items)} gambar. Satu file zip ini berisi instruksi dan gambar referensinya.", "",
           f"1. Buka chat BARU di Gemini (mode gambar). Unggah file {zipname} ini, lalu ketik:",
           f"   {START.format(img=first)}",
           "2. Simpan setiap gambar dengan nama yang Gemini tulis di bawahnya (01a.png, 02a.png, ...).",
           "3. Ketik  next  untuk gambar berikutnya. Kalau ada yang salah (wajah, jaket, dapur, minuman di meja),",
           "   ketik misalnya:  redo, the man's jacket must be olive green as in the character sheet"]
    if restart_at:
        out += [f"4. Mulai gambar {restart_at}: buka chat BARU, unggah lagi zip ini plus 01a.png, lalu ketik:",
                f"   {START.format(img=restart_at)} The attached 01a.png is image 01a, the style anchor.",
                "   Chat baru menjaga gaya tetap sama sampai akhir."]
    out += ["5. Kirim semua gambar ke Claude dalam satu zip.", "",
            "Kalau Gemini bilang tidak bisa membuka gambar di dalam zip: unggah tiga file dari zip ini",
            f"(GEMINI_INSTRUCTIONS.txt, {', '.join(refs)}) lalu ketik kalimat yang sama.",
            "Cara lama (tempel pesan satu per satu) ada di CHAT.txt."]
    return "\n".join(out) + "\n"


def pack_chat(items, world, ref_files, frames, out, restart_at):
    """GEMINI_INSTRUCTIONS.txt + 00_BACA.txt + CHAT.txt + lampiran/: the zip is all Gemini needs."""
    ids = [it[0] for it in items]
    if restart_at is None:
        half = len(items) // 2
        restart_at = next((i for i in ids[half:] if i.endswith("a")), None) if len(items) > 8 else None
    elif restart_at == "none":
        restart_at = None
    elif restart_at not in ids:
        sys.exit(f"--restart-at {restart_at}: no such image (have {', '.join(ids)})")
    by_label = {}
    for r in world.get("refs", []):
        if r["file"] in ref_files:
            by_label[NAMES.get(r.get("label", ""), re.sub(r"\W+", "_", r.get("label", "ref")))] = ref_files[r["file"]]
    anchor_src = None
    if frames is not None:
        anchor_src = next((frames / f"01a{e}" for e in (".png", ".jpg", ".jpeg", ".webp") if (frames / f"01a{e}").exists()), None)

    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / out.stem
        (root / "lampiran").mkdir(parents=True)
        refs = []
        for n, (tag, src) in enumerate(by_label.items(), start=1):
            dst = root / "lampiran" / f"{n}_{tag}.jpg"
            to_jpeg(src, dst)
            refs.append(f"lampiran/{dst.name}")
        anchor = None
        if anchor_src is not None:
            to_jpeg(anchor_src, root / "lampiran" / "gaya_01a.jpg")
            anchor = "lampiran/gaya_01a.jpg"

        blocks, chat_no, msg_no = [], 0, 0
        for img, header, prompt in items:
            first = msg_no == 0 or img == restart_at
            if first:
                chat_no += 1
                msg_no = 0
                start = img
                end = ids[ids.index(restart_at) - 1] if (restart_at and chat_no == 1 and restart_at in ids) else ids[-1]
                blocks.append(f"\n=== CHAT {chat_no}: chat BARU di Gemini, gambar {start} sampai {end} ===\n")
            msg_no += 1
            body = chat_text(prompt)
            if first:
                use_anchor = img != "01a"
                attach = list(refs) + ([anchor or "01a.png (gambar 01a yang sudah Anda simpan)"] if use_anchor else [])
                body = rules_text(world, use_anchor) + f"\n\nImage {img}:\n" + body
                head = f"--- PESAN {msg_no} · lampirkan: {', '.join(attach)} · simpan hasilnya: {img}.png ---"
            else:
                body = f"Next image ({img}), same rules, same man, same kitchen:\n" + body
                head = f"--- PESAN {msg_no} · tanpa lampiran · simpan hasilnya: {img}.png ---"
            blocks.append(head + "\n" + body + "\n")

        guide = [
            f"CARA MANUAL (bila Gemini tidak bisa membaca zip): {len(items)} gambar, {chat_no} chat.",
            "1. Buka chat baru di Gemini. Tempel PESAN 1 bersama lampirannya (folder lampiran/), kirim.",
            "2. Simpan gambarnya dengan nama yang tertulis. Lanjut ke pesan berikutnya DI CHAT YANG SAMA:",
            "   salin, tempel, kirim. Tidak perlu mengunggah apa pun lagi.",
            "3. Cek cepat tiap gambar: wajah dan pakaian sama dengan lembar karakter, dapur sama, benda wajib",
            "   dunia (mis. minuman di meja) ada bila ada meja. Kalau salah, ketik di chat yang sama:",
            "   \"Redo this image: the man and the kitchen must be exactly as in the attached sheets.\"",
            "4. Di CHAT 2 buka chat baru dan lampirkan lagi gambar referensi plus 01a. Ini menjaga gaya tetap sama.",
            "   Kalau gaya mulai melenceng sebelum itu, buka chat baru lebih awal dengan pesan pembuka CHAT 2.",
            "5. Kirim semua gambar ke Claude dalam satu zip.",
        ]
        (root / "CHAT.txt").write_text("\n".join(guide) + "\n" + "\n".join(blocks), encoding="utf-8")
        (root / "GEMINI_INSTRUCTIONS.txt").write_text(instructions(world, items, refs, anchor), encoding="utf-8")
        (root / "00_BACA.txt").write_text(baca(items, refs, restart_at, out.name), encoding="utf-8")
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(root.rglob("*")):
                if f.is_file():
                    z.write(f, f.relative_to(root.parent))
    mb = out.stat().st_size / 1024 / 1024
    print(f"wrote {out} (CHAT.txt: {len(items)} messages in {chat_no} chat(s), restart at {restart_at or '-'}, {mb:.1f} MB)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("prompts", help="PROMPTS.md after refs_prompts.py")
    ap.add_argument("--world", required=True, help="world.json or its folder (the locked world)")
    ap.add_argument("--frames", help="frames folder: existing images (01a, previous drawings) are packed too")
    ap.add_argument("--out", default="gemini_pack.zip", help="output zip")
    ap.add_argument("--only", help="comma-separated image ids to pack (e.g. 01a or 02a,03a)")
    ap.add_argument("--mode", choices=("chat", "folders"), default="chat",
                    help="chat: one Gemini chat, references attached once (default); folders: one folder per image")
    ap.add_argument("--restart-at", help="chat mode: image id that opens the second chat (default: auto, mid-way; 'none' for one chat)")
    args = ap.parse_args()

    wfile, world = load_world(args.world)
    refs, fatal, _ = verify(wfile, world)
    if fatal:
        for m in fatal:
            print(f"LOCKED: {m}", file=sys.stderr)
        sys.exit(1)
    ref_files = {r["file"]: wfile.parent / r["file"] for r in refs}
    frames = Path(args.frames) if args.frames else None
    only = set(args.only.split(",")) if args.only else None

    text = Path(args.prompts).read_text(encoding="utf-8")
    items = re.findall(r"\*\*Save as `frames/([0-9]+[a-z])\.png`\*\*(.*?)\n```\n(.*?)\n```", text, re.S)
    if not items:
        sys.exit("no prompts found: run build_prompts.py and refs_prompts.py first")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if only:
        items = [it for it in items if it[0] in only]
    if args.mode == "chat":
        return pack_chat(items, world, ref_files, frames, out, args.restart_at)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / out.stem
        root.mkdir()
        order, missing_total = [], 0
        for n, (img, header, prompt) in enumerate(items, start=1):
            folder = root / f"{n:02d}_{img}"
            folder.mkdir()
            (folder / "prompt.txt").write_text(prompt.strip() + "\n", encoding="utf-8")
            attach = re.findall(r"`([^`]+)`\s*\(([^)]+)\)", header)
            packed, todo = [], []
            for name, label in attach:
                tag = NAMES.get(label, re.sub(r"\W+", "_", label))
                src = ref_files.get(name)
                if src is None and frames is not None:
                    cand = [frames / name] + [frames / (Path(name).stem + e) for e in (".png", ".jpg", ".jpeg", ".webp")]
                    src = next((c for c in cand if c.exists()), None)
                if src is not None and src.exists():
                    dst = folder / f"lampiran{len(packed) + 1}_{tag}.jpg"
                    to_jpeg(src, dst)
                    packed.append(dst.name)
                else:
                    todo.append(f"{name} ({label})")
            missing_total += len(todo)
            lines = [f"Gambar {img}  ->  simpan hasilnya sebagai {img}.png", "",
                     "1. Buka chat Gemini untuk video ini (chat yang sama dari awal sampai akhir).",
                     "2. Unggah SEMUA gambar di folder ini:"] + [f"   - {p}" for p in packed]
            if todo:
                lines += ["   dan juga gambar yang sudah Anda buat sebelumnya (belum ada di paket):"] + [f"   - {t}" for t in todo]
            lines += ["3. Salin seluruh isi prompt.txt, tempel, kirim.",
                      "4. Cek: karakter sama dengan lampiran karakter, dapur sama, es teh ada di meja bila ada meja.",
                      "   Kalau beda, minta ulang di chat yang sama: \"Ulangi, karakter dan dapur harus persis seperti lampiran.\""]
            (folder / "BACA.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
            order.append(f"{n:02d}_{img}: {len(packed)} lampiran di folder" + (f", {len(todo)} dari HP" if todo else ""))
        (root / "00_URUTAN.txt").write_text(
            "Kerjakan folder berurutan. Buat 01a dulu dan kirim ke Claude untuk dicek sebelum lanjut.\n"
            "Setiap folder: unggah semua gambar di dalamnya + tempel prompt.txt.\n\n" + "\n".join(order) + "\n",
            encoding="utf-8")
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(root.rglob("*")):
                if f.is_file():
                    z.write(f, f.relative_to(root.parent))
    mb = out.stat().st_size / 1024 / 1024
    print(f"wrote {out} ({len(order)} image folders, {mb:.1f} MB; {missing_total} attachment(s) to add from the phone)")


if __name__ == "__main__":
    main()
