---
name: copy-edit-style
description: Make anime cooking Reels from ONE image with a saved, locked template ("masak anime 30 detik", 26 shots, cut times, jump cuts, shot-size ladder, locked camera, foley only): the user gives the finished dish, the cook is always their saved character, Claude writes ONE Gemini message for every image, takes the images back unnamed, names and checks them, then animates and assembles the MP4 with anime-cel-motion and video-maker. Also copies the edit of a NEW reference cut by cut (cut_map.py) onto the user's own content and character, never its story. Use when the user sends one food image for a video, says "project baru", "buat video dari gambar ini", "pakai template", "tiru gaya edit", "tiru cut to cut", "transisinya sama", "pakai karakter saya". Not for: a story breakdown only (video-maker mode A), or joining finished images (anime-smooth-video).
---

# Copy edit style (cut to cut, own content, own character)

The user wants the **feel** of a reference video: where it cuts, how it moves, how long it holds. The content
(dish, topic, story, characters) is theirs. The user makes images in Gemini; **Claude does everything else.**

## Working with the user (most important)
- Do not hand the user procedure. No file names to type, no order to keep, no tables of attach rules.
- Give them **one message** to paste into Gemini (`batch_prompt.py`) and the word to type when it stops.
- They send images **unnamed, in any order, in batches**. Claude recognises each one by content, names it
  (`frames/<id><letter>.<ext>`), checks it, and says only what is wrong, with one ready-to-paste fix prompt.
- Decide defaults yourself and say them in one line (setting, length, where the character appears). Ask only
  what changes the result and cannot be guessed, one question at a time.
- Reply in the user's language, short.

## 0. New project from ONE image (default: the saved template)
No reference needed: the concept, style and edit are saved in `references/template-masak-anime-30s.md` and
`templates/masak-anime-30s.shotsheet.json` (cut times, angles, moves, transitions; worked example: chicken
noodles in a warung).
1. Read the image: dish, visible ingredients, serving bowl/plate, table and place, light, palette. Copy it to
   `<project>/frames/24a.<ext>` (the hero hold). The cook is ALWAYS the user's fixed character, already
   described in the template's `the cook` line (see the template doc): keep it word for word. Its reference image ships
   with the skill: copy `references/character.jpg` to `<project>/ref/character.jpg` (never ask for it again). Another character only if the user asks.
2. Copy the template sheet to `<project>/shotsheet.json`. Keep every `id`, `dur`, `angle`, `motion`,
   `transition`; rewrite `keyframes`, `hands`, `continuity`, `style.light`/`palette`, `promise`, `payoff` with this
   dish's real steps, one per role in the template table. Set every prop and the place from the image, so the
   last shot does not jump to another place. Check with `build_prompts.py --check-only`.
3. `batch_prompt.py` → send the user `PROMPT-BATCH.md` with one line: attach the image(s), paste, type `lanjut`.
4. Then steps 5-6 below. Sections 1-4 are only for a NEW reference style (then save it as a new template).

## 1. Measure the reference
```
python ~/.claude/skills/video-maker/scripts/reverse_short.py <URL or file> --no-whisper --out <study>
python ~/.claude/skills/copy-edit-style/scripts/cut_map.py <study>/source.mp4 --out <study>/cutmap
```
`cut_map.py` measures change between frames that really change (anime held on twos would otherwise look like
spikes) and lists **hard cuts**, **jump cuts** (same framing, time skipped) and **motion runs** (a camera move,
a fast hand, a morph), with a strip image per motion run. Look at `timeline.jpg` and every `motion_*.jpg` and name
each run: pan, push, crane to top-down, morph, object carried out of frame. Tune with `--hard` / `--jump` if a
known cut is missing. Keep the study folder outside the repo (video-maker's rules for other people's work apply).

