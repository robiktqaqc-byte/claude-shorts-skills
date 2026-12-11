---
name: anime-process-montage
description: Make a 10-15 s wordless vertical short in a hand-painted anime look that shows a process step by step (cooking, crafts, building, gardening...) ending on one satisfying payoff - writes a 13-shot sheet checked against the formula, turns it into copy-paste Gemini image prompts (one per keyframe, with a style anchor for consistency), then animates the stills into a 1080x1920 MP4 with zooms, pans, chop shakes and morph dissolves (no AI video generator). Use when the user asks for an anime cooking/process Reel or Short, "montase proses anime", "video masak anime", "prompt Gemini per shot", or wants to make content from the anime process montage formula.
---

# Anime process montage

Formula and its lessons: `~/.claude/skills/reverse-short/references/formula-anime-process-montage.md`. Read it
first. This skill is the production side of that formula.

Split of work: **Gemini makes the images, Claude makes the video.** Each shot is 1-3 still keyframes; the motion
comes from `scripts/assemble.py`. Sound and music: not in scope yet (`--audio` can mux a finished track).

## Steps
1. **Topic.** Agree the topic, the **promise** (the satisfying thing planted mid-video) and the **payoff** (how it
   pays off in the last shot). No payoff, no video: suggest one.
2. **Shot sheet.** Copy `templates/shotsheet.example.json` to `<project>/shotsheet.json` and rewrite it:
   - 12-14 shots, 10 s (15 s: add steps, do not lengthen shots). Shot 1 = HOOK flat lay of the materials, not a
     character. Last shot = PAYOFF, the video ends on the action.
   - `keyframes`: one sentence per still. Two or three only where something changes inside the shot (egg raw then
     cooked, yolk whole then broken); these dissolve into each other.
   - `motion`: `push_in` default, `shake` for chopping/hitting, `pan_*`/`tilt_*` for pouring or tossing, `pull_out`
     for a reveal, `still` for a short insert.
   - `transition`: `cut` everywhere in the first 3 s; `morph` is allowed after that, mostly around CORE shots.
   - `continuity`: every object that comes back (wok, counter, hands, plate), described once, exactly. A line is
     added to a prompt when its name appears in that shot.
   - Keep real brands out unless the brand is the idea.
3. **Check and prompts.**
   ```
   python ~/.claude/skills/anime-process-montage/scripts/build_prompts.py <project>/shotsheet.json
   ```
   Fix every WARN or say why it stays. It writes `<project>/PROMPTS.md`.
4. **Timing preview (optional, before spending Gemini runs).**
   ```
   python ~/.claude/skills/anime-process-montage/scripts/assemble.py <project>/shotsheet.json --placeholders --out <project>/out/timing.mp4
   ```
5. **Gemini (the user, or Claude if a Gemini image tool is available).** Follow `PROMPTS.md` in order:
   - Generate `01a` first: this is the **style anchor**. Regenerate until it is right; everything copies it.
   - Attach the anchor to every later prompt, and for a `b`/`c` keyframe also the previous keyframe of that shot.
   - Save each image as `<project>/frames/<id><letter>.png` (jpg/webp also fine; any size, it is cover-fitted).
   - If the style drifts, start a new chat and attach the anchor again.
6. **Look at the frames before animating.** Make a quick grid (or open them) and check: same style as the anchor,
   same objects, no text or watermark, no broken hands, subject away from the bottom 25 % (Reels/Shorts UI).
   Ask for a regenerate of any bad frame by its file name and prompt.
7. **Animate.**
   ```
   python ~/.claude/skills/anime-process-montage/scripts/assemble.py <project>/shotsheet.json --out <project>/out/<slug>.mp4
   ```
   About 4-5 s of render per second of video.
8. **QA with reverse-short.**
   ```
   python ~/.claude/skills/reverse-short/scripts/reverse_short.py <project>/out/<slug>.mp4 --no-whisper --out <project>/qa
   ```
   Look at `qa/timeline.jpg`: the hook in the first frame, the promise visible mid-video, the last frame is the
   payoff. Send the user the MP4 and the timeline.

## Rules
- The look is called `anime-watercolor` in files and docs; do not name a studio or a show.
- No text on screen by default. At most one short line on the first frame if the user asks for it.
- Generated images and videos stay in the user's project folder, never in this repo.

## Files
- `templates/shotsheet.example.json`: a complete 13-shot example (village fried rice, runny-yolk payoff).
- `scripts/build_prompts.py`: shot sheet -> formula check + `PROMPTS.md`.
- `scripts/assemble.py`: keyframes -> MP4 (`--placeholders` to test timing, `--audio` to add a track later).
