// 2D layers for TurbochargerReels: titles, hook counter, SVG flow diagrams, compare bars, checklist, callouts.
// Every element sits inside SAFE (top 270, bottom 670, left/right 70).
import React from "react";
import { Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { C, FONT, SAFE, SAFE_BOX, W, arrows, type SceneSpec } from "./theme";
import { project, type Pose } from "./motion";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

// ---------------------------------------------------------------- shared
export const SceneTitle: React.FC<{ spec: SceneSpec; accent: string; showSub?: boolean }> = ({ spec, accent, showSub = true }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame: f - 2, fps, config: { damping: 12, stiffness: 140, mass: 0.7 } });
  const subIn = interpolate(f, [10, 22], [0, 1], clamp);
  return (
    <div style={{ position: "absolute", left: SAFE.left, top: SAFE.top + 16, width: SAFE_BOX.w, fontFamily: FONT }}>
      <div style={{ display: "inline-block", padding: "6px 16px", borderRadius: 999, background: accent, color: "#fff", fontWeight: 700, fontSize: 26, letterSpacing: 2, transform: `scale(${pop})`, transformOrigin: "left center" }}>
        {String(spec.s).padStart(2, "0")} / 05
      </div>
      <div style={{ marginTop: 14, fontSize: 52, lineHeight: 1.08, fontWeight: 800, color: C.ink, letterSpacing: -1, transform: `translateY(${(1 - pop) * 30}px) scale(${0.9 + 0.1 * pop})`, transformOrigin: "left top", opacity: Math.min(1, pop * 1.4) }}>
        {spec.main}
      </div>
      {showSub && (
        <div style={{ marginTop: 10, fontSize: 32, fontWeight: 600, color: C.sub, opacity: subIn, transform: `translateY(${(1 - subIn) * 16}px)` }}>{arrows(spec.sub)}</div>
      )}
    </div>
  );
};

// fade + slide for a whole scene layer
export const SceneFrame: React.FC<{ dur: number; fadeOutLast?: boolean; children: React.ReactNode }> = ({ dur, fadeOutLast, children }) => {
  const f = useCurrentFrame();
  const inn = interpolate(f, [0, 9], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  const out = fadeOutLast ? interpolate(f, [dur - 24, dur - 4], [1, 0], clamp) : interpolate(f, [dur - 8, dur], [1, 0], clamp);
  return <div style={{ position: "absolute", inset: 0, opacity: Math.min(inn, out), transform: `translateY(${(1 - inn) * 24}px)` }}>{children}</div>;
};

// leader-line labels pinned to 3D points of the model
export const Callouts: React.FC<{ pose: Pose; items: { p: [number, number, number]; label: string; dx: number; dy: number; color: string; at: number }[] }> = ({ pose, items }) => {
  const f = useCurrentFrame();
  return (
    <svg width={W} height={1920} style={{ position: "absolute", inset: 0 }}>
      {items.map((it, i) => {
        const a = project(it.p, pose);
        const k = interpolate(f, [it.at, it.at + 10], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
        const bx = Math.max(SAFE.left, Math.min(W - SAFE.right, a.x + it.dx));
        const by = a.y + it.dy;
        const right = it.dx >= 0;
        const tw = it.label.length * 14.5 + 28;
        return (
          <g key={i} opacity={k} fontFamily={FONT}>
            <circle cx={a.x} cy={a.y} r={7} fill="#fff" stroke={it.color} strokeWidth={4} />
            <polyline points={`${a.x},${a.y} ${a.x + (bx - a.x) * 0.6 * k},${a.y + (by - a.y) * k} ${bx},${by}`} fill="none" stroke={it.color} strokeWidth={3} />
            <rect x={right ? bx : bx - tw} y={by - 22} width={tw} height={44} rx={10} fill="#fff" stroke={it.color} strokeWidth={2.5} />
            <text x={right ? bx + 14 : bx - tw + 14} y={by + 9} fontSize={25} fontWeight={700} fill={C.ink}>{it.label}</text>
          </g>
        );
      })}
    </svg>
  );
};

// ---------------------------------------------------------------- scene 1: hook_counter (spring_pop + pulse_ring)
export const PulseRings: React.FC<{ cx: number; cy: number }> = ({ cx, cy }) => {
  const f = useCurrentFrame();
  const period = 36;
  return (
    <svg width={W} height={1920} style={{ position: "absolute", inset: 0 }}>
      {[0, 1, 2].map((k) => {
        const p = (((f - k * 12) % period) + period) % period / period;
        if (f < k * 12) return null;
        return <circle key={k} cx={cx} cy={cy} r={140 + 260 * p} fill="none" stroke={C.hot} strokeWidth={6 * (1 - p) + 1} opacity={0.45 * (1 - p)} />;
      })}
      <circle cx={cx} cy={cy} r={150} fill={C.hotSoft} opacity={0.55} />
    </svg>
  );
};

export const HookCounter: React.FC<{ spec: SceneSpec; countEnd: number }> = ({ spec, countEnd }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame: f, fps, config: { damping: 10, stiffness: 160, mass: 0.6 } });
  const v = interpolate(f, [6, countEnd], [0, 150000], { ...clamp, easing: Easing.out(Easing.cubic) });
  const done = f >= countEnd;
  const flash = done ? spring({ frame: f - countEnd, fps, config: { damping: 8, stiffness: 220 } }) : 0;
  const subIn = interpolate(f, [countEnd - 6, countEnd + 8], [0, 1], clamp);
  return (
    <div style={{ position: "absolute", left: SAFE.left, top: SAFE.top + 20, width: SAFE_BOX.w, textAlign: "center", fontFamily: FONT }}>
      <div style={{ fontSize: 150, fontWeight: 900, color: C.ink, letterSpacing: -4, lineHeight: 1, transform: `scale(${pop * (1 + 0.08 * flash * (1 - Math.min(1, (f - countEnd) / 20)))})`, fontVariantNumeric: "tabular-nums" }}>
        {Math.round(v).toLocaleString("en-US")}
        <span style={{ color: C.hot }}>{done ? "+" : ""}</span>
      </div>
      <div style={{ marginTop: 6, display: "inline-block", padding: "8px 26px", borderRadius: 14, background: C.hot, color: "#fff", fontSize: 50, fontWeight: 800, letterSpacing: 3, transform: `scale(${pop})` }}>
        RPM BOOST
      </div>
      <div style={{ marginTop: 18, fontSize: 40, fontWeight: 700, color: C.sub, opacity: subIn, transform: `translateY(${(1 - subIn) * 20}px)` }}>{spec.sub}</div>
    </div>
  );
};

