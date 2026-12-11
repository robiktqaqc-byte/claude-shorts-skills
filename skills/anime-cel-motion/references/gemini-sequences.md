# Consistent image sequences in Gemini or Google Flow (images only)

The motion is only as good as the drawings line up. Every in-between, cook change and layer assumes that the
images of one shot share the exact framing. These habits get there with the fewest runs.

## 1. Style anchor first
- Make the first image of the video (the HOOK) and regenerate it until the look is right. That is `01a`.
- Attach it to every later prompt. If the style starts to drift (thicker lines, other colours, a 3D look), start
  a new chat and attach the anchor again.

## 2. One shot = one framing, small changes
- Make the shot's first drawing, then **edit it**: attach it and ask for the next one ("EXACTLY the attached
  image, ... only the knife is lower"). `PROMPTS.md` already words it this way. Do not generate the second drawing
  from text alone: it will be framed differently and the in-betweens tear.
- Change one thing per drawing, by a small step: the hand a few centimetres, the colour one stage further.
- In Gemini, editing in the same chat keeps the framing best. In Flow, use the previous image as the reference
  image (ingredients) for the next one.
- If one drawing moved the whole scene, do not fix it in the edit: regenerate that drawing from the previous one.

## 3. Cook shots: before and after
- The "after" image is the "before" image with only the food changed: colour, char marks, gloss, bubbles. Same
  outlines, same objects in the same places. Say what must not move.
- The cook region in the shot sheet is the area that changes (the bamboo, the squid), the `spread` is where heat
  comes from (`bottom` over a fire, `edges` on a grill, `center` for a sauce poured in the middle).

## 4. Layers: the prop alone on green
- The background drawing is made **without** the prop that moves.
- The prop is drawn alone, at the size and angle it has in the scene, on flat pure green (#00FF00), or magenta
  (#FF00FF) when the prop itself is green (herbs, lime, bamboo, banana leaf). No shadow on the ground: the render
  adds a contact shadow.
- Check the cut with `cel_key.py <file> --preview`. A green rim means the background was not flat: ask again with
  "flat solid background, no gradient, no texture".

## 5. Leave room for the effects and the UI
- Fire, steam and splashes are added later: draw a small real fire (the effect makes it grow and flicker) and
  leave clear space above food for steam.
- Keep the subject out of the bottom 25 % and the top 10 % of the frame (Reels/Shorts buttons and captions).

## 6. How many images
About 1.5-2 per shot: a 25 s video of 24 shots is about 40 images. Most are small edits of the previous image, so
they are quick. A shot that only has effects (fire, water, steam) needs one image.
