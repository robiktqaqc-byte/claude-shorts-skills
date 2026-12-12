#!/usr/bin/env python3
"""Pack PROMPTS.md into a zip for Gemini: one folder per image with the prompt and the images to attach.

Text alone is not enough for Gemini to keep a character and a kitchen the same, so every folder carries
the actual reference images it needs (character sheet, kitchen set) next to prompt.txt. Images that are
made during the video (the style anchor 01a, the previous drawing of a shot) are copied in too when they
already exist in --frames; otherwise BACA.txt names them so they are attached from the phone.

The locked world is checked first (same rules as refs_prompts.py): no pack without the locked references.

Example:
  python gemini_pack.py project/PROMPTS.md --world <WORLD_DIR> --frames project/frames --out project/gemini_pack.zip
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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("prompts", help="PROMPTS.md after refs_prompts.py")
    ap.add_argument("--world", required=True, help="world.json or its folder (the locked world)")
    ap.add_argument("--frames", help="frames folder: existing images (01a, previous drawings) are packed too")
    ap.add_argument("--out", default="gemini_pack.zip", help="output zip")
    ap.add_argument("--only", help="comma-separated image ids to pack (e.g. 01a or 02a,03a)")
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
    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / out.stem
        root.mkdir()
        order, missing_total = [], 0
        for n, (img, header, prompt) in enumerate(items, start=1):
            if only and img not in only:
                continue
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
