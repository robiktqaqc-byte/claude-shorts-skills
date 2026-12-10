// TurbochargerReels: REMOTION_SPEC in code. Theme pro_light, 1080x1920 @ 30 fps, 60 s.
export const FPS = 30;
export const W = 1080;
export const H = 1920;
export const DURATION_S = 60;

// safe: [top, bottom, left, right] in px. Every text and diagram stays inside; only the grid and the 3D halo bleed.
export const SAFE = { top: 270, bottom: 670, left: 70, right: 70 } as const;
export const SAFE_BOX = { x: SAFE.left, y: SAFE.top, w: W - SAFE.left - SAFE.right, h: H - SAFE.top - SAFE.bottom }; // 940 x 980

export const C = {
  bg: "#F4F6F9",
  panel: "#FFFFFF",
  ink: "#0F172A",
  sub: "#475569",
  line: "#CBD5E1",
  hot: "#E4572E",
  hotSoft: "#FDE5DC",
  cold: "#2A7DE1",
  coldSoft: "#DCEAFB",
  good: "#16A34A",
  amber: "#F59E0B",
} as const;

export const FONT = "Inter, 'Inter Display', 'Helvetica Neue', Arial, sans-serif";

export type SceneType = "hook_counter" | "diagram_svg" | "compare_bar" | "checklist";
export type SceneSpec = { s: number; t: [number, number]; type: SceneType; main: string; sub: string; anim: string };

export const SCENES: SceneSpec[] = [
  { s: 1, t: [0, 8], type: "hook_counter", main: "150,000+ RPM Boost", sub: "Gas Buang Jadi Tenaga Ekstra", anim: "spring_pop + pulse_ring" },
  { s: 2, t: [8, 22], type: "diagram_svg", main: "Turbin Sisi Panas (600-900°C)", sub: "Exhaust Gas -> Roda Turbin -> Poros Tengah", anim: "flow_stream + shaft_spin" },
  { s: 3, t: [22, 38], type: "diagram_svg", main: "Kompresor Sisi Dingin (1.0-2.0 Bar)", sub: "Udara Masuk -> Dimampatkan -> Intercooler", anim: "impeller_spin + pressure_pulse" },
  { s: 4, t: [38, 50], type: "compare_bar", main: "NA vs Turbo Boost (+30% to +50% HP)", sub: "Densitas Udara Tinggi -> Pembakaran Lebih Kuat", anim: "bar_grow + highlight_delta" },
  { s: 5, t: [50, 60], type: "checklist", main: "Cek Oli & Suhu Turbo", sub: "Oli Bersih + Cool Down + Wastegate Aman", anim: "stagger_check + fade_out" },
];

export const sec = (s: number) => Math.round(s * FPS);
export const arrows = (s: string) => s.replace(/->/g, "→");

// Voiceover timing written by scripts/turbo_audio.py into public/turbo/vo.json
export type VoWord = { text: string; start: number; end: number };
export type VoScene = { s: number; file: string; start: number; duration: number; text: string; words: VoWord[] };
export type VoMeta = { voice: string; rate: string; lead: number; scenes: VoScene[] };
