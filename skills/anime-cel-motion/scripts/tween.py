"""In-betweens between two drawings, and the masked "cooking" change from one drawing to another.

Used by cel_render.py; can also be run on two images to look at the in-betweens:

  python tween.py a.png b.png --out tween_strip.jpg --n 6
  python tween.py raw.png cooked.png --mode cook --spread edges --out cook_strip.jpg

Modes:
  flow      optical flow: shapes travel from drawing A to drawing B (a knife moving, a pour, a hand closing),
            so the in-betweens look drawn, not like a double exposure
  dissolve  a plain cross-fade
  cook      B spreads over A from a direction with a ragged front: browning, a sauce spreading, colour change
"""
import argparse
import math

try:  # so that --help works before the packages are installed
    import cv2
    import numpy as np
except ImportError:
    cv2 = np = None

FLOW_W = 540  # optical flow is computed at this width and scaled up


def smoothstep(e0, e1, x):
    x = np.clip((x - e0) / max(e1 - e0, 1e-6), 0.0, 1.0)
    return x * x * (3 - 2 * x)


class FlowPair:
    """Optical flow both ways between two same-size RGB float images, for in-betweens at any q (0-1)."""

    def __init__(self, a, b):
        self.a, self.b = a, b
        h, w = a.shape[:2]
        sw = min(FLOW_W, w)
        sh = round(sw * h / w)
        ga = cv2.resize(cv2.cvtColor(a.astype(np.uint8), cv2.COLOR_RGB2GRAY), (sw, sh), interpolation=cv2.INTER_AREA)
        gb = cv2.resize(cv2.cvtColor(b.astype(np.uint8), cv2.COLOR_RGB2GRAY), (sw, sh), interpolation=cv2.INTER_AREA)
        dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
        fab = dis.calc(ga, gb, None)
        fba = dis.calc(gb, ga, None)
        k = w / sw
        self.fab = cv2.resize(fab, (w, h)) * k
        self.fba = cv2.resize(fba, (w, h)) * k
        self.xx, self.yy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))

    def at(self, q):
        if q <= 0.001:
            return self.a
        if q >= 0.999:
            return self.b
        # backward warps: each pixel of the in-between looks up where it came from in A and where it goes in B
        wa = cv2.remap(self.a, self.xx - q * self.fab[..., 0], self.yy - q * self.fab[..., 1], cv2.INTER_LINEAR,
                       borderMode=cv2.BORDER_REFLECT)
        wb = cv2.remap(self.b, self.xx - (1 - q) * self.fba[..., 0], self.yy - (1 - q) * self.fba[..., 1],
                       cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        return wa * (1 - q) + wb * q


def spread_field(h, w, spread, region=None, seed=0):
    """0-1 field: where the change arrives first (0) and last (1), with a ragged front.
    Returns (field, inside): inside is 1 in the region (feathered), 0 outside."""
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    x, y = np.broadcast_to(x, (h, w)), np.broadcast_to(y, (h, w))
    inside = np.ones((h, w), np.float32)
    if region:
        x0, y0, x1, y1 = region
        fe = 0.02
        inside = (smoothstep(x0 - fe, x0 + fe, x) * (1 - smoothstep(x1 - fe, x1 + fe, x))
                  * smoothstep(y0 - fe, y0 + fe, y) * (1 - smoothstep(y1 - fe, y1 + fe, y)))
        x0, y0, x1, y1 = region
        x = np.clip((x - x0) / max(x1 - x0, 1e-3), 0, 1)
        y = np.clip((y - y0) / max(y1 - y0, 1e-3), 0, 1)
    if spread == "bottom":
        f = 1 - y
    elif spread == "top":
        f = y
    elif spread == "left":
        f = x
    elif spread == "right":
        f = 1 - x
    elif spread == "center":
        f = np.hypot(x - 0.5, y - 0.5) / 0.7071
    else:  # edges: from the outline inward
        f = 1 - np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y)) * 2
    rng = np.random.default_rng(seed)
    g = rng.random((max(2, h // 40), max(2, w // 40))).astype(np.float32)
    n = cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)
    f = f * 0.75 + n * 0.25
    return (f - f.min()) / max(float(f.max() - f.min()), 1e-6), inside


def cook(a, b, field, q, front_glow=0.25):
    """B spreads over A as q goes 0 -> 1 inside the region (a plain dissolve outside it); the front glows (heat).
    field is what spread_field returns."""
    field, inside = field
    m = 1 - smoothstep(q * 1.15 - 0.12, q * 1.15, field)  # 1 where cooked
    edge = m * (1 - m) * 4 * inside * front_glow if 0.02 < q < 0.98 else None
    m = (m * inside + q * (1 - inside))[..., None]
    out = a * (1 - m) + b * m
    if edge is not None:
        out = out + edge[..., None] * (np.float32([255, 220, 160]) - out)
    return out


def main():
    ap = argparse.ArgumentParser(description="Make in-betweens of two drawings and save them as one strip image.")
    ap.add_argument("a", help="first drawing")
    ap.add_argument("b", help="second drawing (same framing)")
    ap.add_argument("--mode", choices=["flow", "dissolve", "cook"], default="flow")
    ap.add_argument("--spread", default="edges", help="cook only: edges, bottom, top, left, right, center")
    ap.add_argument("--n", type=int, default=6, help="number of frames in the strip, A and B included")
    ap.add_argument("--out", default="tween_strip.jpg")
    args = ap.parse_args()
    if cv2 is None:
        raise SystemExit("needs OpenCV and numpy: pip install opencv-python-headless numpy")

    a = cv2.cvtColor(cv2.imread(args.a), cv2.COLOR_BGR2RGB).astype(np.float32)
    b = cv2.cvtColor(cv2.imread(args.b), cv2.COLOR_BGR2RGB).astype(np.float32)
    b = cv2.resize(b, (a.shape[1], a.shape[0]), interpolation=cv2.INTER_AREA)
    pair = FlowPair(a, b) if args.mode == "flow" else None
    field = spread_field(a.shape[0], a.shape[1], args.spread) if args.mode == "cook" else None
    tiles = []
    for k in range(args.n):
        q = k / max(1, args.n - 1)
        if pair:
            f = pair.at(q)
        elif field is not None:
            f = cook(a, b, field, q)
        else:
            f = a * (1 - q) + b * q
        th = 480
        tiles.append(cv2.resize(np.clip(f, 0, 255).astype(np.uint8), (round(th * a.shape[1] / a.shape[0]), th)))
    strip = cv2.cvtColor(np.concatenate(tiles, axis=1), cv2.COLOR_RGB2BGR)
    cv2.imwrite(args.out, strip)
    print("wrote", args.out)


if __name__ == "__main__":
    main()
