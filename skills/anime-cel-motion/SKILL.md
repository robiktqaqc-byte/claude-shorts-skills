---
name: anime-cel-motion
description: Animate Gemini or Google Flow still images into anime-quality motion WITHOUT any AI video generator, the way an anime compositing desk works - optical-flow in-betweens between key drawings (a knife travelling, a hand closing), a "cook" change that spreads from one drawing to the next (browning, charring, sauce spreading), cut-out cel layers drawn on flat green and moved along eased paths with smear and contact shadow, and procedural effects (toon fire with firelight, flowing water with glints, ripples, steam, smoke, embers, oil sizzle, drips, splashes, heat haze, gloss shimmer, sparkles, speed lines, impact frames), animated on twos like hand-drawn anime. Renders one clip per shot that video-maker's assemble.py picks up for camera, transitions, sound and music. Use when the user wants a video from images "tanpa AI video", "tanpa Veo/Kling", "gerak seperti anime", "api/air/uap bergerak", "gambar berurutan Gemini jadi animasi", or a mode-B video-maker short with real motion and no video credits. Not for: joining finished images with only camera moves (anime-smooth-video), or an AI clip from one image (flow-image-to-video).
---

# Anime cel motion (no AI video)

Real anime is not one moving picture: it is a painted **background**, **cels** (characters and props) on top,
a few **key drawings** with **in-betweens**, **effects** (fire, water, smoke) and a **camera**. This skill builds a
shot the same way from images only:

| Motion in the reference | How it is made here | Images needed |
|---|---|---|
| Hands doing a step (cut, squeeze, roll, open) | 2-4 key drawings of the same framing, `tween: "flow"` (optical-flow in-betweens) or `"hold"` (hard switches, flipbook) | 2-4 |
| Repeating action (grating, pounding, stirring) | 2-3 drawings, `"draw_fps": 6-8, "loop": true` | 2-3 |
| Raw -> cooked, colour change, sauce spreading, filling a tube | before + after drawing, `tween: "cook"` with `spread` and `region`: the after spreads with a ragged, glowing front | 2 |
| A prop moving across a still scene (machete swing, lid, a dropped ingredient) | background without the prop + the prop alone on flat green, a `layers` path with easing, smear and shadow | 2 |
| Fire, water, steam, smoke, embers, oil, drips, splashes, glints | `fx`, placed with a region or points | 0 |
| Energy on hits | `impact`, `speedlines`, plus `"motion": "shake"` in the shot sheet | 0 |

Camera moves, transitions, timing, sound and music stay in **video-maker** (`assemble.py`, `finish.py`).
This skill only makes the picture inside each shot move.

Setup: `pip install opencv-python-headless numpy pillow`, ffmpeg on PATH. Scripts are in
`~/.claude/skills/anime-cel-motion/scripts/` (`<C>` below); video-maker's are `<S>`.

## Workflow (inside video-maker mode B)
1. **Shot sheet.** Write it as in video-maker mode B, then give every shot a `cel` block (see
   `templates/lemang.shotsheet.json`: a complete 24-shot, ~25 s example that uses every technique, and
   `python <C>/cel_render.py --help` for every key). Choose per shot from the table above. Rules:
   - Every shot moves: at least one effect, a layer or 2+ drawings. A shot with none is a slideshow frame.
   - Drawings of one shot share the exact framing; only the moving part changes, by a small step.
   - A layer's prop is NOT in the background drawing; describe the background without it.
   - Green props (herbs, lime, bamboo, banana leaf) are drawn on magenta: `build_prompts.py` switches the
     background colour when the layer text names one. Keying handles either.
   - `on: 2` (default) = 15 new pictures a second, the anime look; `on: 1` for liquids that must be smooth;
     `on: 3` for a deliberate limited-animation feel.
2. **Prompts.** `python <S>/build_prompts.py <project>/shotsheet.json --frames <project>/frames` writes
   `PROMPTS.md` with the key drawings, the "after" drawings for cook shots (same image, only the food changed) and
   the layer prompts (prop alone on flat green). `references/gemini-sequences.md` explains how to keep a
   sequence consistent in Gemini or Flow; read it before the first image. Plan about 1.5-2 images per shot.
3. **Images.** The user makes them in Gemini or Flow (image models only) and saves them under `frames/` with the
   names in `PROMPTS.md`. Check the style anchor first, then each shot's drawings side by side: same framing,
   nothing drifting except the moving part. A drawing that moved the whole scene breaks the in-betweens: ask
   for that one again, attaching the previous drawing.
4. **Place the effects.** Look at each first drawing, set regions and points (fractions of the frame: fire on the
   flames, water on the stream, steam above the food), then check:
   `python <C>/cel_render.py <project>/shotsheet.json --regions` writes `cels/<id>_regions.jpg`.
5. **Render the shots.** `python <C>/cel_render.py <project>/shotsheet.json --strip` writes `cels/<id>.mp4` (at
   1.25x size, so the camera can still push in) and `cels/<id>_strip.jpg`. Look at the strips: in-betweens
   without tearing, fire on the fire, cook front moving the right way, layer landing where it should. Fix and
   rerender one shot with `--only 07`. About 5-10 s of render per second of video.
6. **Assemble, finish, QA** with video-maker as usual: `assemble.py` uses `cels/<id>.mp4` for every shot that
   has one (camera, punch-ins, whips, flashes on top), then `finish.py` for sound effects, the lo-fi track and the
   grade, then `reverse_short.py --no-whisper` on the result.

## Tools
- `<C>/cel_render.py shotsheet.json [--only ids] [--strip] [--regions]`: renders the cel shots.
- `<C>/fx.py --help`: the effect list with options.
- `<C>/tween.py a.png b.png [--mode flow|cook|dissolve] --out strip.jpg`: test in-betweens of two drawings
  before writing the shot (bad flow = the drawings differ too much: ask for an in-between drawing).
- `<C>/cel_key.py image.png --preview`: cut a prop out of its green/magenta background and check the edge.

## What it cannot do (say so up front)
- Complex hand-object contact in one continuous move (fingers stuffing a tube) will not look like a video
  model. Show it as 2-4 key drawings on twos, cut on the action: that is how TV anime does it.
- In-betweens only work for small changes. If an object moves more than about a fifth of the frame, use a layer or
  an extra key drawing.
- Effects follow fixed regions. If the camera inside a drawing changes, the region is wrong: keep drawings of a
  shot on one framing and let assemble.py move the camera.

## Rules
- Generated images and clips stay in the user's project folder, never in this repo.
- Looks are named by description (`clean anime cel`, `anime-watercolor`), never by a studio or show.