// ---------------------------------------------------------------- scenes 2 + 3: diagram_svg
const Node: React.FC<{ x: number; label: string; color: string; soft: string; on: number; children: React.ReactNode }> = ({ x, label, color, soft, on, children }) => (
  <g transform={`translate(${x},0)`} opacity={0.35 + 0.65 * on}>
    <rect x={-128} y={0} width={256} height={170} rx={22} fill={soft} stroke={color} strokeWidth={on > 0.5 ? 4 : 2} />
    <g transform="translate(0,66)">{children}</g>
    <text x={0} y={152} textAnchor="middle" fontSize={26} fontWeight={800} fill={C.ink} fontFamily={FONT}>{label}</text>
  </g>
);

const FlowArrow: React.FC<{ x0: number; x1: number; y: number; color: string; t: number; on: number }> = ({ x0, x1, y, color, t, on }) => (
  <g opacity={0.3 + 0.7 * on}>
    <line x1={x0} y1={y} x2={x1 - 16} y2={y} stroke={color} strokeWidth={8} strokeLinecap="round" strokeDasharray="14 12" strokeDashoffset={-t * 90} />
    <path d={`M${x1 - 20},${y - 14} L${x1},${y} L${x1 - 20},${y + 14}Z`} fill={color} />
  </g>
);

const Wheel: React.FC<{ a: number; blades: number; r: number; color: string; split?: boolean }> = ({ a, blades, r, color, split }) => (
  <g transform={`rotate(${(a * 180) / Math.PI})`}>
    <circle r={r} fill="#fff" stroke={color} strokeWidth={3} />
    {Array.from({ length: blades }, (_, i) => {
      const th = (i * 360) / blades;
      return <path key={i} transform={`rotate(${th})`} d={`M0,-${r * 0.25} C${r * 0.35},-${r * 0.45} ${r * 0.3},-${r * 0.8} ${r * 0.08},-${r * 0.98}`} fill="none" stroke={color} strokeWidth={split && i % 2 ? 2.5 : 4.5} strokeLinecap="round" />;
    })}
    <circle r={r * 0.22} fill={color} />
  </g>
);

