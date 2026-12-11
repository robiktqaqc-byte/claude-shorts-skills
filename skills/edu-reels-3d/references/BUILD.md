# Build and render

## Project

Make the reel in its own folder in the scratchpad or `projects/<slug>/` (git-ignored output). Pin the same versions as
`engines/minecraft/package.json` in the claude-shorts-skills repo, which are known to render:

```bash
mkdir -p <proj>/src <proj>/public && cd <proj>
npm init -y >/dev/null
npm install --no-audit --no-fund remotion@4.0.540 @remotion/cli@4.0.540 @remotion/three@4.0.540 \
  @react-three/fiber@9.8.2 three@0.170.0 react@19.3.1 react-dom@19.3.1
npm install -D --no-audit --no-fund typescript @types/react @types/three@0.170.0
```

`remotion.config.ts`:

```ts
import { Config } from "@remotion/cli/config";
type GL = "swangle" | "angle" | "egl" | "swiftshader" | "vulkan" | "angle-egl";
Config.setChromiumOpenGlRenderer((process.env.REMOTION_GL as GL) || "angle");
```

`src/index.ts` registers `Root`; `Root.tsx` holds one `<Composition id="Reel" component={Reel} width={1080}
height={1920} fps={30} durationInFrames={...} />` per reel. `public/` holds `vo.wav` and `beats.json`.

## Shared helpers (`src/lib.ts`)

```ts
import { Easing, interpolate, spring } from "remotion";

export const W = 1080, H = 1920, FPS = 30;
export const SAFE = { top: 270, bottom: 670, left: 70, right: 70 };   // text box: x 70-1010, y 270-1250

/** 0..1 progress between two frames, cubic ease-in-out, clamped */
export const ease = (f: number, a: number, b: number, e = Easing.inOut(Easing.cubic)) =>
  interpolate(f, [a, b], [0, 1], { easing: e, extrapolateLeft: "clamp", extrapolateRight: "clamp" });

/** damped spring that starts at frame `at` */
export const settle = (f: number, at: number, damping = 18) =>
  spring({ frame: f - at, fps: FPS, config: { damping, mass: 1, stiffness: 120 } });

/** seeded 0..1 noise: same (i, f) always gives the same value */
export const hash = (i: number, f = 0) => {
  const s = Math.sin(i * 127.1 + f * 311.7) * 43758.5453;
  return s - Math.floor(s);
};

/** micro-shake (shinobi peaks only): <= amp px, decays over `len` frames from `at` */
export const shake = (f: number, at: number, amp = 6, len = 8) => {
  const t = f - at;
  if (t < 0 || t > len) return [0, 0];
  const k = amp * (1 - t / len);
  return [(hash(1, f) - 0.5) * 2 * k, (hash(2, f) - 0.5) * 2 * k];
};

/** blend two camera poses: [x,y,z, tx,ty,tz, fov] */
export const blendPose = (a: number[], b: number[], t: number) => a.map((v, i) => v + (b[i] - v) * t);
```

## Camera (inside `<ThreeCanvas>`)

```tsx
import { useThree } from "@react-three/fiber";
import { useCurrentFrame } from "remotion";
import * as THREE from "three";

export const Cam = ({ pose }: { pose: (f: number) => number[] }) => {
  const f = useCurrentFrame();
  const cam = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  const [x, y, z, tx, ty, tz, fov] = pose(f);
  cam.position.set(x, y, z);
  cam.fov = fov;
  cam.updateProjectionMatrix();
  cam.lookAt(tx, ty, tz);
  return null;
};
```

Write `pose(f)` per beat with `ease`/`settle`, and blend into the next beat's pose over its first 10-20 frames.

## Shinobi look: toon material + outline

