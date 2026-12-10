#!/usr/bin/env python3
"""Build the audio for the TurbochargerReels composition.

Writes into public/turbo/ (next to this engine):
  vo_s1.mp3 .. vo_s5.mp3   Indonesian voiceover, one file per scene (edge-tts)
  vo.json                  per-scene offsets, durations and word timings (drives vo_sync + captions)
  sfx_*.wav                whoosh, pop, spool, ding, tick (synthesised here, no samples)
  bgm.wav                  60 s music bed (synthesised here, no samples)

Usage:
  python scripts/turbo_audio.py                 # everything
  python scripts/turbo_audio.py --skip-vo       # only SFX + BGM (no network)
  python scripts/turbo_audio.py --voice id-ID-GadisNeural --rate +5%

Needs: numpy; edge-tts for the voiceover (pip install edge-tts); ffprobe (optional, for exact mp3 lengths).
Behind a TLS-inspecting proxy, set SSL_CERT_FILE to its CA bundle.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import wave
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent
SR = 44100

# Scene windows come from REMOTION_SPEC (seconds). The voiceover of each scene starts VO_LEAD s after the cut.
SCENES = [
    (1, 0, 8, "Turbo berputar lebih dari seratus lima puluh ribu RPM, mengubah gas buang jadi tenaga ekstra."),
    (2, 8, 22, "Di sisi panas, gas buang bersuhu enam ratus sampai sembilan ratus derajat masuk ke rumah turbin, "
               "menghantam roda turbin, lalu memutar poros tengah."),
    (3, 22, 38, "Poros yang sama memutar roda kompresor di sisi dingin. Udara masuk, dimampatkan hingga satu sampai "
                "dua bar, lalu didinginkan di intercooler sebelum masuk ke mesin."),
    (4, 38, 50, "Udara yang lebih padat membawa lebih banyak oksigen. Pembakaran lebih kuat, tenaga naik tiga puluh "
                "sampai lima puluh persen dibanding mesin tanpa turbo."),
    (5, 50, 60, "Rawat turbomu: pakai oli bersih, beri waktu cool down sebelum mesin dimatikan, dan pastikan "
                "wastegate bekerja aman."),
]
VO_LEAD = 0.35
TAIL_GAP = 0.4  # keep this much silence before the next cut


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Build voiceover, SFX and BGM for TurbochargerReels into public/turbo/.")
    p.add_argument("--out", type=Path, default=ENGINE / "public" / "turbo", help="output folder (default: public/turbo)")
    p.add_argument("--voice", default="id-ID-ArdiNeural", help="edge-tts voice (default: id-ID-ArdiNeural)")
    p.add_argument("--rate", default="+0%", help="speaking rate for edge-tts, e.g. +8%% (default: +0%%)")
    p.add_argument("--skip-vo", action="store_true", help="do not call edge-tts; build SFX and BGM only")
    return p.parse_args()


# ---------------------------------------------------------------- voiceover
def _patch_ca() -> None:
    ca = os.environ.get("SSL_CERT_FILE")
    if ca and Path(ca).is_file():
        import certifi  # edge-tts builds its SSL context from certifi

        certifi.where = lambda: ca  # type: ignore[assignment]


def _mp3_seconds(path: Path) -> float | None:
    probe = shutil.which("ffprobe")
    if not probe:
        return None
    r = subprocess.run([probe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, encoding="utf-8")
    try:
        return float(r.stdout.strip())
    except ValueError:
        return None


def build_vo(out: Path, voice: str, rate: str) -> dict:
    _patch_ca()
    import asyncio

    import edge_tts

    async def one(text: str, dst: Path) -> list[dict]:
        com = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary",
                                   proxy=os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy"))
        words: list[dict] = []
        with dst.open("wb") as f:
            async for ch in com.stream():
                if ch["type"] == "audio":
                    f.write(ch["data"])
                elif ch["type"] == "WordBoundary":
                    start = ch["offset"] / 1e7
                    words.append({"text": ch["text"], "start": round(start, 3),
                                  "end": round(start + ch["duration"] / 1e7, 3)})
        return words

    scenes = []
    for s, t0, t1, text in SCENES:
        dst = out / f"vo_s{s}.mp3"
        words = asyncio.run(one(text, dst))
        dur = _mp3_seconds(dst) or (words[-1]["end"] + 0.2 if words else 0.0)
        room = (t1 - t0) - VO_LEAD - TAIL_GAP
        flag = "OK" if dur <= room else f"TOO LONG by {dur - room:.2f}s (try --rate +10%)"
        print(f"  scene {s}: {dur:5.2f}s of {room:5.2f}s  {flag}")
        scenes.append({"s": s, "file": f"turbo/{dst.name}", "start": t0 + VO_LEAD, "duration": round(dur, 3),
                       "text": text, "words": words})
    return {"voice": voice, "rate": rate, "lead": VO_LEAD, "scenes": scenes}


# ---------------------------------------------------------------- synth helpers
def _write_wav(path: Path, x, np) -> None:
    x = np.clip(x, -1.0, 1.0)
    if x.ndim == 1:
        x = np.stack([x, x], axis=1)
    pcm = (x * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def _env(n: int, a: float, r: float, np):
    """attack/release envelope in seconds over n samples."""
    e = np.ones(n)
    na, nr = max(1, int(a * SR)), max(1, int(r * SR))
    e[:na] = np.linspace(0, 1, na)
    e[-nr:] *= np.linspace(1, 0, nr) ** 2
    return e


def _lowpass(x, cutoff, np):
    """one-pole low-pass; cutoff may be an array (per sample)."""
    c = np.broadcast_to(np.asarray(cutoff, dtype=float), x.shape)
    a = 1 - np.exp(-2 * np.pi * c / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc += a[i] * (x[i] - acc)
        y[i] = acc
    return y


def build_sfx(out: Path, np) -> None:
    rng = np.random.default_rng(7)  # fixed seed: the same files every run

    # whoosh: band of noise sweeping up then down
    n = int(0.6 * SR)
    t = np.arange(n) / SR
    sweep = 400 + 5000 * np.sin(np.pi * t / t[-1]) ** 2
    nz = rng.standard_normal(n)
    w = _lowpass(nz, sweep, np) - _lowpass(nz, sweep * 0.25, np)
    _write_wav(out / "sfx_whoosh.wav", 0.9 * w / np.abs(w).max() * _env(n, 0.18, 0.35, np), np)

    # pop: short pitched-down sine blip
    n = int(0.18 * SR)
    t = np.arange(n) / SR
    f = 900 * np.exp(-t * 18) + 180
    pop = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 26)
    _write_wav(out / "sfx_pop.wav", 0.8 * pop, np)

    # spool: turbo whine rising 2 s (fundamental + harmonics + a little air)
    n = int(2.2 * SR)
    t = np.arange(n) / SR
    f = 300 + 2600 * (1 - np.exp(-t * 1.6))
    ph = 2 * np.pi * np.cumsum(f) / SR
    tone = 0.55 * np.sin(ph) + 0.25 * np.sin(2 * ph) + 0.1 * np.sin(3.01 * ph)
    air = _lowpass(rng.standard_normal(n), 3000, np) * 0.25
    _write_wav(out / "sfx_spool.wav", 0.5 * (tone + air) * _env(n, 0.3, 0.6, np), np)

    # ding: two bell partials
    n = int(1.2 * SR)
    t = np.arange(n) / SR
    ding = (np.sin(2 * np.pi * 1318.5 * t) + 0.5 * np.sin(2 * np.pi * 2637 * t) * np.exp(-t * 6)) * np.exp(-t * 4)
    _write_wav(out / "sfx_ding.wav", 0.45 * ding * _env(n, 0.003, 0.2, np), np)

    # tick: crisp click for checklist items
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    tick = (np.sin(2 * np.pi * 2200 * t) + 0.6 * np.sin(2 * np.pi * 3300 * t)) * np.exp(-t * 70)
    _write_wav(out / "sfx_tick.wav", 0.7 * tick, np)


def build_bgm(out: Path, np, seconds: float = 60.0) -> None:
    """110 BPM bed: soft kick, closed hat, sub bass and a filtered pad on Am-F-C-G."""
    rng = np.random.default_rng(11)
    n = int(seconds * SR)
    mix = np.zeros(n)
    beat = 60 / 110
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)  # noqa: E731
    chords = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]  # Am F C G
    bass = [45, 41, 48, 43]

    # kick + hat
    kn = int(0.35 * SR)
    kt = np.arange(kn) / SR
    kick = np.sin(2 * np.pi * np.cumsum(50 + 110 * np.exp(-kt * 30)) / SR) * np.exp(-kt * 9)
    hn = int(0.05 * SR)
    hat_src = rng.standard_normal(hn)
    hat = (hat_src - _lowpass(hat_src, 6000, np)) * np.exp(-np.arange(hn) / SR * 90)
    b = 0
    while b * beat < seconds:
        i = int(b * beat * SR)
        mix[i:i + kn] += 0.55 * kick[: max(0, min(kn, n - i))]
        for half in (0.5,):
            j = int((b + half) * beat * SR)
            mix[j:j + hn] += 0.12 * hat[: max(0, min(hn, n - j))]
        b += 1

    # pad + bass, one chord per bar (4 beats)
    bar = 4 * beat
    bn = int(bar * SR)
    bt = np.arange(bn) / SR
    k = 0
    while k * bar < seconds:
        i = int(k * bar * SR)
        m = min(bn, n - i)
        pad = sum(np.sin(2 * np.pi * hz(p) * bt) + 0.3 * np.sin(2 * np.pi * hz(p) * 2.003 * bt) for p in chords[k % 4])
        pad *= _env(bn, 0.4, 0.5, np) * 0.09
        sub = np.sin(2 * np.pi * hz(bass[k % 4]) * bt) * 0.22
        sub *= np.minimum(1, (bt % beat) * 20) * np.exp(-(bt % beat) * 2.5)
        mix[i:i + m] += (pad + sub)[:m]
        k += 1

    mix *= _env(n, 1.5, 3.0, np)
    mix = 0.8 * mix / np.abs(mix).max()
    _write_wav(out / "bgm.wav", mix, np)


def main() -> int:
    args = parse_args()
    import numpy as np  # optional dependency: imported after --help works

    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    print(f"Output: {out}")
    print("SFX ...")
    build_sfx(out, np)
    print("BGM ...")
    build_bgm(out, np)
    if args.skip_vo:
        print("Skipping voiceover (--skip-vo); the composition then shows captions from the scene text.")
        return 0
    print(f"Voiceover ({args.voice}, rate {args.rate}) ...")
    try:
        meta = build_vo(out, args.voice, args.rate)
    except ImportError:
        print("edge-tts is not installed: pip install edge-tts", file=sys.stderr)
        return 1
    (out / "vo.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {out / 'vo.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