export const DiagramHot: React.FC<{ t: number; angle: number; on: [number, number, number] }> = ({ t, angle, on }) => {
  const y = 920; // between the 3D and the caption band
  const temp = interpolate(on[0], [0, 1], [0, 1]);
  return (
    <svg width={W} height={1920} style={{ position: "absolute", inset: 0 }}>
      <g transform={`translate(0,${y})`}>
        <Node x={SAFE.left + 128} label="Exhaust Gas" color={C.hot} soft={C.hotSoft} on={on[0]}>
          {/* thermometer 600-900 °C */}
          <rect x={-70} y={-12} width={140} height={22} rx={11} fill="#fff" stroke={C.hot} strokeWidth={2} />
          <rect x={-68} y={-10} width={136 * temp * (0.85 + 0.15 * Math.sin(t * 5))} height={18} rx={9} fill={C.hot} />
          <text x={0} y={-26} textAnchor="middle" fontSize={22} fontWeight={800} fill={C.hot} fontFamily={FONT}>600–900°C</text>
        </Node>
        <FlowArrow x0={SAFE.left + 262} x1={540 - 132} y={85} color={C.hot} t={t} on={on[1]} />
        <Node x={540} label="Roda Turbin" color={C.hot} soft={C.hotSoft} on={on[1]}>
          <Wheel a={angle} blades={11} r={44} color="#7a5a48" />
        </Node>
        <FlowArrow x0={540 + 132} x1={W - SAFE.right - 262} y={85} color={C.hot} t={t} on={on[2]} />
        <Node x={W - SAFE.right - 128} label="Poros Tengah" color={C.ink} soft="#EEF2F7" on={on[2]}>
          {/* shaft_spin: a shaft with a rotating stripe */}
          <rect x={-86} y={-12} width={172} height={24} rx={12} fill="#cbd5e1" stroke={C.ink} strokeWidth={2} />
          {[0, 1, 2, 3].map((k) => {
            const ph = ((angle / (Math.PI * 2) + k / 4) % 1) * 172 - 86;
            return <rect key={k} x={ph} y={-12} width={10} height={24} fill={C.ink} opacity={0.55} />;
          })}
          <rect x={-92} y={-22} width={12} height={44} rx={3} fill="#c08a45" />
          <rect x={80} y={-22} width={12} height={44} rx={3} fill="#c08a45" />
        </Node>
      </g>
    </svg>
  );
};

export const DiagramCold: React.FC<{ t: number; angle: number; boost: number; on: [number, number, number] }> = ({ t, angle, boost, on }) => {
  const y = 920;
  return (
    <svg width={W} height={1920} style={{ position: "absolute", inset: 0 }}>
      <g transform={`translate(0,${y})`}>
        <Node x={SAFE.left + 128} label="Udara Masuk" color={C.cold} soft={C.coldSoft} on={on[0]}>
          {[-24, 0, 24].map((dy, k) => (
            <path key={k} d={`M-70,${dy} q20,-10 40,0 t40,0 t40,0`} fill="none" stroke={C.cold} strokeWidth={4} strokeLinecap="round" strokeDasharray="10 10" strokeDashoffset={-t * 60 - k * 7} />
          ))}
        </Node>
        <FlowArrow x0={SAFE.left + 262} x1={540 - 132} y={85} color={C.cold} t={t} on={on[1]} />
        <Node x={540} label="Dimampatkan" color={C.cold} soft={C.coldSoft} on={on[1]}>
          <Wheel a={-angle} blades={12} r={44} color={C.cold} split />
        </Node>
        <FlowArrow x0={540 + 132} x1={W - SAFE.right - 262} y={85} color={C.cold} t={t} on={on[2]} />
        <Node x={W - SAFE.right - 128} label="Intercooler" color={C.cold} soft={C.coldSoft} on={on[2]}>
          <rect x={-80} y={-30} width={160} height={60} rx={8} fill="#fff" stroke={C.cold} strokeWidth={3} />
          {Array.from({ length: 11 }, (_, k) => (
            <line key={k} x1={-68 + k * 13.6} y1={-24} x2={-68 + k * 13.6} y2={24} stroke={C.cold} strokeWidth={2} opacity={0.4 + 0.6 * boost} />
          ))}
        </Node>
      </g>
    </svg>
  );
};

