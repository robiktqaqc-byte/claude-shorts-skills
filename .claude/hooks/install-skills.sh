#!/bin/bash
# Cloud sessions only: copy this repo's skills into ~/.claude/skills so they are
# available without copying them by hand. On your own computer ~/.claude/skills
# is the master copy, so the hook leaves it alone there.
set -euo pipefail

if [ "${CLAUDE_CODE_REMOTE:-}" != "true" ]; then
  exit 0
fi

cd "${CLAUDE_PROJECT_DIR:-.}"
mkdir -p "$HOME/.claude/skills"
cp -r skills/* "$HOME/.claude/skills/"

# minecraft-story needs its sub-agents in ~/.claude/agents
node "$HOME/.claude/skills/minecraft-story/scripts/install.mjs" >/dev/null
