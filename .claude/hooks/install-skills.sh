#!/bin/bash
# Cloud sessions only: copy this repo's skills into ~/.claude/skills so they are
# available without copying them by hand. On your own computer ~/.claude/skills
# is the master copy, so the hook leaves it alone there.
# The Minecraft-style skills (minecraft-*) are left out: the owner does not use them.
set -euo pipefail

if [ "${CLAUDE_CODE_REMOTE:-}" != "true" ]; then
  exit 0
fi

cd "${CLAUDE_PROJECT_DIR:-.}"
mkdir -p "$HOME/.claude/skills"
for d in skills/*/; do
  name=$(basename "$d")
  case "$name" in minecraft-*) continue ;; esac
  cp -r "$d" "$HOME/.claude/skills/"
done
