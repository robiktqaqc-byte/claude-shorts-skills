---
name: edu-reels-3d
description: Make 3D educational reels (1080x1920, 30 fps) in Remotion + three.js with two original style presets - preset_explorer_world (clean stylized 3D explainer, open landscape or lab, soft rim light) and preset_shinobi_world (original anime cel-shaded look, wooden/stone gates, curved roofs, training ground, energy and particle flows). Smooth frame-based camera, one visual focus per beat, labels kept inside the safe zone. Use when the user asks for an educational reel, a 3D explainer, "edu reels", "preset explorer", "preset shinobi", an anime-style science/physics explainer, or a mechanism shown step by step.
---

# 3D educational reels

One topic, one clear idea, 20-60 s, vertical. The user works from a phone only: everything (build, render, delivery)
runs in the cloud session, and the finished MP4 is sent to them.

**Originality (public channel):** the presets copy a mood, never a show. No character, name, symbol, outfit,
technique name, logo or world from any anime, cartoon or game. Characters, if any, are original. Never name a show in
files, prompts, titles or tags. Preset names stay neutral.

## Format

| Setting | Value |
|---|---|
| Size / fps | 1080 x 1920, 30 fps |
| Safe zone `[top, bottom, left, right]` | `[270, 670, 70, 70]` px: text and callouts only inside x 70-1010, y 270-1250 |
| Length | 20-60 s (render time in the cloud is about 1 min per 1 s of video) |
| Audio | VO first (ElevenLabs `creative_generate_speech` if no recording); the timeline follows the VO |

## Workflow

1. **Topic and preset.** Pick the preset the user named, or the one that fits (table in `references/PRESETS.md`).
   Write the one-sentence idea the viewer should leave with.
2. **Script and beats.** Hook (0-3 s), 3-6 explain beats, payoff. One visual focus per beat. Write `beats.json`:
   `[{ "id", "from", "to", "narration", "focus", "label", "camera" }]` with frames at 30 fps. Show it to the user
   before building.
3. **VO.** Generate or receive `vo.wav`; get word timings (`creative_transcribe_audio`) and snap beat edges to words.
4. **Build** the Remotion project from `references/BUILD.md`: one scene per preset, the subject as simple procedural
   meshes (pump, gears, lever, wrench...), no downloaded models unless their license allows reuse.
5. **Check stills** at each beat's middle frame (`npx remotion still ... --frame=N`): subject readable, label inside
   the safe zone, nothing crossing a label, focus obvious. Look at them yourself before rendering the whole reel.
6. **Render** (`references/BUILD.md`, cloud flags), then send the MP4 with SendUserFile. Offer to save the project.

## Smoothness rules (all presets)

- Every position, rotation, particle and camera value is a pure function of `useCurrentFrame()`. No `Math.random()`,
  no `Date`, no state carried between frames. Randomness comes from a seeded hash of (index, frame).
- Camera moves use cubic ease-in-out (`Easing.inOut(Easing.cubic)`) or Remotion `spring()` with damping >= 15; no cut
  inside a beat, no sudden jumps. Transitions between angles flow (blend two camera poses over 10-20 frames).
- One focus per beat: the part the narration names is highlighted (emissive lift or outline), others dim (opacity
  0.35) or the camera eases closer. Change focus only at beat edges.
- Background never crosses a label: labels are drawn in a 2D overlay on top of the 3D canvas, inside the safe zone,
  with a soft backing plate. Keep the busy part of the background out of y 270-1250 behind labels.
- Shake only in `preset_shinobi_world`, only at a peak, amplitude <= 6 px equivalent, decays within 8 frames,
  computed from the frame number.

## Files

- `references/PRESETS.md`: both presets as concrete values (palette, lights, materials, fog, set pieces, camera
  patterns, effects) and which topics suit each.
- `references/BUILD.md`: project setup with pinned versions, the shared helpers (easing, seeded noise, safe-zone
  label, toon material + outline, energy particles), the composition skeleton, and cloud render commands.
