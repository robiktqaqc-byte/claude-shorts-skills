// TurbochargerReels: 1080x1920, 30 fps, 60 s, theme pro_light, safe [270, 670, 70, 70].
// Layers (back to front): tech-grid.svg, pulse rings, GlbModel3D (cutaway), scene overlays, captions. Audio: VO per
// scene (id-ID, timed by public/turbo/vo.json), SFX on cuts and beats, BGM ducked under the voice.
// Build the audio first: python scripts/turbo_audio.py
import React from "react";
import { AbsoluteFill, Audio, Img, Sequence, interpolate, staticFile, useCurrentFrame, type CalculateMetadataFunction } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { GlbModel3D } from "./GlbModel3D";
import { C, DURATION_S, FONT, FPS, H, SAFE, SAFE_BOX, SCENES, W, sec, type VoMeta } from "./theme";
import { boostAt, coldFlowAt, heatAt, hotFlowAt, poseAt, rotorAngle, wordTime } from "./motion";
import { BoostGauge, Callouts, Checklist, CompareBars, DensityCylinders, DiagramCold, DiagramHot, HookCounter, PulseRings, SceneFrame, SceneTitle } from "./Scenes";

export type TurboProps = { vo: VoMeta | null };
export const TurboDefaults: TurboProps = { vo: null };

export const turboMetadata: CalculateMetadataFunction<TurboProps> = async ({ props }) => {
  let vo: VoMeta | null = null;
  try {
    const r = await fetch(staticFile("turbo/vo.json"));
    if (r.ok) vo = (await r.json()) as VoMeta;
  } catch {
    vo = null; // no voiceover built yet: captions fall back to the scene text
  }
  return { durationInFrames: DURATION_S * FPS, fps: FPS, width: W, height: H, props: { ...props, vo } };
};

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

// ---------------------------------------------------------------- captions (word-synced to the VO)
type Chunk = { start: number; end: number; words: { text: string; start: number; end: number }[] };

function buildChunks(vo: VoMeta | null): Chunk[] {
  if (!vo) return SCENES.map((s) => ({ start: s.t[0] + 0.3, end: s.t[1] - 0.3, words: [{ text: s.sub.replace(/->/g, "→"), start: s.t[0] + 0.3, end: s.t[1] - 0.3 }] }));
  const out: Chunk[] = [];
  for (const sc of vo.scenes) {
    let cur: Chunk["words"] = [];
    let cursor = 0;
    const flush = () => {
      if (cur.length) out.push({ start: cur[0].start, end: cur[cur.length - 1].end, words: cur });
      cur = [];
    };
    for (const w of sc.words) {
      const abs = { text: w.text, start: sc.start + w.start, end: sc.start + w.end };
      cur.push(abs);
      // break after punctuation in the script, or after 4 words
      const at = sc.text.indexOf(w.text, cursor);
      if (at >= 0) cursor = at + w.text.length;
      const punct = /^[,.:;?!]/.test(sc.text.slice(cursor));
      if (punct || cur.length >= 4) flush();
    }
    flush();
  }
  // hold each chunk until the next one starts (max +0.6 s)
  return out.map((c, i) => ({ ...c, end: Math.min(c.end + 0.6, out[i + 1]?.start ?? c.end + 0.6) }));
}

const Captions: React.FC<{ vo: VoMeta | null }> = ({ vo }) => {
  const f = useCurrentFrame();
  const t = f / FPS;
  const chunks = React.useMemo(() => buildChunks(vo), [vo]);
  const c = chunks.find((x) => t >= x.start && t < x.end);
  if (!c) return null;
  const k = interpolate(t, [c.start, c.start + 0.12], [0, 1], clamp);
  return (
    <div style={{ position: "absolute", left: SAFE.left, width: SAFE_BOX.w, top: H - SAFE.bottom - 150, height: 140, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT }}>
      <div style={{ background: "rgba(15,23,42,0.88)", borderRadius: 20, padding: "16px 26px", maxWidth: SAFE_BOX.w, textAlign: "center", lineHeight: 1.25, opacity: k, transform: `scale(${0.94 + 0.06 * k})` }}>
        {c.words.map((w, i) => {
          const on = vo ? t >= w.start && t < (c.words[i + 1]?.start ?? c.end) : false;
          return (
            <span key={i} style={{ fontSize: 44, fontWeight: 800, color: on ? "#0F172A" : "#fff", background: on ? "#FACC15" : "transparent", borderRadius: 10, padding: "0 8px", margin: "0 2px", display: "inline-block" }}>
              {w.text}
            </span>
          );
        })}
      </div>
    </div>
  );
};