```tsx
const steps = new Uint8Array([70, 160, 255]);                 // 3 tones
const grad = new THREE.DataTexture(steps, 3, 1, THREE.RedFormat);
grad.minFilter = grad.magFilter = THREE.NearestFilter;
grad.needsUpdate = true;

export const Toon = ({ geo, color, outline = "#1A1A24", ...p }: any) => (
  <group {...p}>
    <mesh geometry={geo}><meshToonMaterial color={color} gradientMap={grad} /></mesh>
    <mesh geometry={geo} scale={1.03}><meshBasicMaterial color={outline} side={THREE.BackSide} /></mesh>
  </group>
);
```

Explorer uses `meshStandardMaterial` (roughness 0.45-0.7) and `gl={{ toneMapping: THREE.ACESFilmicToneMapping }}`.

## Energy particles (deterministic)

```tsx
/** N points swirling around the y axis; radius and speed from the seed, position from the frame */
export const Swirl = ({ n = 80, r = 1.2, strength = 1, color = "#5FF2FF" }) => {
  const f = useCurrentFrame();
  const pos = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) {
    const a = hash(i) * Math.PI * 2 + f * 0.12 * strength * (0.7 + hash(i + 99) * 0.6);
    const rr = r * (0.8 + hash(i + 7) * 0.4);
    pos.set([Math.cos(a) * rr, (hash(i + 3) - 0.5) * 0.6, Math.sin(a) * rr], i * 3);
  }
  return (
    <points>
      <bufferGeometry><bufferAttribute attach="attributes-position" args={[pos, 3]} /></bufferGeometry>
      <pointsMaterial color={color} size={0.06} transparent opacity={0.9} depthWrite={false} />
    </points>
  );
};
```

## Labels in the safe zone (2D overlay)

```tsx
import { AbsoluteFill } from "remotion";

/** y is a fraction of the safe box (0 = top 270 px, 1 = bottom 1250 px) */
export const Label = ({ text, y = 0.1, dark = false, accent = "#2F80ED", show = 1 }: any) => (
  <AbsoluteFill style={{ pointerEvents: "none" }}>
    <div style={{
      position: "absolute", left: SAFE.left, right: SAFE.right,
      top: SAFE.top + y * (H - SAFE.top - SAFE.bottom), display: "flex", justifyContent: "center",
      opacity: show, transform: `translateY(${(1 - show) * 20}px)`,
    }}>
      <div style={{
        maxWidth: W - SAFE.left - SAFE.right, padding: "18px 28px", borderRadius: 18, fontSize: 50, fontWeight: 800,
        fontFamily: "Inter, Arial, sans-serif", textAlign: "center",
        background: dark ? "rgba(20,22,34,0.82)" : "rgba(255,255,255,0.88)", color: dark ? "#fff" : "#1B2733",
        border: dark ? `2px solid ${accent}` : "none",
      }}>{text}</div>
    </div>
  </AbsoluteFill>
);
```

Keep every label's box inside x 70-1010, y 270-1250. Fade labels in/out with `ease` over 8 frames.

## Composition skeleton

```tsx
import { ThreeCanvas } from "@remotion/three";
import { AbsoluteFill, Audio, staticFile, useCurrentFrame } from "remotion";

export const Reel = () => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{ background: "#BFE3F2" }}>
      <ThreeCanvas width={W} height={H} shadows>
        <Cam pose={pose} />
        {/* lights, fog, set, subject, effects per the preset */}
      </ThreeCanvas>
      {/* labels for the current beat */}
      <Audio src={staticFile("vo.wav")} />
    </AbsoluteFill>
  );
};
```

## Render in the cloud (no GPU)

```bash
CHROME=$(ls /opt/pw-browsers/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell 2>/dev/null | tail -1)
export REMOTION_GL=swangle
npx remotion still src/index.ts Reel out/check.png --frame=<N> ${CHROME:+--browser-executable=$CHROME}
npx remotion render src/index.ts Reel out/reel.mp4 ${CHROME:+--browser-executable=$CHROME}
```

On a machine with a GPU, leave `REMOTION_GL` unset (ANGLE, about 20x faster). Run long renders in the background and
send the MP4 when done. Credit any third-party asset in the upload description.
