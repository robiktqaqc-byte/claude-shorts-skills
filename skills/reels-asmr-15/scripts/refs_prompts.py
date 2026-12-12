#!/usr/bin/env python3
"""Add the world's reference images to a PROMPTS.md written by video-maker's build_prompts.py.

For every prompt that names the character or one of the sets (the "when" words of each entry in
world.json "refs"), the "attach" line gets that reference image and the prompt gets one line telling
Gemini to copy it. This keeps the same face, clothes, table and kitchen in every video.

"always" entries ({"when": [...], "line": "..."}) add a line without an image, for things that must be in
every matching shot (e.g. the same drink on the table).

Locked world: --world can be a folder (e.g. a private repo holding world.json and refs/). A ref with
"required": true must exist, and a ref with "sha256" must be exactly that file; otherwise the script
stops and writes nothing, so a video cannot start with the wrong or a missing character sheet.
--lock writes the current files' sha256 into world.json (run it once after you approve the images).

Examples:
  python refs_prompts.py project/PROMPTS.md --world <WORLD_DIR>
  python refs_prompts.py --world <WORLD_DIR> --check          # only verify the locked references
  python refs_prompts.py --world <WORLD_DIR> --lock           # lock the references as they are now
  python refs_prompts.py project/PROMPTS.md --world ../templates/world.json   # public example, no lock
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_world(arg):
    p = Path(arg)
    wfile = p / "world.json" if p.is_dir() else p
    return wfile, json.loads(wfile.read_text(encoding="utf-8"))


def verify(wfile, world):
    """Return (usable refs, problems). A problem with a required or hashed ref is fatal."""
    base, ok, fatal, notes = wfile.parent, [], [], []
    for r in world.get("refs", []):
        f = base / r["file"]
        if not f.exists():
            (fatal if r.get("required") else notes).append(f"missing {r['file']} ({r.get('label', '')})")
            continue
        if r.get("sha256") and sha256(f) != r["sha256"]:
            fatal.append(f"{r['file']} is not the locked image (sha256 differs): restore it or run --lock after approving the new one")
            continue
        ok.append(r)
    return ok, fatal, notes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("prompts", nargs="?", help="PROMPTS.md from build_prompts.py")
    ap.add_argument("--world", required=True, help="world.json, or a folder that holds world.json and refs/")
    ap.add_argument("--out", help="output file (default: overwrite PROMPTS.md)")
    ap.add_argument("--check", action="store_true", help="only verify the locked references")
    ap.add_argument("--lock", action="store_true", help="write the sha256 of every existing ref into world.json")
    args = ap.parse_args()

    wfile, world = load_world(args.world)
    if args.lock:
        n = 0
        for r in world.get("refs", []):
            f = wfile.parent / r["file"]
            if f.exists():
                r["sha256"] = sha256(f)
                n += 1
        wfile.write_text(json.dumps(world, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"locked {n} reference image(s) in {wfile}")
        return

    refs, fatal, notes = verify(wfile, world)
    for m in notes:
        print(f"note: {m}, not attached")
    if fatal:
        for m in fatal:
            print(f"LOCKED: {m}", file=sys.stderr)
        sys.exit(1)
    if args.check:
        print(f"world OK: {len(refs)} reference image(s) verified")
        return
    if not args.prompts:
        ap.error("give PROMPTS.md (or use --check / --lock)")

    src = Path(args.prompts)
    lines = src.read_text(encoding="utf-8").splitlines()
    out, i, changed = [], 0, 0
    while i < len(lines):
        line = lines[i]
        if not line.startswith("**Save as"):
            out.append(line)
            i += 1
            continue
        # collect the header, the code block that follows and its prompt text
        j = i + 1
        while j < len(lines) and not lines[j].startswith("```"):
            j += 1
        k = j + 1
        while k < len(lines) and not lines[k].startswith("```"):
            k += 1
        block = lines[j + 1:k]
        keep = [b for b in block if b.startswith(("Scene:", "Hands:", "Keep these"))
                and not b.lower().startswith("hands: none")]
        scene = " ".join(b.split(":", 1)[1] for b in keep).lower()
        hits = [r for r in refs if any(re.search(r"\b" + re.escape(w.strip().lower()) + r"\b", scene)
                                       for w in r.get("when", []))]
        rules = [r for r in world.get("always", []) if any(
            re.search(r"\b" + re.escape(w.strip().lower()) + r"\b", scene) for w in r.get("when", []))]
        for r in rules:
            block.insert(len(block) - 1 if block else 0, r["line"])
        header = line
        if hits:
            extra = ", ".join(f"`{r['file']}` ({r.get('label', 'reference')})" for r in hits)
            header = re.sub(r"(attach .*)$", lambda m: m.group(1) + ", " + extra, line) if "attach" in line \
                else line + " · attach " + extra
            shows_man = any(b.startswith("Scene:") and re.search(r"\bthe (same )?man\b", b.lower()) for b in block)
            hands_only = not shows_man and any(b.startswith("Hands:") and "no face" in b for b in block)
            if shows_man:  # build_prompts.py writes "no face" on every Hands line; the character shot needs his face
                block = [b.replace("; no face, no body visible", "; his face and upper body are visible")
                         if b.startswith("Hands:") else b for b in block]
            for r in hits:
                text = r.get("hands_line") if hands_only and r.get("hands_line") else r.get("line")
                if text:
                    block.insert(len(block) - 1 if block else 0, text)
        if hits or rules:
            changed += 1
        out.append(header)
        out.extend(lines[i + 1:j + 1])
        out.extend(block)
        if k < len(lines):
            out.append(lines[k])
        i = k + 1

    dst = Path(args.out) if args.out else src
    dst.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"{changed} prompt(s) got reference images -> {dst}")


if __name__ == "__main__":
    main()
