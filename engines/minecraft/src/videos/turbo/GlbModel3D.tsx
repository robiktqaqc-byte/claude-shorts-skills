// GlbModel3D: a turbocharger in mechanical cutaway, built from three.js geometry (no external .glb, no textures,
// nothing random). Shaft axis = X. Cold side (compressor) at -X, hot side (turbine) at +X.
// Parts: compressor wheel (6 main + 6 splitter blades), turbine wheel (11 blades), shaft + thrust collar + nut,
// bearing housing (half shell) with journal bearings and oil feed/drain, compressor + turbine housings (half shells),
// both volutes (glass), exhaust inlet + outlet, wastegate actuator, intercooler core and its piping.
// Everything that moves is a pure function of the props, so every frame renders the same way twice.
import React, { useMemo } from "react";
import * as THREE from "three";

export type GlbModel3DProps = {
  angle: number; // rotor angle in radians (turbine, shaft and compressor share it)
  heat: number; // 0..1 glow of the hot side
  hotFlow: number; // 0..1 visibility of the exhaust stream
  coldFlow: number; // 0..1 visibility of the intake stream
  flowT: number; // seconds: moves the stream particles
  boost: number; // 0..1 pressure pulse on the compressor volute and intercooler
  highlight?: "none" | "hot" | "cold" | "oil" | "wastegate";
};

const C3 = { cold: new THREE.Color("#2a7de1") };
const V3 = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

// ---------------------------------------------------------------- geometry helpers
// Lathe around the X axis. profile = [radius, x] pairs. half = only the far half (z <= 0): the cutaway.
function latheX(profile: [number, number][], half: boolean, segs = 64): THREE.BufferGeometry {
  const pts = profile.map(([r, x]) => new THREE.Vector2(r, x));
  const g = new THREE.LatheGeometry(pts, segs, half ? Math.PI / 2 : 0, half ? Math.PI : Math.PI * 2);
  g.rotateZ(-Math.PI / 2); // lathe Y axis -> world +X
  g.computeVertexNormals();
  return g;
}

// A blade between two radii along x, swept around the axis. Box segments are bent into place.
function bladeGeometry(o: {
  x0: number; x1: number;
  rIn: (u: number) => number; rOut: (u: number) => number;
  sweep: (u: number) => number; thick: number;
}): THREE.BufferGeometry {
  const g = new THREE.BoxGeometry(1, 1, 1, 24, 6, 1);
  const p = g.attributes.position as THREE.BufferAttribute;
  for (let i = 0; i < p.count; i++) {
    const u = p.getX(i) + 0.5;
    const v = p.getY(i) + 0.5;
    const w = p.getZ(i);
    const x = lerp(o.x0, o.x1, u);
    const r = lerp(o.rIn(u), o.rOut(u), v);
    const th = o.sweep(u) + (w * o.thick) / Math.max(r, 0.05);
    p.setXYZ(i, x, r * Math.cos(th), r * Math.sin(th));
  }
  g.computeVertexNormals();
  return g;
}

// Spiral volute around the X axis at x = xc: centre-line radius and tube radius both vary along the spiral.
function voluteCurve(xc: number, R0: number, R1: number, a0: number, a1: number, xDrift = 0) {
  const pts: THREE.Vector3[] = [];
  const n = 48;
  for (let i = 0; i <= n; i++) {
    const t = i / n;
    const a = lerp(a0, a1, t);
    const R = lerp(R0, R1, t);
    pts.push(V3(xc + xDrift * t, R * Math.cos(a), R * Math.sin(a)));
  }
  return new THREE.CatmullRomCurve3(pts);
}

function varTube(curve: THREE.Curve<THREE.Vector3>, r: (t: number) => number, segs = 96, radial = 20) {
  const g = new THREE.TubeGeometry(curve, segs, 1, radial, false);
  const p = g.attributes.position as THREE.BufferAttribute;
  for (let i = 0; i <= segs; i++) {
    const t = i / segs;
    const c = curve.getPointAt(t);
    const k = r(t);
    for (let j = 0; j <= radial; j++) {
      const idx = i * (radial + 1) + j;
      p.setXYZ(idx, c.x + (p.getX(idx) - c.x) * k, c.y + (p.getY(idx) - c.y) * k, c.z + (p.getZ(idx) - c.z) * k);
    }
  }
  g.computeVertexNormals();
  return g;
}

