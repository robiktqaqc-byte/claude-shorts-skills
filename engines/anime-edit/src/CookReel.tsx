import React from 'react';
import {
  AbsoluteFill, Audio, Easing, Img, OffthreadVideo, Sequence, interpolate, staticFile, useCurrentFrame,
} from 'remotion';
import type {Camera, Edit, Shot} from './types';

// One smooth curve for every camera move: slow start, long settle (no linear robot moves).
const glide = Easing.bezier(0.33, 0, 0.2, 1);

const camera = (kind: Camera, p: number, focus: [number, number]) => {
  const e = glide(Math.min(1, Math.max(0, p)));
  const fx = (0.5 - focus[0]) * 100;
  const fy = (0.5 - focus[1]) * 100;
  switch (kind) {
    case 'push_in':
      return {s: 1.02 + 0.07 * e, x: fx * 0.07 * e, y: fy * 0.07 * e, r: 0};
    case 'pull_out':
      return {s: 1.12 - 0.1 * e, x: fx * 0.1 * (1 - e), y: fy * 0.1 * (1 - e), r: 0};
    case 'pan_left':
      return {s: 1.1, x: 3.5 - 7 * e, y: 0, r: 0};
    case 'pan_right':
      return {s: 1.1, x: -3.5 + 7 * e, y: 0, r: 0};
    case 'tilt_up':
      return {s: 1.1, x: 0, y: -3 + 6 * e, r: 0};
    case 'tilt_down':
      return {s: 1.1, x: 0, y: 3 - 6 * e, r: 0};
    case 'shake':
      return {s: 1.04 + 0.02 * e, x: 0, y: 0, r: 0};
    default: // locked camera: a breath of a push so the frame is never dead
      return {s: 1.01 + 0.015 * e, x: fx * 0.015 * e, y: fy * 0.015 * e, r: 0};
  }
};

const dirVec = {up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0]} as const;

const ShotLayer: React.FC<{shot: Shot; edit: Edit}> = ({shot, edit}) => {
  const f = useCurrentFrame();
  const p = f / Math.max(1, shot.dur - 1);
  const c = camera(shot.camera, p, shot.focus);
  let opacity = 1;
  if (shot.fadeIn > 0) {
    opacity = interpolate(f, [0, shot.fadeIn], [0, 1], {extrapolateRight: 'clamp', easing: Easing.inOut(Easing.ease)});
  }
  // Whip: the two pictures move as one strip across the cut (one frame height in 2W frames), blurred most in
  // the middle. The shots overlap by W frames on each side, so the frame is always covered (no black gap).
  let wx = 0;
  let wy = 0;
  let blur = 0;
  const W2 = edit.whipFrames * 2;
  const strip = Easing.inOut(Easing.cubic);
  if (shot.whipOut) {
    const t = interpolate(f, [shot.dur - W2, shot.dur], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
    const [dx, dy] = dirVec[shot.whipOut];
    wx += -dx * 100 * strip(t);
    wy += -dy * 100 * strip(t);
    blur = Math.max(blur, 40 * Math.sin(Math.PI * t));
  }
  if (shot.whipIn) {
    const t = interpolate(f, [0, W2], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
    const [dx, dy] = dirVec[shot.whipIn];
    wx += dx * 100 * (1 - strip(t));
    wy += dy * 100 * (1 - strip(t));
    blur = Math.max(blur, 40 * Math.sin(Math.PI * t));
  }
  const style: React.CSSProperties = {
    width: '100%',
    height: '100%',
    objectFit: 'cover',
    transform: `translate(${c.x + wx}%, ${c.y + wy}%) scale(${c.s}) rotate(${c.r}deg)`,
    transformOrigin: `${shot.focus[0] * 100}% ${shot.focus[1] * 100}%`,
    filter: blur > 0.5 ? `blur(${blur * 0.35}px)` : undefined,
  };
  return (
    <AbsoluteFill style={{opacity}}>
      {shot.kind === 'video' ? (
        <OffthreadVideo src={staticFile(shot.src)} muted style={style} />
      ) : (
        <Img src={staticFile(shot.src)} style={style} />
      )}
    </AbsoluteFill>
  );
};

export const CookReel: React.FC<{edit: Edit}> = ({edit}) => {
  const g = edit.grade;
  return (
    <AbsoluteFill style={{backgroundColor: 'black'}}>
      <AbsoluteFill style={{filter: `saturate(${g.saturate}) contrast(${g.contrast}) sepia(${g.warmth})`}}>
        {edit.shots.map((s) => (
          <Sequence key={s.id} from={s.from} durationInFrames={s.dur} layout="none">
            <ShotLayer shot={s} edit={edit} />
          </Sequence>
        ))}
      </AbsoluteFill>
      <AbsoluteFill
        style={{
          background: `radial-gradient(ellipse at 50% 45%, rgba(0,0,0,0) 55%, rgba(20,10,0,${g.vignette}) 100%)`,
          pointerEvents: 'none',
        }}
      />
      {edit.watermark ? (
        <AbsoluteFill style={{pointerEvents: 'none'}}>
          <div
            style={{
              position: 'absolute',
              left: `${edit.watermark.x * 100}%`,
              top: `${edit.watermark.y * 100}%`,
              fontFamily: '"DejaVu Sans", "Helvetica Neue", Arial, sans-serif',
              fontWeight: 700,
              fontSize: edit.watermark.size,
              letterSpacing: edit.watermark.size * 0.04,
              color: `rgba(255, 255, 255, ${edit.watermark.opacity})`,
              textShadow: '0 2px 6px rgba(0,0,0,0.55), 0 0 2px rgba(0,0,0,0.6)',
            }}
          >
            {edit.watermark.text}
          </div>
        </AbsoluteFill>
      ) : null}
      {edit.audio ? <Audio src={staticFile(edit.audio)} /> : null}
    </AbsoluteFill>
  );
};
