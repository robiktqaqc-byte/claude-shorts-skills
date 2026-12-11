#!/usr/bin/env python3
"""Crop an image to the aspect ratio of the video, around a focus point, ready to upload to Google Flow as a frame.

Uploading a 16:9 image to a 9:16 video makes Flow invent the missing top and bottom, which is where most broken
clips come from. Cropping first keeps every pixel of the frame from the user's own image.

Example:
    python prep_frame.py mie.jpg --aspect 9:16 --focus 0.48,0.5
"""
import argparse
from pathlib import Path

SIZES = {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080), "4:5": (1080, 1350)}


def parse_focus(text):
    try:
        x, y = (float(v) for v in text.split(","))
    except ValueError:
        raise argparse.ArgumentTypeError("focus must be two fractions like 0.5,0.4")
    if not (0 <= x <= 1 and 0 <= y <= 1):
        raise argparse.ArgumentTypeError("focus values must be between 0 and 1")
    return x, y


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image", type=Path, help="source image (jpg, png, webp)")
    ap.add_argument("--aspect", choices=sorted(SIZES), default="9:16", help="video aspect ratio (default 9:16)")
    ap.add_argument("--focus", type=parse_focus, default=(0.5, 0.5),
                    help="centre of the subject as x,y fractions of the image, 0,0 = top left (default 0.5,0.5)")
    ap.add_argument("--out", type=Path, help="output file (default <name>_<aspect>.jpg next to the image)")
    args = ap.parse_args()

    from PIL import Image  # optional package, imported after --help works

    out_w, out_h = SIZES[args.aspect]
    im = Image.open(args.image).convert("RGB")
    w, h = im.size
    target = out_w / out_h
    if w / h > target:
        cw, ch = round(h * target), h
    else:
        cw, ch = w, round(w / target)
    fx, fy = args.focus
    x = min(max(round(fx * w - cw / 2), 0), w - cw)
    y = min(max(round(fy * h - ch / 2), 0), h - ch)
    frame = im.crop((x, y, x + cw, y + ch))
    if cw < out_w:
        print(f"note: the crop is {cw}x{ch}, smaller than {out_w}x{out_h}; it is upscaled, detail may soften")
    frame = frame.resize((out_w, out_h), Image.LANCZOS)

    out = args.out or args.image.with_name(f"{args.image.stem}_{args.aspect.replace(':', 'x')}.jpg")
    frame.save(out, quality=95)
    print(f"{out}  ({out_w}x{out_h}, crop box x={x} y={y} w={cw} h={ch} of {w}x{h})")


if __name__ == "__main__":
    main()
