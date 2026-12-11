---
name: video-maker
description: Video-making tool for vertical shorts in three modes. (A) Break down a reference video from a link (YouTube Shorts, TikTok, Facebook/Instagram Reels) or a file - measures cuts, pace, words per second and the first 3 seconds, makes stills and a 0.5 s timeline, then writes a beat map, hook and retention analysis, a reusable formula card and new variants. (B) Make a new video from a formula - a shot sheet checked against the formula, copy-paste Gemini image prompts per keyframe with a style anchor, and a script that animates the stills into a 1080x1920 MP4 with zooms, pans, chop shakes and morph dissolves (no AI video generator). (C) Photo sequence - plan ~30 images that are one continuous scene, write a Gemini prompt per image (each an edit of the previous one, matched to an example image from Google Flow), then morph them with optical flow into a smooth ~15 s vertical MP4. Use when the user gives a video link to analyse, "bedah", "reverse engineer", "pelajari", "tiru formula", or asks to make a video, Reel or Short from a reference or formula, "buat video", "prompt Gemini per shot", "video masak anime", "montase proses anime", "30 foto Gemini jadi video", "foto berurutan", "transisi halus", "photo sequence".
---

# Video maker

One tool, three modes:

```
reference video --(A: break down)--> formula card --(B: make)--> shot sheet -> Gemini images -> MP4
example image (Flow) --(C: sequence)--> 30-frame plan -> 30 Gemini images -> smooth morph MP4
```

Split of work in mode B: **Gemini makes the images and the motion, Claude plans, checks and edits.** Claude has no
video model, so it cannot invent motion; get the most from the user's subscriptions instead:
- **Motion clips (best):** Google Flow (Veo) or the Gemini app, included in a Google AI Pro plan (Flow: a monthly
  credit allowance; check the balance there). A shot with two keyframes uses *Frames to Video* (start + end frame),
  so the clip matches the stills exactly. `build_prompts.py --clips` writes `CLIPS.md`, most important shot first.
- **Flipbook shots (no video credits):** a few drawings of the same moment played like hand-drawn anime.
- **Stills only:** zoom, pan, dissolve, steam, sizzle and handheld drift. On their own they read as a slideshow, so
  use this only for the shots that get neither a clip nor a flipbook.
Sound, backing music and the final look come from `finish.py` (generated here, nothing to license).

Saved formulas (read the one that fits before mode B):
- `references/formula-anime-process-montage.md`: 10-15 s wordless anime-style process montage (materials, steps,
  one satisfying payoff), 13 shots. Built from two anime-style cooking Reels, with their comparison.

Setup: ffmpeg on PATH; `pip install yt-dlp faster-whisper pillow`. Scripts are in
`~/.claude/skills/video-maker/scripts/` (`<S>` below).

## Rules (other people's work, public repo)
- The study folder (`reverse/<slug>/`: downloaded video, stills, transcript) is for study only. Keep it outside
  this repo and never commit, upload or reuse its footage, frames, voice or music.
- In breakdowns, paraphrase lines. Quote at most one short line when the exact wording is the point (a hook).
- New videos keep the **structure** and change the **content**: new topic, words, characters and picture. Never the
  same story with names swapped, never the creator's characters, channel name or catchphrase.
- Creator claims (earnings, "the algorithm likes X") are their claims, not facts. Ignore course plugs.
- Name looks by description (`anime-watercolor`), never by a studio or a show. Keep real brands out unless the
  brand is the idea.
- Generated images and videos stay in the user's project folder, never in this repo.

## Mode A: break down a reference
1. **Measure.**
   ```
   python <S>/reverse_short.py <URL or file> --lang en
   ```
   `--lang id` for Indonesian, `--no-whisper` for videos without speech, `--out <folder>` for the study folder,
   `--scene 0.2` if it misses cuts or `0.4` if it finds too many. It writes `measure.md`, `meta.json`,
   `shots.json`, `words.json`, `frames/`, `contact_sheet.jpg` and `timeline.jpg`.
   If the download is blocked (site or network), ask the user for the file and pass its path.
2. **Look.** Read `measure.md` and `words.json`, look at `contact_sheet.jpg` and `timeline.jpg`, plus single
   frames for the hook and the ending. AI-made videos often morph from step to step, so a "shot" longer than 3 s is
   usually several steps: count beats from the timeline, not from `shots.json`. Check the audio too
   (`showspectrumpic`, loudness per 0.5 s): voice, music, or only foley; where it is loudest.
3. **Break down.** Copy `references/breakdown-template.md` to `<study folder>/BREAKDOWN.md` and fill every section.
   Every claim points at a time or a number; say when something is a guess.
4. **Formula card** (section 9): what must stay and what is free. Compare with the saved formulas: if it is the
   same formula, add only what is new. With two or more references of the same kind, compare them in a table and
   say what the stronger one does that the weaker one does not (a hypothesis, unless the accounts are comparable).
