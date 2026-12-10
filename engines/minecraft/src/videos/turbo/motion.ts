// Frame -> state for the 3D model: pose per scene, rotor angle, heat, flows. All deterministic.
import { Easing, interpolate } from "remotion";
import { DURATION_S, FPS, H, W, type VoMeta } from "./theme";

export type Pose = { x: number; y: number; s: number; rx: number; ry: number; vis: number };

// world units at z = 0 with the camera at z = 10, fov 30: 1 unit = 358 px
const CAM_Z = 10;
const TAN = Math.tan((15 * Math.PI) / 180);
const PX = (H / 2) / (CAM_Z * TAN);
const px2w = (px: number, py: number) => ({ x: (px - W / 2) / PX, y: (H / 2 - py) / PX });

// pose = where a model point (fx, fy) lands on screen (px, py), at a scale and a turn
const pose = (px: number, py: number, fx: number, fy: number, s: number, rx: number, ry: number, vis = 1): Pose => {
  const w = px2w(px, py);
  return { x: w.x - fx * s, y: w.y - fy * s, s, rx, ry, vis };
};

// scene -> pose (focus points: whole turbo ~(0,-0.5), hot side (1.4,-0.3), cold side (-1.3,-0.9))
const POSES: Pose[] = [
  pose(540, 860, -0.05, -0.45, 0.37, 0.28, -0.5),
  pose(600, 700, 1.4, -0.35, 0.33, 0.22, -0.82),
  pose(620, 720, -1.2, -0.8, 0.3, 0.2, 0.62),
  pose(540, 1500, 0, -0.5, 0.2, 0.2, 0, 0),
  pose(860, 720, 0, -0.5, 0.16, 0.25, -0.55),
];
const CUTS = [0, 8, 22, 38, 50, 60];
const BLEND = 0.7; // s: pose blend after each cut

const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const ease = Easing.inOut(Easing.cubic);

export function poseAt(t: number): Pose {
  let i = CUTS.findIndex((c, k) => t >= c && t < CUTS[k + 1]);
  if (i < 0) i = 4;
  const cur = POSES[i];
  if (i === 0 || t - CUTS[i] >= BLEND) return cur;
  const prev = POSES[i - 1];
  const k = ease((t - CUTS[i]) / BLEND);
  return {
    x: lerp(prev.x, cur.x, k), y: lerp(prev.y, cur.y, k), s: lerp(prev.s, cur.s, k),
    rx: lerp(prev.rx, cur.rx, k), ry: lerp(prev.ry, cur.ry, k), vis: lerp(prev.vis, cur.vis, k),
  };
}

// model point -> screen px for a pose (Euler XYZ: v' = T + Rx(Ry(S v))), for 2D callouts
export function project(p: [number, number, number], q: Pose): { x: number; y: number } {
  let [x, y, z] = p.map((v) => v * q.s) as [number, number, number];
  const cy = Math.cos(q.ry), sy = Math.sin(q.ry);
  [x, z] = [x * cy + z * sy, -x * sy + z * cy];
  const cx = Math.cos(q.rx), sx = Math.sin(q.rx);
  [y, z] = [y * cx - z * sx, y * sx + z * cx];
  x += q.x;
  y += q.y;
  const d = CAM_Z - z;
  return { x: W / 2 + (x / d / TAN) * (H / 2), y: H / 2 - (y / d / TAN) * (H / 2) };
}

// rotor speed in revolutions/s (on screen, not real rpm): spool up, cruise, cool down at the end
function revPerSec(t: number): number {
  return interpolate(t, [0, 0.4, 3, 8, 9, 22, 23, 38, 50, 54, 58.5, 60], [0.2, 0.2, 2.2, 2.2, 1.3, 1.3, 1.3, 1.3, 1.9, 1.2, 0.25, 0.2], {
    extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.inOut(Easing.quad),
  });
}
const ANGLES: number[] = (() => {
  const n = DURATION_S * FPS + 1;
  const a = new Array<number>(n);
  a[0] = 0;
  for (let f = 1; f < n; f++) a[f] = a[f - 1] + (2 * Math.PI * revPerSec((f - 0.5) / FPS)) / FPS;
  return a;
})();
export const rotorAngle = (frame: number) => ANGLES[Math.max(0, Math.min(ANGLES.length - 1, frame))];

const ramp = (t: number, ts: number[], vs: number[]) => interpolate(t, ts, vs, { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

export const heatAt = (t: number, coolStart: number) => ramp(t, [0, 2, 8, 9.5, 22, 23, 38, 50, coolStart, coolStart + 2.5], [0.3, 0.65, 0.65, 1, 1, 0.35, 0.35, 0.6, 0.6, 0.05]);
export const hotFlowAt = (t: number) => ramp(t, [0, 1, 8, 9, 22, 23, 38, 39, 50, 51], [0, 0.7, 0.7, 1, 1, 0.25, 0.25, 0, 0, 0]);
export const coldFlowAt = (t: number) => ramp(t, [0, 1, 8, 9, 22, 23, 38, 39], [0, 0.7, 0.7, 0.2, 0.2, 1, 1, 0]);
export const boostAt = (t: number) => (t >= 22 && t < 38 ? 0.5 + 0.5 * Math.sin((2 * Math.PI * (t - 22)) / 1.25) : 0.15);

// vo_sync: when the voiceover says a word in scene s (absolute seconds), else a fallback
export function wordTime(vo: VoMeta | null, s: number, match: RegExp, fallback: number): number {
  const sc = vo?.scenes.find((x) => x.s === s);
  const w = sc?.words.find((x) => match.test(x.text));
  return sc && w ? sc.start + w.start : fallback;
}