## 2. Edit card (`<project>/EDIT-STYLE.md`, user's language)
Fill these, each with times from the cut map:
1. Transition types and how many: hard cuts, jump cuts, dissolves, whips, flashes (often: none but cuts).
2. Jump cuts: where, and what changes between them (ingredient added, step skipped).
3. Shot-size ladder per phase (wide place -> medium action -> macro texture) with the cut times.
4. Camera: locked or moving; every real move with its time and type.
5. Motion-carried transitions: an object leaves the frame and lands in a new place.
6. Rhythm: seconds per image in each phase; the longest shot and why; the ending hold.
7. Sound: voice / music / foley only; the loudest hits and what they sit on.
Then a table **reference cut -> new content -> shot id** for every cut.

## 3. Shot sheet with the same cuts
Copy the reference's cut times shot for shot (video-maker shot sheet + anime-cel-motion `cel` blocks):
- One shot per reference cut; a jump cut is its own shot with `"beat": "... (jump cut)"` and the same `angle`
  as the shot before (or `"same_as_prev": true`).
- Map transitions: hard cut -> `cut`; object carried out of frame -> `tilt_up`/`pan_*` + `whip`; a crane or
  orbit to a new angle -> `morph` + `pull_out`; locked camera -> `motion: "still"`/`push_in` and assemble with
  `--calm` (no punch-ins). Do not add flashes, zooms or whips the reference does not have.
- **The character:** describe them once in `continuity` from their image (hair, glasses, clothes, build), and put
  them where the reference shows a person or only hands: their hands everywhere (sleeves from their outfit), the
  face in 1-3 shots (a wide setting shot, and the ending). Save a clean still of the character as
  `ref/<name>.png` (a frame of their clip if they sent a video) and list it in `"refs"` with `"for"` set to the
  continuity name. If the reference ends on a still hold, end on the character's action instead (a bite, a wink):
  say this is the one change.
- An image the user already has (a finished dish, a location) goes in `frames/` under the shot it fits, and in
  `"refs"`; adapt the setting to it so the last shot does not jump to another place.
- Check: `python ~/.claude/skills/video-maker/scripts/build_prompts.py <project>/shotsheet.json --check-only`
  (set `targets` from the reference: shot count, length, longest shot).

## 4. One Gemini message
```
python ~/.claude/skills/copy-edit-style/scripts/batch_prompt.py <project>/shotsheet.json --frames <project>/frames
```
Writes `PROMPT-BATCH.md`: what to attach, the message (rules once, then one line per image), "type `lanjut`".
Ask for the first image (the style anchor) alone first only if no style reference exists yet; otherwise send
the whole message. When images are missing or rejected, rerun it: it lists only what is still needed.

## 5. Take the images in
For every image the user sends: match it to a list item by content (and the name Gemini wrote above it, if
any), copy it to `frames/<id><letter>.<ext>`, then check: same style and place as the anchor; same framing as
its pair for `b`/`c` drawings and jump cuts; correct hands and fingers; the character's face matches the ref;
no text; subject out of the bottom quarter. Report in one short list: accepted, and for each rejected one the
reason plus a fix prompt that attaches the image it must match.

## 6. Animate, assemble, finish
anime-cel-motion and video-maker as usual (`cel_render.py --regions`, `cel_render.py --strip`,
`assemble.py --calm` when the reference camera is locked, `finish.py`; for foley-only references use
`--no-music`). QA: run `cut_map.py` on the render and compare the cut times with
the reference card. Send the MP4 and the timeline.

## Files
- `references/character.jpg`: the user's fixed cook (reference for Gemini).
- `references/template-masak-anime-30s.md`: the saved concept, edit rules and the role of each of the 26 shots.
- `templates/masak-anime-30s.shotsheet.json`: the template sheet (worked example), cel effects included.
- `scripts/cut_map.py`: hard cuts, jump cuts, motion runs + strips, per shot (`cut_map.md`, `cut_map.json`).
- `scripts/batch_prompt.py`: shot sheet -> one Gemini message for every image still missing.