5. **Variants** (section 10): 3 new topics in the user's niche and language, each with a hook, a payoff and the
   mode-B formula or other skill that makes it. Section 11: fix at least one weak spot of the source.
6. **Report:** send `BREAKDOWN.md` with the contact sheet or timeline, plus the formula in one line, the 3 variants
   and which one to make first.
7. **Keep it (only if the user asks):** save or update `references/formula-<name>.md` in the user's language, the
   source described generically ("a viral anime-style cooking Reel, 10 s, ~1.3M views"). No frames.

## Mode B: make a video from a formula
1. **Topic.** Agree the topic, the **promise** (the satisfying thing planted mid-video) and the **payoff** (how it
   pays off in the last shot). No payoff, no video: suggest one.
2. **Shot sheet.** Copy `templates/shotsheet.example.json` to `<project>/shotsheet.json` and rewrite it:
   - 12-14 shots, 10 s (15 s: add steps, do not lengthen shots). Shot 1 = HOOK flat lay of the materials, not a
     character. Last shot = PAYOFF, the video ends on the action.
   - `keyframes`: one sentence per still. Two or three only where something changes inside the shot (egg raw then
     cooked, yolk whole then broken); these dissolve into each other.
   - `motion`: `push_in` default, `shake` for chopping/hitting, `pan_*`/`tilt_*` for pouring or tossing,
     `pull_out` for a reveal, `still` for a short insert.
   - `transition`: `cut` (with a small punch-in), `whip` (whip pan + motion blur), `zoom` (zoom-through),
     `flash` (white flash, good right before the PAYOFF) or `morph` (dissolve, only after 3 s). Mix them: a video
     with only cuts or only morphs feels flat.
   - `focus`: `[x, y]` (0-1) of what matters in the frame (the yolk, the knife); the dynamic camera pushes and
     crash-zooms toward it. Default `[0.5, 0.45]`.
   - The camera is dynamic by default (punch-ins on hits, rolls, pans, a crash zoom in the PAYOFF, directions that
     alternate shot to shot, also on clips). `assemble.py --calm` gives the old gentle zooms.
   - `continuity`: every object that comes back (wok, counter, hands, plate), described once, exactly. A line is
     added to a prompt when its name appears in that shot.
   - **Flipbook** (`"play": "flipbook"`) for every shot where something visibly moves. Each `keyframes` entry is one
     drawing, a small step after the previous one.
     - Repeated actions: 2-3 drawings with `"loop": true`, `"draw_fps": 6-8` (knife up/down, pestle, bubbling oil,
       a wobbling pour). Cheapest motion there is.
     - One-way actions: 4-6 drawings, `"draw_fps": 4-8`, the last one held (yolk breaking, rice turning brown).
     - At least the PAYOFF and the CORE shots. A whole 10 s video needs about 25-35 images.
3. **Check and prompts.**
   ```
   python <S>/build_prompts.py <project>/shotsheet.json --frames <project>/frames
   ```
   Fix every WARN or say why it stays. It writes `<project>/PROMPTS.md`; with `--frames`, images that already
   exist are marked "skip", so a revision only asks for the new drawings (rename reused images to their new letter
   first). If a new drawing must match an existing image of another letter, add that image to its "attach" line.
4. **Timing preview (optional, before spending Gemini runs).**
   ```
   python <S>/assemble.py <project>/shotsheet.json --placeholders --out <project>/out/timing.mp4
   ```
5. **Gemini (the user, or Claude if a Gemini image tool is available).** Follow `PROMPTS.md` in order:
   - Generate `01a` first: the **style anchor**. Send it to Claude to check before making the rest.
   - Attach the anchor to every later prompt, and for a `b`/`c` keyframe also the previous keyframe of that shot.
   - Save as `<project>/frames/<id><letter>.png` (jpg/webp fine; any size, it is cover-fitted). If the user sends
     the images unnamed, name them in `PROMPTS.md` order.
   - If the style drifts, start a new chat and attach the anchor again.
6. **Check the frames before animating:** same style as the anchor, same objects, no text or watermark, no broken
   hands, subject away from the bottom 25 % (Reels/Shorts UI). Ask for a regenerate of a bad frame by its file name.
7. **Clips (real motion).** `python <S>/build_prompts.py <project>/shotsheet.json --frames <project>/frames --clips`
   writes `CLIPS.md`: one video prompt per shot, PAYOFF and CORE first, then shots with a start and end frame, then
   hand actions. In Google Flow use *Frames to Video* for two-frame shots and *Image to Video* for the rest, portrait
   if offered, and save each clip as `<project>/frames/<id>.mp4`. Stop whenever the credits run out: shots without
   a clip fall back to stills or flipbooks. Clips are fitted at up to 3x speed (a start-to-end clip ends on its end
   frame); `clip_start` / `clip_speed` in the shot override it. After adding clips, rerun with `--frames` so done
   clips are marked "skip".
8. **Assemble** (about 4-5 s of render per second of video):
   ```
   python <S>/assemble.py <project>/shotsheet.json --out <project>/out/<slug>.mp4
   ```
