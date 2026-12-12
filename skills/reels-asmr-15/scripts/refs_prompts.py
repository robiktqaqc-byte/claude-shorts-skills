#!/usr/bin/env python3
"""Add the world's reference images to a PROMPTS.md written by video-maker's build_prompts.py.

For every prompt that names the character or one of the sets (the "when" words of each entry in
world.json "refs"), the "attach" line gets that reference image and the prompt gets one line telling
Gemini to copy it. This keeps the same face, clothes, table and kitchen in every video.

Examples:
  python refs_prompts.py project/PROMPTS.md --world ../templates/world.json
  python refs_prompts.py project/PROMPTS.md --world my_world.json --out project/PROMPTS_refs.md
"""
import argparse
import json
import re
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("prompts", help="PROMPTS.md from build_prompts.py")
    ap.add_argument("--world", required=True, help="world.json with a 'refs' list")
    ap.add_argument("--out", help="output file (default: overwrite PROMPTS.md)")
    args = ap.parse_args()

    src = Path(args.prompts)
    refs = json.loads(Path(args.world).read_text(encoding="utf-8")).get("refs", [])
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
        header = line
        if hits:
            extra = ", ".join(f"`{r['file']}` ({r.get('label', 'reference')})" for r in hits)
            header = re.sub(r"(attach .*)$", lambda m: m.group(1) + ", " + extra, line) if "attach" in line \
                else line + " · attach " + extra
            for r in hits:
                if r.get("line"):
                    block.insert(len(block) - 1 if block else 0, r["line"])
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
