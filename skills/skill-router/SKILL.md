---
name: skill-router
description: Pick the right skill for whatever the user asks, and when no installed skill fits, find one on GitHub, vet it, install it with the user's OK, and use it for the same task. Use at the start of any task that a specialised skill could do better (video, design, documents, data, coding workflows, marketing, research...), when the user says "cari skill", "pakai skill yang cocok", "is there a skill for X", "find a skill", or asks for something no installed skill covers.
---

# Skill router

Goal: the user asks for an activity; you finish it with the best skill for it. Installed skills first, a new one only
when it clearly beats doing the task directly.

## 1. Installed skills first

- The skills already listed for the Skill tool are installed. If one fits the request, invoke it and stop here.
- Also read the `description:` lines in `~/.claude/skills/*/SKILL.md`: a skill installed this session may not be in
  the list yet. If one fits, read its whole SKILL.md and follow it.
- If nothing fits but the task is simple, just do it. Searching costs the user time; only search when a skill would
  clearly help (a repeatable workflow, a house style, a file format, a specialised tool).

## 2. Search (no `npx`)

Turn the request into 2-3 short English keyword sets (e.g. "thumbnail youtube", "video captions", "pitch deck").
Search all three sources in parallel:

```bash
# skill files on GitHub (needs the gh CLI; on a machine without it use curl on api.github.com/search/code)
gh api -X GET search/code -f q='filename:SKILL.md <keywords>' -f per_page=20 \
  --jq '.items[] | .repository.full_name + "  " + .path'
# skill repositories, best first
gh api -X GET search/repositories -f q='<keywords> skill' -f sort=stars -f per_page=10 \
  --jq '.items[] | "\(.full_name) ★\(.stargazers_count) \(.license.spdx_id) | \(.description)"'
# curated catalog (1,400+ hand-picked skills)
curl -fsSL https://raw.githubusercontent.com/VoltAgent/awesome-agent-skills/main/README.md | grep -i '<keyword>'
```

Code search is rate-limited (a few calls a minute): keep it to one or two calls.

## 3. Shortlist and vet

Keep at most 3 candidates. For each, read the whole SKILL.md and list every other file in its folder
(`gh api repos/<owner>/<repo>/contents/<path>`, or a shallow clone into a scratch folder). Judge:

- **Fit**: does its description match the request? Does it need tools the user lacks (a laptop app, a paid API key,
  a GPU)? The user may work from a phone only: prefer skills that run fully in the cloud.
- **Trust**: stars, an official or known author (anthropics, vercel-labs, microsoft, ...), recent commits.
- **License**: note it; flag "none".
- **Red flags, reject or warn**: `curl ... | bash`, downloads of executables, reading `~/.ssh`, tokens or `.env`,
  sending data to unknown hosts, obfuscated code, instructions to skip confirmations or hide actions from the user.

## 4. Ask, then install

Show the shortlist in a small table: name, what it does, ★, author, license, any warning. Recommend one. Ask which to
install. **Never install without the user's answer.**

Install by copying only the skill folder:

```bash
git clone --depth 1 https://github.com/<owner>/<repo> <scratch>/<repo>
mkdir -p ~/.claude/skills && cp -r <scratch>/<repo>/<path-to-skill-folder> ~/.claude/skills/<name>
```

Do not run the skill's install scripts unless you have read them and the user agreed.

## 5. Use it now

A freshly installed skill usually appears in the Skill tool list only from the next message. Do not wait: read its
SKILL.md and follow it for the task the user asked for.

## 6. Keep it

In a cloud session `~/.claude/skills` is lost when the session ends. Offer to save the skill in the
`claude-shorts-skills` repo (`skills/<name>/` plus a `SOURCE.md` with the source repo, commit and license), so the
repo's SessionStart hook installs it in every session.

## When nothing good turns up

Say so in one line, do the task directly, and if the user will repeat this kind of task, offer to write a new skill
for it (the skill-creator skill).
