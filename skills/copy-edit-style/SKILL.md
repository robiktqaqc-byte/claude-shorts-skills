---
name: copy-edit-style
description: Make anime cooking Reels from ONE image with a saved, locked template ("masak anime 30 detik", 26 shots, cut times, jump cuts, shot-size ladder, locked camera, foley only): the user gives the finished dish, the cook is always their saved character, Claude writes ONE Gemini message for every image, takes the images back unnamed, names and checks them, then always animates at 60 fps (anime-cel-motion), adds cooking foley, edits in Remotion (engines/anime-edit) and exports an After Effects comp. Also copies the edit of a NEW reference cut by cut (cut_map.py) onto the user's own content and character, never its story. Use when the user sends one food image for a video, says "project baru", "buat video dari gambar ini", "pakai template", "tiru gaya edit", "tiru cut to cut", "transisinya sama", "pakai karakter saya". Not for: a story breakdown only (video-maker mode A), or joining finished images (anime-smooth-video).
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
   `transition`, `watermark`, `hook`; rewrite `keyframes`, `hands`, `continuity`, `style.light`/`palette`, `promise`, `payoff` with this
   dish's real steps, one per role in the template table. Set every prop and the place from the image, so the
   last shot does not jump to another place. Check with `build_prompts.py --check-only`.
3. `batch_prompt.py` → send the user `PROMPT-BATCH.md` with one line: attach the image(s), paste, type `lanjut`.
4. Then steps 5-6 below (6 is required in full: smooth motion, SFX, Remotion, After Effects). Sections 1-4 are only for a NEW reference style (then save it as a new template).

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

## 6. Animate, assemble, finish (all four are required)
Every video gets **smooth motion, cooking SFX, a Remotion edit and an After Effects comp**. Never skip one.
1. **Smooth motion.** Sheet `fps` 60, every `cel` block `"on": 1` (in-betweens at 60 fps; `hold` loops stay for
   chopping and stirring). Place the effects on the real drawings first:
   `python ~/.claude/skills/anime-cel-motion/scripts/cel_render.py <project>/shotsheet.json --regions`, look at
   every `cels/<id>_regions.jpg` and move each region onto the thing it belongs to (fire on the coals, never on the
   stove body or the floor; steam above the food, never over a face). Then render and check the strips:
   `cel_render.py <project>/shotsheet.json --strip`.
2. **One command for the rest:**
   ```
   python ~/.claude/skills/copy-edit-style/scripts/render.py <project>/shotsheet.json
   ```
   - `foley.py`: cooking sounds per shot (water, scrub, cloth, chop, drop, pour, stir, sprinkle, match, ignite,
     sizzle, boil, steam, clink, set, slurp, bite, wink; a shot's `"sfx"` list overrides the guess from its words),
     a room bed with far birds, fire crackle from the first flame to the plating, whooshes on whips; -14 LUFS;
     stems `audio/sfx.wav`, `audio/bed.wav`, `audio/mix.wav`.
   - Remotion (`engines/anime-edit`, `$ANIME_EDIT_DIR`): the edit at 60 fps from `edit.json`: cuts on the sheet's
     times, one eased camera curve for every move (no linear moves), motion-blurred whips, 0.25 s dissolves on
     `morph`, a 0.5 s flash of the finished dish before shot 1 (sheet `"hook"`, taken out of shot 1: the
     Reels hook), whips as one strip across the cut (the shots overlap, never a black gap), warm grade, vignette, the account watermark (sheet `"watermark"`, top left, clear of the Reels
     buttons and captions), the mix -> `out/<project>.mp4`.
   - `ae_export.py`: `out/<project>_ae.jsx` rebuilds the same comp in After Effects (layers, baked camera keys,
     fades, whips with motion blur, grade, vignette, watermark text layer, markers, audio with stems).
   `--placeholders` renders a timing test before the images exist.
3. **QA:** `cut_map.py out/<project>.mp4` and compare the cut times with the template; look at frames at every
   whip and dissolve (no black or empty frame anywhere). Send the light copy `out/<project>_fb.mp4` (written by `render.py`: same size, fps and sound, ~15 MB instead of ~40 MB; Facebook re-encodes uploads anyway) and keep the full MP4 as the master; send the `.jsx` with `frames/`, `cels/` and `audio/` zipped for After Effects.

## Files
- `references/character.jpg`: the user's fixed cook (reference for Gemini).
- `references/template-masak-anime-30s.md`: the saved concept, edit rules and the role of each of the 26 shots.
- `templates/masak-anime-30s.shotsheet.json`: the template sheet (worked example), cel effects included.
- `scripts/cut_map.py`: hard cuts, jump cuts, motion runs + strips, per shot (`cut_map.md`, `cut_map.json`).
- `scripts/batch_prompt.py`: shot sheet -> one Gemini message for every image still missing.
- `scripts/render.py`: shot sheet + images -> foley + Remotion MP4 (60 fps) + After Effects script, one command.
- `scripts/foley.py`: synthesised cooking foley and room bed per shot, stems + -14 LUFS mix.
- `scripts/ae_export.py`: edit.json -> After Effects `.jsx` with the same edit.
- `engines/anime-edit/` (repo root): the Remotion project render.py drives.