// ---------------------------------------------------------------- layout constants
const CW = { x0: -1.75, x1: -1.06 }; // compressor wheel
const TW = { x0: 1.06, x1: 1.62 }; // turbine wheel
const COMP_VOL = voluteCurve(-1.28, 0.86, 1.12, Math.PI * 1.5, -Math.PI * 0.5 + 0.001); // ends at the back, heading down
const TURB_VOL = voluteCurve(1.3, 1.08, 0.82, -Math.PI * 0.5, Math.PI * 1.5 - 0.001); // starts at the back, heading up

// Intake: filter side -> compressor eye -> around the volute -> down to the intercooler -> out to the engine
const IC = { c: V3(-1.15, -2.05, -0.55), w: 1.7, h: 0.62, d: 0.34 };
const compOut = COMP_VOL.getPointAt(1);
const IC_IN = new THREE.CatmullRomCurve3([compOut, V3(compOut.x - 0.25, -1.45, -1.0), V3(IC.c.x - IC.w / 2 - 0.25, IC.c.y + 0.1, IC.c.z - 0.2), V3(IC.c.x - IC.w / 2, IC.c.y, IC.c.z)]);
const IC_OUT = new THREE.CatmullRomCurve3([V3(IC.c.x + IC.w / 2, IC.c.y, IC.c.z), V3(IC.c.x + IC.w / 2 + 0.35, IC.c.y - 0.05, IC.c.z + 0.1), V3(0.55, IC.c.y - 0.1, IC.c.z + 0.35), V3(0.95, IC.c.y - 0.1, IC.c.z + 0.5)]);
// Exhaust: manifold (below, behind) -> turbine volute -> wheel -> outlet pipe
const turbIn = TURB_VOL.getPointAt(0);
const EX_IN = new THREE.CatmullRomCurve3([V3(turbIn.x + 0.15, -2.1, turbIn.z - 0.15), V3(turbIn.x + 0.05, -1.2, turbIn.z - 0.05), turbIn]);

const COLD_PATH = new THREE.CurvePath<THREE.Vector3>();
COLD_PATH.add(new THREE.LineCurve3(V3(-2.75, 0, 0), V3(CW.x0, 0, 0)));
COLD_PATH.add(new THREE.CatmullRomCurve3([V3(CW.x0, 0, 0), V3(-1.4, 0.35, -0.2), V3(-1.2, 0.8, -0.35), COMP_VOL.getPointAt(0.02)]));
COLD_PATH.add(COMP_VOL);
COLD_PATH.add(IC_IN);
COLD_PATH.add(new THREE.LineCurve3(V3(IC.c.x - IC.w / 2, IC.c.y, IC.c.z), V3(IC.c.x + IC.w / 2, IC.c.y, IC.c.z)));
COLD_PATH.add(IC_OUT);

const HOT_PATH = new THREE.CurvePath<THREE.Vector3>();
HOT_PATH.add(EX_IN);
HOT_PATH.add(TURB_VOL);
HOT_PATH.add(new THREE.CatmullRomCurve3([TURB_VOL.getPointAt(1), V3(1.35, 0.35, 0.2), V3(1.5, 0.1, 0.05), V3(TW.x1, 0, 0)]));
HOT_PATH.add(new THREE.LineCurve3(V3(TW.x1, 0, 0), V3(2.6, 0, 0)));

const N_PARTICLES = 34;