// pressure_pulse: 0..3 bar dial, needle swings in the 1.0-2.0 bar band with the boost pulse
export const BoostGauge: React.FC<{ boost: number; on: number; x: number; y: number }> = ({ boost, on, x, y }) => {
  const bar = 1.0 + 1.0 * boost;
  const ang = (b: number) => -210 + (b / 3) * 240; // degrees
  const pt = (b: number, r: number) => {
    const a = (ang(b) * Math.PI) / 180;
    return [r * Math.cos(a), r * Math.sin(a)];
  };
  const arc = (b0: number, b1: number, r: number) => {
    const [x0, y0] = pt(b0, r);
    const [x1, y1] = pt(b1, r);
    return `M${x0},${y0} A${r},${r} 0 ${(b1 - b0) / 3 * 240 > 180 ? 1 : 0} 1 ${x1},${y1}`;
  };
  const [nx, ny] = pt(bar, 78);
  return (
    <svg width={W} height={1920} style={{ position: "absolute", inset: 0, opacity: on }}>
      <g transform={`translate(${x},${y}) scale(0.8)`} fontFamily={FONT}>
        <circle r={112} fill="#fff" stroke={C.line} strokeWidth={3} />
        <circle r={112 + 10 * boost} fill="none" stroke={C.cold} strokeWidth={4} opacity={0.5 * boost} />
        <path d={arc(0, 3, 92)} fill="none" stroke="#E2E8F0" strokeWidth={14} strokeLinecap="round" />
        <path d={arc(1, 2, 92)} fill="none" stroke={C.cold} strokeWidth={14} strokeLinecap="round" />
        {[0, 1, 2, 3].map((b) => {
          const [tx, ty] = pt(b, 62);
          return <text key={b} x={tx} y={ty + 8} textAnchor="middle" fontSize={20} fontWeight={700} fill={C.sub}>{b}</text>;
        })}
        <line x1={0} y1={0} x2={nx} y2={ny} stroke={C.ink} strokeWidth={6} strokeLinecap="round" />
        <circle r={10} fill={C.ink} />
        <text x={0} y={56} textAnchor="middle" fontSize={30} fontWeight={900} fill={C.cold}>{bar.toFixed(1)} bar</text>
      </g>
    </svg>
  );
};

// ---------------------------------------------------------------- scene 4: compare_bar (bar_grow + highlight_delta)
export const CompareBars: React.FC<{ growAt: number; deltaAt: number }> = ({ growAt, deltaAt }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const x0 = SAFE.left + 150;
  const unit = 5.2; // px per % (150 % = 780 px)
  const na = spring({ frame: f - growAt, fps, config: { damping: 16, stiffness: 90 } });
  const tb = spring({ frame: f - growAt - 8, fps, config: { damping: 16, stiffness: 80 } });
  const ext = spring({ frame: f - deltaAt, fps, config: { damping: 14, stiffness: 90 } });
  const pulse = f >= deltaAt ? 0.5 + 0.5 * Math.sin(((f - deltaAt) / fps) * Math.PI * 2 * 1.2) : 0;
  const top = 580;
  const pct = f >= deltaAt ? "130–150%" : `${Math.round(100 + 30 * tb)}%`;
  return (
    <svg width={W} height={1920} style={{ position: "absolute", inset: 0 }} fontFamily={FONT}>
      <defs>
        <pattern id="hatch" width="16" height="16" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <rect width="16" height="16" fill={C.hotSoft} />
          <rect width="7" height="16" fill={C.hot} opacity={0.55} />
        </pattern>
      </defs>
      {/* NA */}
      <text x={SAFE.left} y={top + 58} fontSize={40} fontWeight={900} fill={C.sub}>NA</text>
      <rect x={x0} y={top} width={100 * unit * na} height={90} rx={14} fill="#94A3B8" />
      <text x={x0 + 100 * unit * na - 18} y={top + 60} textAnchor="end" fontSize={36} fontWeight={800} fill="#fff" opacity={na}>100%</text>
      {/* Turbo */}
      <text x={SAFE.left} y={top + 208} fontSize={40} fontWeight={900} fill={C.hot}>Turbo</text>
      <rect x={x0 + 130 * unit * tb} y={top + 150} width={20 * unit * ext} height={90} fill="url(#hatch)" />
      <rect x={x0} y={top + 150} width={130 * unit * tb} height={90} rx={14} fill={C.hot} />
      <text x={x0 + 130 * unit * tb - 18} y={top + 210} textAnchor="end" fontSize={36} fontWeight={800} fill="#fff" opacity={tb}>{pct}</text>
      {/* highlight_delta: the +30..+50 % band */}
      <g opacity={ext}>
        <rect x={x0 + 100 * unit} y={top - 22} width={50 * unit} height={290} rx={16} fill="none" stroke={C.amber} strokeWidth={5 + 3 * pulse} strokeDasharray="16 10" />
        <rect x={x0 + 100 * unit - 6} y={top + 290} width={50 * unit + 12} height={64} rx={14} fill={C.amber} />
        <text x={x0 + 125 * unit} y={top + 334} textAnchor="middle" fontSize={32} fontWeight={900} fill={C.ink}>+30% s/d +50%</text>
      </g>
    </svg>
  );
};