// ---------------------------------------------------------------- background
const TechGrid: React.FC = () => {
  const f = useCurrentFrame();
  const drift = (f / (DURATION_S * FPS)) * 60; // slow, linear parallax: 60 px over the whole video
  return (
    <AbsoluteFill style={{ background: C.bg }}>
      <Img src={staticFile("svg/tech-grid.svg")} style={{ position: "absolute", left: 0, top: -drift, width: W, height: H + 60, objectFit: "cover" }} />
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- 3D layer
const Turbo3D: React.FC<{ coolStart: number; highlightAt: (t: number) => "none" | "hot" | "cold" | "oil" | "wastegate" }> = ({ coolStart, highlightAt }) => {
  const f = useCurrentFrame();
  const t = f / FPS;
  const p = poseAt(t);
  const out = interpolate(t, [DURATION_S - 0.8, DURATION_S - 0.15], [1, 0], clamp);
  return (
    <AbsoluteFill style={{ opacity: p.vis * out }}>
      <ThreeCanvas width={W} height={H} flat gl={{ antialias: true, stencil: false, alpha: true }} camera={{ fov: 30, near: 0.1, far: 100, position: [0, 0, 10] }}>
        <ambientLight intensity={0.9} />
        <hemisphereLight args={["#ffffff", "#9aa7b8", 1.1]} />
        <directionalLight position={[4, 6, 8]} intensity={2.2} />
        <directionalLight position={[-6, 2, 4]} intensity={0.9} color="#dbe8ff" />
        <directionalLight position={[2, -4, -6]} intensity={0.6} color="#ffe2d0" />
        <group position={[p.x, p.y, 0]} rotation={[p.rx, p.ry, 0]} scale={p.s} visible={p.vis > 0.01}>
          <GlbModel3D angle={rotorAngle(f)} heat={heatAt(t, coolStart)} hotFlow={hotFlowAt(t)} coldFlow={coldFlowAt(t)} flowT={t} boost={boostAt(t)} highlight={highlightAt(t)} />
        </group>
      </ThreeCanvas>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- composition
export const TurbochargerReels: React.FC<TurboProps> = ({ vo }) => {
  const f = useCurrentFrame();
  const t = f / FPS;

  // vo_sync anchors (absolute seconds; fallbacks when there is no vo.json)
  const rpmWord = wordTime(vo, 1, /^RPM$/i, 2.5);
  const hotOn: [number, number, number] = [wordTime(vo, 2, /^gas$/i, 9.6), wordTime(vo, 2, /^menghantam$/i, 13.4), wordTime(vo, 2, /^poros$/i, 15.6)];
  const coldOn: [number, number, number] = [wordTime(vo, 3, /^Udara$/i, 26), wordTime(vo, 3, /^dimampatkan$/i, 27), wordTime(vo, 3, /^intercooler$/i, 30)];
  const growAt = wordTime(vo, 4, /^Udara$/i, 38.5);
  const deltaAt = wordTime(vo, 4, /^naik$/i, 43.6);
  const densAt = wordTime(vo, 4, /^padat$/i, 39.3);
  const checks = [
    { text: "Oli bersih", at: wordTime(vo, 5, /^oli$/i, 51.9) },
    { text: "Cool down sebelum mesin mati", at: wordTime(vo, 5, /^cool$/i, 53.4) },
    { text: "Wastegate aman", at: wordTime(vo, 5, /^wastegate$/i, 55.9) },
  ];
  const highlightAt = (x: number) =>
    x >= 8 && x < 22 ? "hot" : x >= 22 && x < 38 ? "cold" : x >= checks[2].at ? "wastegate" : x >= checks[0].at && x < checks[1].at ? "oil" : "none";
  const on = (a: number) => interpolate(t, [a - 0.1, a + 0.3], [0, 1], clamp);

  const S = SCENES;
  const from = (i: number) => sec(S[i].t[0]);
  const dur = (i: number) => sec(S[i].t[1] - S[i].t[0]);
  const pose = poseAt(t);

  // SFX cue sheet (seconds)
  const sfx: { file: string; at: number; vol: number }[] = [
    { file: "sfx_spool.wav", at: 0.1, vol: 0.45 },
    { file: "sfx_pop.wav", at: 0.05, vol: 0.6 },
    { file: "sfx_ding.wav", at: rpmWord, vol: 0.5 },
    ...[8, 22, 38, 50].map((c) => ({ file: "sfx_whoosh.wav", at: c - 0.25, vol: 0.5 })),
    ...hotOn.slice(1).map((a) => ({ file: "sfx_pop.wav", at: a, vol: 0.35 })),
    ...coldOn.slice(1).map((a) => ({ file: "sfx_pop.wav", at: a, vol: 0.35 })),
    { file: "sfx_spool.wav", at: coldOn[1], vol: 0.25 },
    { file: "sfx_ding.wav", at: deltaAt + 0.3, vol: 0.5 },
    ...checks.map((c) => ({ file: "sfx_tick.wav", at: c.at + 0.2, vol: 0.7 })),
  ];

  const voActive = (fr: number) => !!vo?.scenes.some((s) => fr / FPS >= s.start - 0.1 && fr / FPS < s.start + s.duration + 0.15);

  return (
    <AbsoluteFill style={{ background: C.bg, fontFamily: FONT }}>
      <TechGrid />
      <Sequence from={from(0)} durationInFrames={dur(0)} layout="none">
        <SceneFrame dur={dur(0)}>
          <PulseRings cx={540} cy={860} />
        </SceneFrame>
      </Sequence>

      <Turbo3D coolStart={checks[1].at} highlightAt={highlightAt} />

      {/* 1: hook_counter */}
      <Sequence from={from(0)} durationInFrames={dur(0)} layout="none">
        <SceneFrame dur={dur(0)}>
          <HookCounter spec={S[0]} countEnd={sec(rpmWord)} />
        </SceneFrame>
      </Sequence>

      {/* 2: diagram_svg, hot side */}
      <Sequence from={from(1)} durationInFrames={dur(1)} layout="none">
        <SceneFrame dur={dur(1)}>
          <SceneTitle spec={S[1]} accent={C.hot} />
          <Callouts pose={pose} items={[
            { p: [1.3, 1.0, 0.0], label: "Volute Panas", dx: 80, dy: -50, color: C.hot, at: sec(hotOn[0] - 8) },
            { p: [1.4, 0.35, 0.0], label: "Roda Turbin", dx: 110, dy: 40, color: C.hot, at: sec(hotOn[1] - 8) },
            { p: [0.2, 0.0, 0.0], label: "Poros", dx: -150, dy: -70, color: C.ink, at: sec(hotOn[2] - 8) },
          ]} />
          <DiagramHot t={t} angle={rotorAngle(f)} on={[on(hotOn[0]), on(hotOn[1]), on(hotOn[2])]} />
        </SceneFrame>
      </Sequence>

      {/* 3: diagram_svg, cold side */}
      <Sequence from={from(2)} durationInFrames={dur(2)} layout="none">
        <SceneFrame dur={dur(2)}>
          <SceneTitle spec={S[2]} accent={C.cold} />
          <Callouts pose={pose} items={[
            { p: [-1.45, 0.4, 0.0], label: "Roda Kompresor", dx: -60, dy: -110, color: C.cold, at: sec(coldOn[1] - 22) },
            { p: [-1.15, -2.05, -0.55], label: "Intercooler", dx: 250, dy: -95, color: C.cold, at: sec(coldOn[2] - 22) },
          ]} />
          <BoostGauge boost={boostAt(t)} on={on(coldOn[1])} x={SAFE.left + 95} y={805} />
          <DiagramCold t={t} angle={rotorAngle(f)} boost={boostAt(t)} on={[on(coldOn[0]), on(coldOn[1]), on(coldOn[2])]} />
        </SceneFrame>
      </Sequence>

      {/* 4: compare_bar */}
      <Sequence from={from(3)} durationInFrames={dur(3)} layout="none">
        <SceneFrame dur={dur(3)}>
          <SceneTitle spec={S[3]} accent={C.amber} />
          <CompareBars growAt={sec(growAt - 38)} deltaAt={sec(deltaAt - 38)} />
          <DensityCylinders at={sec(densAt - 38)} />
        </SceneFrame>
      </Sequence>

      {/* 5: checklist */}
      <Sequence from={from(4)} durationInFrames={dur(4)} layout="none">
        <SceneFrame dur={dur(4)} fadeOutLast>
          <SceneTitle spec={S[4]} accent={C.good} />
          <Checklist items={checks.map((c) => ({ text: c.text, at: sec(c.at - 50) }))} />
        </SceneFrame>
      </Sequence>

      <AbsoluteFill style={{ opacity: interpolate(t, [DURATION_S - 0.8, DURATION_S - 0.15], [1, 0], clamp) }}>
        <Captions vo={vo} />
      </AbsoluteFill>

      {/* audio */}
      <Audio src={staticFile("turbo/bgm.wav")} volume={(fr) => (voActive(fr) ? 0.09 : 0.2) * interpolate(fr, [sec(DURATION_S - 1.2), sec(DURATION_S)], [1, 0], clamp)} />
      {vo?.scenes.map((s) => (
        <Sequence key={s.s} from={sec(s.start)} durationInFrames={Math.ceil((s.duration + 0.1) * FPS)} layout="none">
          <Audio src={staticFile(s.file)} volume={1} />
        </Sequence>
      ))}
      {sfx.map((x, i) => (
        <Sequence key={i} from={Math.max(0, sec(x.at))} durationInFrames={sec(2.4)} layout="none">
          <Audio src={staticFile(`turbo/${x.file}`)} volume={x.vol} />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};
