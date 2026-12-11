# Presets

Both presets are original looks. Keep subject readability above style: the object being explained is always the
brightest, sharpest thing in frame.

## `preset_explorer_world`: stylized exploration and clean 3D explainer

**Suits:** mechanics, fluid flow, science, agribusiness, step-by-step systems (pumps, irrigation, engines, cells).

| Part | Value |
|---|---|
| Render | `MeshStandardMaterial`, roughness 0.45-0.7 (semi-matte to soft gloss), metalness 0-0.3; `toneMapping = ACESFilmic`, exposure 1.0 |
| Palette | sky `#BFE3F2` -> horizon `#F4E9D8`; ground `#8DBF7A` / lab floor `#E9EEF2`; subject accents `#2F80ED` (water, flow), `#F2994A` (moving parts), `#27AE60` (good / result) |
| Light | hemisphere (sky `#DDEFFF`, ground `#B9A98F`, 0.7) + key directional (warm `#FFF3E0`, 2.2, from upper left, soft shadows 2048) + rim directional (cool `#CFE8FF`, 1.2, from behind the subject) |
| Depth | `Fog` `#E7F0F4` from 25 to 90 units; distant hills as 3-4 low-poly layers getting paler; nothing detailed behind labels |
| Set | open meadow with a few low-poly trees, or a clean lab plinth with a soft gradient backdrop; subject on a round plinth at the origin |
| Camera | slow orbit (<= 25 deg per beat), dolly-in to the part in focus, gentle pan along a flow; cubic ease-in-out or spring (damping 18, mass 1); fov 35-45 |
| Effects | flow arrows and tubes with a moving dash (UV offset from frame), translucent cutaway (opacity 0.25) to show insides, step numbers in the overlay |
| Labels | white plate `rgba(255,255,255,0.88)`, radius 18 px, text `#1B2733`, 44-56 px, one accent dot in the part's color |

## `preset_shinobi_world`: original anime cel-shaded, dynamic energy explainer

**Suits:** fast hooks, forces and energy, torque, momentum, extreme comparisons, technical topics with an anime mood.

| Part | Value |
|---|---|
| Render | `MeshToonMaterial` with a 3-step gradient map (`NearestFilter`), plus an inverted-hull outline (back faces, scale 1.03, `#1A1A24`); no tone mapping blur, crisp edges |
| Palette | dawn sky `#FFD7A8` -> `#8EC5FF`; wood `#8B5A3C`, roof tiles `#3C4E6B`, stone `#B8B2A7`; energy `#5FF2FF` (cyan) and `#FF8A3D` (orange) for opposite forces |
| Light | strong key directional (`#FFF1DC`, 2.6) for hard 2-3 tone shading, low ambient (0.45), back rim (`#9FD8FF`, 1.5) for a bright edge |
| Depth | open training ground (packed earth, wooden posts, a stone path), a wooden/stone gate with curved roof framing the subject, rolling hill and cloud silhouettes in 2-3 flat layers; fog `#F6E3CF` 30-120 |
| Set rule | the gate and roofs frame the top of the shot; the middle third (y 270-1250 behind labels) stays calm: sky or ground |
| Camera | hook: fast dolly-in over 12-18 frames with ease-out (`Easing.out(Easing.cubic)`), settling to a hold; low hero angles (camera 0.6-1.2 units high), fov 30-40 for impact, wider for comparisons |
| Effects | directed energy: swirl rings around a rotation axis, force vectors as glowing arrows that grow with the value, pressure waves as expanding rings; speed lines in the overlay at the hook only; micro-shake at the peak (<= 6 px, 8-frame decay) |
| Labels | dark plate `rgba(20,22,34,0.82)`, 2 px accent border in the force color, white text 44-56 px, a short slash accent |

## Choosing

- Calm "how it works" -> explorer. "Why X beats Y", forces, a dramatic hook -> shinobi.
- If unsure, ask the user once, then keep the same preset for the whole reel.

## Example beat plans

**Explorer: how a water pump works (~30 s)** 1 hook: dry field, then water arcs out of a pipe (dolly-in). 2 handle
or motor: highlight, orbit. 3 cutaway: piston goes up, low pressure, check valve opens (flow arrows). 4 piston goes
down, inlet valve closes, water pushed up (arrows reverse color). 5 payoff: water reaches the field, label "pressure
difference moves water".

**Shinobi: why a longer wrench turns a bolt more easily (~30 s)** 1 hook: fast dolly-in on a stuck bolt on a
training post, a short wrench strains (shake). 2 force arrow at the handle end. 3 torque = force x distance: distance
line grows, swirl ring around the bolt grows. 4 long wrench, same force arrow, bigger swirl, the bolt turns (peak,
micro-shake). 5 payoff label "longer lever, more torque".
