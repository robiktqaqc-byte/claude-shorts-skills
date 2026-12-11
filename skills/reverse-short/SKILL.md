---
name: reverse-short
description: Reverse-engineer a short video (YouTube Shorts, TikTok, Reels, or a local file) to learn from it and remix it - measures cuts, pace, words per second and the first 3 seconds, pulls one still per shot, then writes a beat map, hook and retention analysis, a reusable formula card and new variants in the same structure for minecraft-shorts, cartoon-3d-short or minecraft-story. Use when the user gives a video link and asks to analyse, break down, study, copy the structure of, or "bedah", "reverse engineer", "pelajari", "tiru formula", "modifikasi" a short or a channel's hits.
---

# Reverse short (break down, learn, remix)

Goal: turn a video someone else made into **knowledge** (why it works) and a **formula** (the structure), then
make **new** videos from the formula. Never a copy of the video itself.

## Rules (public repo, other people's work)
- The work folder (`reverse/<slug>/`: video, stills, transcript) is for study only. Keep it outside this repo and
  never commit, upload or reuse its footage, frames, voice or music.
- In the breakdown, paraphrase lines. Quote at most one short line when the exact wording is the point (a hook).
- Variants keep the **structure** and change the **content**: new topic, new words, new characters, new picture.
  Never the same story with names swapped, never the creator's characters, channel name or catchphrase.
- Creator claims (earnings, "the algorithm likes X") are reported as their claims, not as facts. Ignore course plugs.

## Steps
1. **Measure.** Run the script (ffmpeg needed; `pip install yt-dlp faster-whisper pillow` for URLs, word timings
   and the contact sheet):
   ```
   python ~/.claude/skills/reverse-short/scripts/reverse_short.py <URL or file> --lang en
   ```
   Use `--lang id` for Indonesian, `--out <folder>` to choose the work folder, and `--scene 0.2` if it misses cuts
   (a fast edit) or `0.4` if it finds too many (camera moves). It writes `measure.md`, `meta.json`, `shots.json`,
   `words.json`, `frames/`, `contact_sheet.jpg` and `timeline.jpg` (one frame every 0.5 s).
   If a site blocks the download, ask the user for the file and pass its path.
2. **Look.** Read `measure.md` and `words.json`, then look at `contact_sheet.jpg` (and single frames for the
   hook and the ending). Check the cut count against `timeline.jpg`: a zoom or a flash can read as a cut, and
   AI-generated videos often morph from one step to the next, so a "shot" longer than 3 s is usually several
   steps. Count beats from the timeline, not from `shots.json`.
3. **Break down.** Copy `references/TEMPLATE.md` to `reverse/<slug>/BREAKDOWN.md` and fill every section:
   numbers, beat map with times, hook, retention devices, picture, sound, packaging, why it works.
   Every claim points at a time in the video or a number from `measure.md`. If something is a guess, say so.
4. **Formula card.** Section 9: what must stay (usually the hook type, the order of reveals and the ending) and what
   is free. Compare with the formulas already in the skills (`cartoon-3d-short/references/formula-*.md`,
   `minecraft-shorts/references/formula-*.md`): if it is the same formula, say which and add only what is new.
5. **Variants.** Section 10: 3 new topics in the user's niche and language, each with a new hook line and a beat
   list, and the skill that would make it. Section 11: fix at least one weak spot of the source.
6. **Report.** Send the user `BREAKDOWN.md` and the contact sheet, plus a short summary: the formula in one line,
   the 3 variants, and which one you would make first and why.
7. **Keep it (only if the user asks).** Save the formula as `references/formula-<name>.md` in the matching skill,
   in that file's language and format, with the source described generically ("a viral rail-history short,
   1:06, ~22M views"). No frames. A formula no other skill can make goes in this skill's own `references/`.

## Saved formulas
- `references/formula-anime-process-montage.md`: 10-15 s wordless anime-style process montage (materials, steps,
  satisfying payoff), 13 shots, with a shot sheet and per-shot prompts for an image/video generator.

## Several videos (a channel's hits)
Run step 1 for each, then make one table: duration, words/s, avg shot, hook type, ending type, views/subs.
The formula is what the top videos share and the weaker ones lack. Say how many videos it is based on.

## Model
The script does the measuring. Sonnet is enough for one breakdown; use Opus for a multi-video formula or when the
variants must fit an existing skill's story rules.