9. **Finish: sound, backing track, look.**
   ```
   python <S>/finish.py <project>/out/<slug>.mp4 <project>/shotsheet.json --out <project>/out/<slug>_final.mp4
   ```
   Sound effects follow the shot sheet (whoosh on whip/zoom, shimmer on flash, sizzle, hits on `shake` shots,
   pour, rustle, egg crack, riser + chime on the PAYOFF), plus a relaxed lo-fi track (`--bpm`, `--seed`,
   `--music-db`; `--music <file>` for the user's own track) and a warm grade with soft glow, vignette and grain
   (`--no-grade` to skip). Loudness about -14 LUFS. Stems `sfx.wav`, `music.wav` and `mix.wav` are saved next to
   it for After Effects, Premiere or CapCut.
10. **QA with mode A** on our own render, and compare with the formula's target numbers:
   ```
   python <S>/reverse_short.py <project>/out/<slug>.mp4 --no-whisper --out <project>/qa
   ```
   Check `qa/timeline.jpg`: hook in the first frame, promise visible mid-video, last frame is the payoff. Send the
   user the MP4 and the timeline.

## Mode C: photo sequence (30 Gemini images, smooth morphs)
One continuous scene, ~30 images, each a small step after the previous one; `sequence.py` morphs each image into
the next with optical flow (shapes move, no double image) and a slow push-in over the whole video. No cuts.
Gemini makes all the images. The user's example image (usually made in Google Flow) only sets the look.

1. **Topic + example.** Agree the topic, the HOOK (frame 01 shows the subject) and the PAYOFF (last frame). Put the
   example image in `<project>/reference.png` and look at it: write its look, light and palette into `style`.
2. **Plan.** Copy `templates/sequence.example.json` to `<project>/sequence.json` and rewrite `frames`:
   - About 30 frames for 15 s (0.5 s each); 24-36 is fine. `"beat": "HOOK"` on 01, `"PAYOFF"` on the last.
   - **One small change per frame**, in time order. The camera, room and framing never change (`stage`); the
     subject moves, grows, fills, changes colour. A big jump (new angle, new room) breaks the morph: split it
     into 2-3 frames, or end the sequence there.
   - `continuity`: every object that stays, described once, exactly.
3. **Prompts.**
   ```
   python <S>/sequence_prompts.py <project>/sequence.json --frames <project>/frames
   ```
   Fix every WARN. It writes `SEQUENCE_PROMPTS.md`: frame 01 is made from the example; every later frame is an
   **edit** of the previous image with the example attached again, which keeps the 30 images one scene. A new
   Gemini chat every 8 images keeps the style from drifting.
4. **Gemini (the user).** Generate `01`, send it to Claude to check against the example, then the rest in order.
   Save as `<project>/frames/01.png` ... `30.png`. A bad image is regenerated before going on: later ones build on it.
5. **Check the jumps** (seconds, no render):
   ```
   python <S>/sequence.py <project>/frames --check-only
   ```
   It lists pairs that jump far more than the rest, and names the odd image out. Regenerate it as a step between its
   neighbours (attach both), or remove it.
6. **Render + finish** (about 4-5 s of render per second of video):
   ```
   python <S>/sequence.py <project>/frames --out <project>/out/seq.mp4 --sheet <project>/out/seq_sheet.json
   python <S>/finish.py <project>/out/seq.mp4 <project>/out/seq_sheet.json --out <project>/out/seq_final.mp4
   ```
   `--duration` (default 15), `--hold` (part of each image that stands still, default 0.3; lower = more fluid),
   `--loop` (last image morphs back into the first), `--drift 0` (no camera move), `--morph fade` (no OpenCV).
   `finish.py` adds the lo-fi track, a chime on the last image and the warm grade.
7. Send the user the MP4 and say which pairs, if any, still jump.

Setup for mode C: `pip install opencv-python-headless numpy pillow` (without OpenCV it falls back to dissolves).

## Files
- `scripts/reverse_short.py`: mode A measuring (download, cuts, words, stills, timeline, `measure.md`).
- `scripts/build_prompts.py`: shot sheet -> formula check + `PROMPTS.md`.
- `scripts/finish.py`: sound effects + lo-fi backing track + warm grade -> final MP4 and stems.
- `scripts/assemble.py`: clips and/or keyframes -> MP4 (`--placeholders` to test timing, `--audio` to add a track).
- `scripts/sequence_prompts.py`: mode C plan -> checks + `SEQUENCE_PROMPTS.md` (one Gemini prompt per image).
- `scripts/sequence.py`: mode C images -> jump check + smooth optical-flow morph MP4 (+ a sheet for `finish.py`).
- `references/breakdown-template.md`: the breakdown sections for mode A.
- `references/formula-*.md`: saved formulas.
- `templates/shotsheet.example.json`: a complete 13-shot example (village fried rice, runny-yolk payoff).
- `templates/sequence.example.json`: a complete 30-frame mode C plan (milk bread from flour to the first torn slice).
