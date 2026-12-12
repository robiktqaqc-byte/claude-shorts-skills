#!/usr/bin/env python3
"""Pack PROMPTS.md into a zip for Gemini, with the reference images to attach.

Text alone is not enough for Gemini to keep a character and a kitchen the same, so the zip carries the
actual reference images (character sheet, kitchen set). The locked world is checked first (same rules as
refs_prompts.py): no pack without the locked references.

--mode chat (default, fastest): CHAT.txt holds the messages for ONE Gemini chat. The first message attaches
the references once and states the rules (style, character, kitchen); every later image is one short
message pasted into the same chat, with no new uploads. A second drawing ("b") follows its "a" directly,
so "the previous image" is the one to change. The chat restarts once at --restart-at (default: the first
"a" image past the middle), re-attaching the references and 01a, so the style does not drift. pesan/
holds the same messages as one file each, for copying on a phone.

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


def pack_chat(items, world, ref_files, frames, out, restart_at):
    """CHAT.txt + pesan/ + lampiran/: one Gemini chat, references uploaded once (twice with the restart)."""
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
        (root / "pesan").mkdir()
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
            (root / "pesan" / f"{ids.index(img) + 1:02d}_chat{chat_no}_{img}.txt").write_text(body + "\n", encoding="utf-8")

        guide = [
            f"SATU CHAT GEMINI: {len(items)} gambar, {chat_no} chat.",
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
