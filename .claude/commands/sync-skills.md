---
description: Copy updated skills from ~/.claude/skills into skills/ and keep the repo-side patches
argument-hint: "[skill name, or empty for all]"
---

Sync these skills from `~/.claude/skills/` into `skills/`: $ARGUMENTS (empty means captions, cartoon-3d-short and edu-reels-3d).

1. For each skill, list what changed: `diff -rq ~/.claude/skills/<name> skills/<name> -x __pycache__ -x node_modules`.
2. Show me the list grouped as new, changed and removed files, and wait for my OK before copying.
3. Copy, but **never** bring over:
   - `gold/` folders, `references/frames/`, or any reference frame, footage, music or game texture
   - `.env`, keys, `__pycache__`, renders (`*.mp4`, `*.wav`)
4. Reapply the repo-side patches to every copied file:
   - personal paths (`C:\Users\...`, `E:\...`, the asset library folder) become `<ASSETS_DIR>` or a README *Settings* env var
   - the style card name `ricks` becomes `ink-painted` (file names and text)
   - keep the Linux/macOS Chrome path fallbacks, argparse `--help`, and `encoding="utf-8"` that the repo copy already has. When a file differs only by these, keep the repo version.
5. If a skill's README changed, check whether `README.md` / `README.id.md` at the root need the same change.
6. Run `/check`, then `git grep -n -i -w ricks -- skills` (must be empty).
7. Propose a commit: subject `Sync skills: <what changed>`, with a body listing per skill what changed and which repo-side patches were kept.
