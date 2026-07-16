"""Render a short letter-build clip (PNG sequence → mp4) for overlay in short-01.

Example:
  python scripts/make_letterbuild_clip.py --text "$1500" --color green --out assets/mocks/lb-1500.mp4
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PROJECT = Path(__file__).resolve().parent.parent
FFMPEG = PROJECT / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"
FONTS = PROJECT / "assets" / "fonts"

W, H = 1080, 1920
FPS = 30
CY = 960
COLORS = {
    "green": (80, 255, 80, 255),
    "gold": (255, 212, 0, 255),
    "softgold": (232, 200, 74, 255),  # calm podcast accent #E8C84A
    "white": (242, 240, 235, 255),
    "orange": (255, 140, 0, 255),
}


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / "Montserrat-Black.ttf"), size)


def glyph_w(draw: ImageDraw.ImageDraw, ch: str, f: ImageFont.FreeTypeFont) -> int:
    if ch == " ":
        b = draw.textbbox((0, 0), "0", font=f)
        return int((b[2] - b[0]) * 0.4)
    b = draw.textbbox((0, 0), ch, font=f)
    return b[2] - b[0]


def layout(text: str, f: ImageFont.FreeTypeFont) -> list[tuple[str, int]]:
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    widths = [glyph_w(probe, ch, f) for ch in text]
    total = sum(widths)
    x = (W - total) // 2
    out = []
    for ch, w in zip(text, widths):
        out.append((ch, x))
        x += w
    return out


def render_frame(text: str, n_vis: int, scale_last: float, color: tuple[int, int, int, int], size: int) -> Image.Image:
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    base = font(size)
    glyphs = layout(text, base)
    cy = CY  # позиция задаётся через --cy
    for i, (ch, x) in enumerate(glyphs):
        if i >= n_vis:
            break
        if i == n_vis - 1 and scale_last != 1.0:
            f = font(max(40, int(size * scale_last)))
            slot = glyph_w(d, ch, base)
            d.text((x + slot // 2, cy), ch, font=f, fill=color, anchor="mm")
        else:
            d.text((x, cy), ch, font=base, fill=color, anchor="lm")
    return im


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", required=True)
    ap.add_argument("--color", default="green", choices=list(COLORS))
    ap.add_argument("--size", type=int, default=150)
    ap.add_argument("--per-glyph", type=float, default=0.09, help="seconds per glyph pop")
    ap.add_argument("--hold", type=float, default=0.7, help="hold full word after build")
    ap.add_argument("--out", required=True)
    ap.add_argument("--cy", type=int, default=960, help="вертикальный центр текста")
    args = ap.parse_args()
    global CY
    CY = args.cy

    text = args.text
    color = COLORS[args.color]
    # frames: for each glyph — overshoot then settle
    frames: list[Image.Image] = []
    pop_frames = max(2, int(0.05 * FPS))  # ~1.5 frames at peak
    settle_frames = max(1, int(args.per_glyph * FPS) - pop_frames)

    for i in range(1, len(text) + 1):
        for _ in range(pop_frames):
            frames.append(render_frame(text, i, 1.28, color, args.size))
        for _ in range(max(1, settle_frames)):
            frames.append(render_frame(text, i, 1.0, color, args.size))

    hold_n = max(1, int(args.hold * FPS))
    for _ in range(hold_n):
        frames.append(render_frame(text, len(text), 1.0, color, args.size))

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="lb_"))
    try:
        for i, fr in enumerate(frames):
            fr.save(tmp / f"f{i:04d}.png")
        cmd = [
            str(FFMPEG), "-y", "-v", "error",
            "-framerate", str(FPS),
            "-i", str(tmp / "f%04d.png"),
            "-c:v", "png",  # keep alpha
            "-pix_fmt", "rgba",
            str(out.with_suffix(".mov")) if False else str(out),
        ]
        # Use qtrle/mov or webm for alpha; for simplicity encode png-in-mkv or use overlay-friendly:
        # ffmpeg overlay works with png sequence directly; export as ProRes/png mov
        cmd = [
            str(FFMPEG), "-y", "-v", "error",
            "-framerate", str(FPS),
            "-i", str(tmp / "f%04d.png"),
            "-c:v", "png",
            str(out),  # .mov recommended but .mp4 png may fail — use .mov
        ]
        # Force .mov container for alpha PNG codec
        if out.suffix.lower() != ".mov":
            out = out.with_suffix(".mov")
            cmd[-1] = str(out)
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stderr[-2000:], file=sys.stderr)
            sys.exit("ffmpeg letter-build failed")
        print(f"OK {out} frames={len(frames)} dur={len(frames)/FPS:.2f}s")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