// ---------------------------------------------------------------- component
export const GlbModel3D: React.FC<GlbModel3DProps> = ({ angle, heat, hotFlow, coldFlow, flowT, boost, highlight = "none" }) => {
  const geo = useMemo(() => {
    const hubC = (u: number) => lerp(0.1, 0.36, u * u);
    const hubT = (u: number) => lerp(0.36, 0.11, Math.sqrt(u));
    const compMain = bladeGeometry({ x0: CW.x0, x1: CW.x1 - 0.02, rIn: hubC, rOut: (u) => lerp(0.44, 0.62, u * u), sweep: (u) => 0.95 * (1 - u) * (1 - u), thick: 0.035 });
    const compSplit = bladeGeometry({ x0: lerp(CW.x0, CW.x1, 0.42), x1: CW.x1 - 0.02, rIn: (u) => hubC(lerp(0.42, 1, u)), rOut: (u) => lerp(0.5, 0.62, u * u), sweep: (u) => 0.32 * (1 - u) * (1 - u), thick: 0.03 });
    const turb = bladeGeometry({ x0: TW.x0 + 0.03, x1: TW.x1, rIn: hubT, rOut: (u) => lerp(0.58, 0.46, u), sweep: (u) => -0.85 * u * u, thick: 0.04 });
    return {
      compMain, compSplit, turb,
      compHub: latheX([[0.0, CW.x0 - 0.06], [0.08, CW.x0 - 0.05], [0.1, CW.x0], [0.18, -1.55], [0.3, -1.25], [0.4, -1.1], [0.62, -1.08], [0.62, -1.04], [0.0, -1.04]], false),
      turbHub: latheX([[0.0, 1.02], [0.6, 1.02], [0.6, 1.06], [0.38, 1.1], [0.22, 1.3], [0.13, 1.55], [0.1, TW.x1 + 0.02], [0.0, TW.x1 + 0.02]], false),
      shaft: latheX([[0.0, -1.9], [0.055, -1.9], [0.055, -0.85], [0.07, -0.85], [0.07, 1.04], [0.0, 1.04]], false, 32),
      nut: new THREE.CylinderGeometry(0.075, 0.075, 0.08, 6).rotateZ(Math.PI / 2).translate(-1.86, 0, 0),
      thrust: latheX([[0.06, -0.86], [0.2, -0.86], [0.2, -0.78], [0.06, -0.78]], false, 48),
      // bearing housing (CHRA): flanged centre body, cut open
      chra: latheX([[0.1, -0.95], [0.66, -0.95], [0.66, -0.86], [0.5, -0.82], [0.48, -0.4], [0.56, -0.3], [0.56, 0.3], [0.48, 0.4], [0.5, 0.82], [0.7, 0.88], [0.7, 0.98], [0.12, 0.98]], true),
      bearing: latheX([[0.072, -0.14], [0.13, -0.14], [0.13, 0.14], [0.072, 0.14]], false, 40),
      oilIn: new THREE.CylinderGeometry(0.09, 0.11, 0.42, 24).translate(0, 0.72, 0),
      oilDrain: new THREE.CylinderGeometry(0.15, 0.17, 0.4, 24).translate(0, -0.72, 0),
      oilGallery: new THREE.TubeGeometry(new THREE.CatmullRomCurve3([V3(0, 0.9, 0), V3(0, 0.3, -0.06), V3(-0.3, 0.16, -0.06), V3(-0.4, 0.14, -0.02)]), 32, 0.028, 10),
      oilGallery2: new THREE.TubeGeometry(new THREE.CatmullRomCurve3([V3(0, 0.3, -0.06), V3(0.3, 0.16, -0.06), V3(0.4, 0.14, -0.02)]), 24, 0.028, 10),
      // compressor housing: inlet bell + shroud + diffuser wall, cut open
      compHousing: latheX([[0.56, -2.75], [0.6, -2.7], [0.6, -2.1], [0.5, -1.85], [0.47, CW.x0], [0.66, -1.12], [0.92, -1.1], [1.05, -1.02], [1.05, -0.96], [0.66, -0.96]], true),
      // turbine housing: shroud + outlet flange, cut open
      turbHousing: latheX([[0.74, 0.98], [1.05, 1.0], [1.05, 1.06], [0.62, 1.1], [0.5, TW.x1], [0.5, 1.95], [0.62, 2.0], [0.62, 2.1], [0.52, 2.12], [0.52, 2.6]], true),
      compVolute: varTube(COMP_VOL, (t) => lerp(0.11, 0.3, t)),
      turbVolute: varTube(TURB_VOL, (t) => lerp(0.32, 0.1, t)),
      icIn: varTube(IC_IN, () => 0.18, 48, 16),
      icOut: varTube(IC_OUT, () => 0.18, 48, 16),
      exIn: varTube(EX_IN, () => 0.28, 32, 16),
      // wastegate: actuator can on a bracket off the compressor housing, rod to the turbine-side lever
      wgCan: new THREE.CylinderGeometry(0.26, 0.26, 0.22, 32).rotateX(Math.PI / 2).translate(-0.55, -1.1, 0.75),
      wgRod: new THREE.CylinderGeometry(0.022, 0.022, 1.6, 12).rotateZ(Math.PI / 2).translate(0.25, -1.1, 0.75),
      wgLever: new THREE.BoxGeometry(0.06, 0.34, 0.06).translate(1.06, -1.0, 0.75),
      icFins: Array.from({ length: 17 }, (_, i) => new THREE.BoxGeometry(0.018, IC.h * 0.86, IC.d * 0.96).translate(IC.c.x - IC.w / 2 + 0.12 + (i * (IC.w - 0.24)) / 16, IC.c.y, IC.c.z)),
    };
  }, []);

  const hot = highlight === "hot" ? 1 : 0;
  const cold = highlight === "cold" ? 1 : 0;
  const glow = new THREE.Color("#ff5a1f");
  const icePulse = 0.25 + 0.75 * boost;

  const particles = (path: THREE.CurvePath<THREE.Vector3>, speed: number, vis: number, color: string, size: number) =>
    vis <= 0.01
      ? null
      : Array.from({ length: N_PARTICLES }, (_, i) => {
          const u = (((i / N_PARTICLES + flowT * speed) % 1) + 1) % 1;
          const p = path.getPointAt(u);
          const fade = Math.min(1, u * 8, (1 - u) * 8);
          return (
            <mesh key={i} position={p} scale={size * (0.6 + 0.4 * fade)}>
              <sphereGeometry args={[1, 12, 10]} />
              <meshBasicMaterial color={color} transparent opacity={vis * fade} depthWrite={false} />
            </mesh>
          );
        });

  return (
    <group>
      {/* rotor: compressor wheel, shaft, turbine wheel */}
      <group rotation={[angle, 0, 0]}>
        <mesh geometry={geo.compHub}><meshStandardMaterial color="#cfd6de" metalness={0.55} roughness={0.32} /></mesh>
        {Array.from({ length: 6 }, (_, i) => (
          <group key={i} rotation={[(i * Math.PI * 2) / 6, 0, 0]}>
            <mesh geometry={geo.compMain}><meshStandardMaterial color="#dfe5ec" metalness={0.5} roughness={0.28} emissive={C3.cold} emissiveIntensity={0.25 * cold} side={THREE.DoubleSide} /></mesh>
            <mesh geometry={geo.compSplit} rotation={[Math.PI / 6, 0, 0]}><meshStandardMaterial color="#d3dae2" metalness={0.5} roughness={0.3} side={THREE.DoubleSide} /></mesh>
          </group>
        ))}
        <mesh geometry={geo.nut}><meshStandardMaterial color="#9aa3ad" metalness={0.7} roughness={0.35} /></mesh>
        <mesh geometry={geo.shaft}><meshStandardMaterial color="#b9c0c8" metalness={0.8} roughness={0.22} /></mesh>
        <mesh geometry={geo.thrust}><meshStandardMaterial color="#b07a3a" metalness={0.6} roughness={0.4} /></mesh>
        <mesh geometry={geo.turbHub}><meshStandardMaterial color="#5b5550" metalness={0.6} roughness={0.45} emissive={glow} emissiveIntensity={0.55 * heat} /></mesh>
        {Array.from({ length: 11 }, (_, i) => (
          <mesh key={i} geometry={geo.turb} rotation={[(i * Math.PI * 2) / 11, 0, 0]}>
            <meshStandardMaterial color="#6a625b" metalness={0.6} roughness={0.42} emissive={glow} emissiveIntensity={0.7 * heat} side={THREE.DoubleSide} />
          </mesh>
        ))}
      </group>

      {/* journal bearings (static) */}
      <mesh geometry={geo.bearing} position={[-0.42, 0, 0]}><meshStandardMaterial color="#c08a45" metalness={0.6} roughness={0.35} /></mesh>
      <mesh geometry={geo.bearing} position={[0.42, 0, 0]}><meshStandardMaterial color="#c08a45" metalness={0.6} roughness={0.35} /></mesh>

      {/* bearing housing + oil */}
      <mesh geometry={geo.chra}><meshStandardMaterial color="#7d8692" metalness={0.45} roughness={0.55} side={THREE.DoubleSide} /></mesh>
      <mesh geometry={geo.oilIn}><meshStandardMaterial color="#7d8692" metalness={0.45} roughness={0.55} /></mesh>
      <mesh geometry={geo.oilDrain}><meshStandardMaterial color="#7d8692" metalness={0.45} roughness={0.55} /></mesh>
      <mesh geometry={geo.oilGallery}><meshStandardMaterial color="#d99a1e" emissive="#f5b400" emissiveIntensity={highlight === "oil" ? 0.8 : 0.15} /></mesh>
      <mesh geometry={geo.oilGallery2}><meshStandardMaterial color="#d99a1e" emissive="#f5b400" emissiveIntensity={highlight === "oil" ? 0.8 : 0.15} /></mesh>

      {/* cold side housings */}
      <mesh geometry={geo.compHousing}><meshStandardMaterial color="#c3ccd6" metalness={0.35} roughness={0.5} side={THREE.DoubleSide} /></mesh>
      <mesh geometry={geo.compVolute}>
        <meshPhysicalMaterial color="#8fbdf2" transparent opacity={0.32 + 0.25 * boost} roughness={0.2} metalness={0.1} emissive={C3.cold} emissiveIntensity={0.35 * icePulse * (0.4 + cold)} depthWrite={false} side={THREE.DoubleSide} />
      </mesh>

      {/* hot side housings */}
      <mesh geometry={geo.turbHousing}><meshStandardMaterial color="#6e6258" metalness={0.4} roughness={0.6} emissive={glow} emissiveIntensity={0.3 * heat} side={THREE.DoubleSide} /></mesh>
      <mesh geometry={geo.turbVolute}>
        <meshPhysicalMaterial color="#f0a07a" transparent opacity={0.3 + 0.2 * heat} roughness={0.3} metalness={0.1} emissive={glow} emissiveIntensity={0.5 * heat * (0.6 + 0.4 * hot)} depthWrite={false} side={THREE.DoubleSide} />
      </mesh>
      <mesh geometry={geo.exIn}><meshStandardMaterial color="#6e6258" metalness={0.4} roughness={0.6} emissive={glow} emissiveIntensity={0.25 * heat} /></mesh>

      {/* wastegate */}
      <mesh geometry={geo.wgCan}><meshStandardMaterial color="#3d4a5c" metalness={0.5} roughness={0.4} emissive="#16a34a" emissiveIntensity={highlight === "wastegate" ? 0.6 : 0} /></mesh>
      <mesh geometry={geo.wgRod}><meshStandardMaterial color="#a9b1ba" metalness={0.8} roughness={0.25} /></mesh>
      <mesh geometry={geo.wgLever}><meshStandardMaterial color="#a9b1ba" metalness={0.8} roughness={0.25} /></mesh>

      {/* intercooler path */}
      <mesh geometry={geo.icIn}><meshStandardMaterial color="#9fb4c9" metalness={0.5} roughness={0.35} emissive={C3.cold} emissiveIntensity={0.25 * boost} /></mesh>
      <mesh geometry={geo.icOut}><meshStandardMaterial color="#9fb4c9" metalness={0.5} roughness={0.35} /></mesh>
      <mesh position={IC.c}>
        <boxGeometry args={[IC.w, IC.h, IC.d]} />
        <meshPhysicalMaterial color="#a8c8ea" transparent opacity={0.28 + 0.2 * boost} roughness={0.25} depthWrite={false} />
      </mesh>
      {[-1, 1].map((s) => (
        <mesh key={s} position={[IC.c.x + s * (IC.w / 2 + 0.05), IC.c.y, IC.c.z]}>
          <boxGeometry args={[0.1, IC.h + 0.12, IC.d + 0.1]} />
          <meshStandardMaterial color="#8796a8" metalness={0.5} roughness={0.4} />
        </mesh>
      ))}
      {geo.icFins.map((g, i) => (
        <mesh key={i} geometry={g}><meshStandardMaterial color="#c7d3df" metalness={0.6} roughness={0.3} emissive={C3.cold} emissiveIntensity={0.2 * boost} /></mesh>
      ))}

      {/* gas streams */}
      {particles(HOT_PATH, 0.22, hotFlow, "#ff6a2a", 0.06)}
      {particles(COLD_PATH, 0.12, coldFlow, "#2a7de1", 0.055)}
    </group>
  );
};

