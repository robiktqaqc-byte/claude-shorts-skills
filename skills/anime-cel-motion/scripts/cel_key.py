#!/usr/bin/env python3
"""Cut a cel (one object drawn on a flat green or blue background) out to a transparent PNG.

Gemini rarely gives a perfectly flat #00FF00, so the key colour is measured from the image border, the edge is
soft, and the green fringe is removed (despill).

Examples:
  python cel_key.py frames/05k.png --out cels/05k_cut.png
  python cel_key.py frames/05k.png --preview      # also writes 05k_key_check.jpg on a checkerboard
"""
import argparse
from pathlib import Path

try:  # so that --help works before the packages are installed
    import cv2
    import numpy as np
except ImportError:
    cv2 = np = None


def key_rgb(img, tol=1.0):
    """RGB uint8/float image -> RGBA float32 (0-255), background removed."""
    img = img.astype(np.float32)
    h, w = img.shape[:2]
    b = max(4, min(h, w) // 60)
    border = np.concatenate([img[:b].reshape(-1, 3), img[-b:].reshape(-1, 3),
                             img[:, :b].reshape(-1, 3), img[:, -b:].reshape(-1, 3)])
    key = np.median(border, axis=0)
    ycc = cv2.cvtColor(img.astype(np.uint8), cv2.COLOR_RGB2YCrCb).astype(np.float32)
    kycc = cv2.cvtColor(key.reshape(1, 1, 3).astype(np.uint8), cv2.COLOR_RGB2YCrCb).astype(np.float32)[0, 0]
    d = np.hypot(ycc[..., 1] - kycc[1], ycc[..., 2] - kycc[2])
    lo, hi = 14 * tol, 34 * tol
    alpha = np.clip((d - lo) / (hi - lo), 0, 1)
    alpha = cv2.medianBlur((alpha * 255).astype(np.uint8), 3).astype(np.float32) / 255
    # despill only near the edge (green herbs inside the object keep their colour): pull the key's strongest
    # channel down to the other two
    ch = int(np.argmax(key))
    others = [c for c in range(3) if c != ch]
    limit = np.maximum(img[..., others[0]], img[..., others[1]])
    solid = cv2.erode((alpha > 0.98).astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
    out = img.copy()
    out[..., ch] = np.where(solid, img[..., ch], np.minimum(img[..., ch], limit))
    return np.dstack([out, alpha * 255])


def checker(h, w, s=24):
    yy, xx = np.mgrid[0:h, 0:w]
    c = ((yy // s + xx // s) % 2).astype(np.float32)
    return np.dstack([180 + 50 * c] * 3)


def main():
    ap = argparse.ArgumentParser(description="Cut an object drawn on a flat green/blue background out to a "
                                             "transparent PNG.")
    ap.add_argument("image", help="the cel image (object on a flat green or blue background)")
    ap.add_argument("--out", default=None, help="output PNG (default: <image>_cut.png)")
    ap.add_argument("--tol", type=float, default=1.0, help="key tolerance: higher removes more (0.6-1.6)")
    ap.add_argument("--preview", action="store_true", help="also write a check image on a checkerboard")
    args = ap.parse_args()
    if cv2 is None:
        raise SystemExit("needs OpenCV and numpy: pip install opencv-python-headless numpy")

    src = Path(args.image)
    img = cv2.cvtColor(cv2.imread(str(src)), cv2.COLOR_BGR2RGB)
    rgba = key_rgb(img, args.tol)
    out = Path(args.out) if args.out else src.with_name(src.stem + "_cut.png")
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), cv2.cvtColor(np.clip(rgba, 0, 255).astype(np.uint8), cv2.COLOR_RGBA2BGRA))
    print("wrote", out)
    if args.preview:
        a = rgba[..., 3:4] / 255
        prev = rgba[..., :3] * a + checker(*img.shape[:2]) * (1 - a)
        p = src.with_name(src.stem + "_key_check.jpg")
        cv2.imwrite(str(p), cv2.cvtColor(prev.astype(np.uint8), cv2.COLOR_RGB2BGR))
        print("wrote", p)


if __name__ == "__main__":
    main()