// density: same cylinder volume, more air molecules with boost (fixed grid, no randomness)
export const DensityCylinders: React.FC<{ at: number }> = ({ at }) => {
  const f = useCurrentFrame();
  const k = interpolate(f, [at, at + 14], [0, 1], clamp);
  const cyl = (cx: number, cols: number, rows: number, color: string, label: string) => {
    const w = 200, h = 110, top = 975;
    const dots: React.ReactNode[] = [];
    for (let r = 0; r < rows; r++)
      for (let c = 0; c < cols; c++) {
        const i = r * cols + c;
        const show = interpolate(f, [at + i * 0.6, at + i * 0.6 + 6], [0, 1], clamp);
        dots.push(<circle key={i} cx={cx - w / 2 + ((c + 0.5 + (r % 2) * 0.25) * w) / (cols + 0.3)} cy={top + ((r + 0.5) * h) / rows} r={9} fill={color} opacity={show} />);
      }
    return (
      <g opacity={k}>
        <rect x={cx - w / 2 - 8} y={top - 8} width={w + 16} height={h + 16} rx={18} fill="#fff" stroke={C.line} strokeWidth={4} />
        {dots}
        <text x={cx} y={top - 22} textAnchor="middle" fontSize={24} fontWeight={800} fill={C.sub} fontFamily={FONT}>{label}</text>
      </g>
    );
  };
  return (
    <svg width={W} height={1920} style={{ position: "absolute", inset: 0 }}>
      {cyl(300, 4, 2, "#94A3B8", "Udara NA")}
      <g opacity={k}><path d="M440,1030 L620,1030" stroke={C.ink} strokeWidth={5} /><path d="M610,1015 L636,1030 L610,1045Z" fill={C.ink} /></g>
      {cyl(780, 7, 4, C.cold, "Udara Turbo (padat)")}
    </svg>
  );
};

// ---------------------------------------------------------------- scene 5: checklist (stagger_check + fade_out)
export const Checklist: React.FC<{ items: { text: string; at: number }[] }> = ({ items }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  return (
    <div style={{ position: "absolute", left: SAFE.left, top: SAFE.top + 250, width: 560, fontFamily: FONT }}>
      {items.map((it, i) => {
        const inn = spring({ frame: f - it.at, fps, config: { damping: 14, stiffness: 130 } });
        const chk = interpolate(f, [it.at + 6, it.at + 16], [0, 1], clamp);
        return (
          <div key={i} style={{ display: "flex", alignItems: "center", gap: 22, marginBottom: 26, padding: "22px 24px", background: C.panel, borderRadius: 22, border: `3px solid ${chk > 0.99 ? C.good : C.line}`, boxShadow: "0 8px 24px rgba(15,23,42,0.08)", opacity: inn, transform: `translateX(${(1 - inn) * -60}px)` }}>
            <svg width={64} height={64} viewBox="0 0 64 64" style={{ flex: "none" }}>
              <circle cx={32} cy={32} r={28} fill={chk > 0 ? C.good : "#fff"} stroke={C.good} strokeWidth={4} />
              <path d="M18 33 L28 43 L47 22" fill="none" stroke="#fff" strokeWidth={7} strokeLinecap="round" strokeLinejoin="round" strokeDasharray={50} strokeDashoffset={50 * (1 - chk)} />
            </svg>
            <div style={{ fontSize: 38, fontWeight: 800, color: C.ink, lineHeight: 1.15 }}>{it.text}</div>
          </div>
        );
      })}
    </div>
  );
};
