"""Оверлей-эффекты шоукейса (PNG-секвенция -> .mov с альфой).

Режимы:
  heart    — пульс-сердечко CTA у правого края (soft gold)
  logoshine— вордмарк O·TIZIM с проходящим золотым бликом (7с луп)
  counter  — цифра докручивается до цели (slot-machine) + суффикс

  python scripts/make_overlay_fx.py --mode heart --out assets/mocks/fx-heart.mov
"""
from __future__ import annotations

import argparse
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter

PROJECT = Path(__file__).resolve().parent.parent
FFMPEG = PROJECT / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"
FONTS = PROJECT / "assets" / "fonts"
W, H, FPS = 1080, 1920, 30
GOLD = (232, 200, 74)
WHITE = (242, 240, 235)


def font(size: int, name: str = "Montserrat-Black.ttf") -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def blank() -> Image.Image:
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def heart_frames(dur: float) -> list[Image.Image]:
    """Пульсирующее сердечко у правого края (над столбиком кнопок IG)."""
    cx, cy, base = 985, 1115, 34
    n = int(dur * FPS)
    frames = []
    for i in range(n):
        t = i / FPS
        # fade in/out по альфе, пульс 2 удара/сек
        a = min(1.0, t / 0.25, (dur - t) / 0.3)
        s = 1.0 + 0.20 * max(0.0, math.sin(t * math.tau * 1.6)) ** 2
        r = base * s
        im = blank()
        d = ImageDraw.Draw(im)
        # сердце из двух кругов и треугольника
        col = (*GOLD, int(235 * a))
        d.ellipse([cx - r, cy - r * 0.9, cx, cy + r * 0.1], fill=col)
        d.ellipse([cx, cy - r * 0.9, cx + r, cy + r * 0.1], fill=col)
        d.polygon([(cx - r, cy - r * 0.25), (cx + r, cy - r * 0.25), (cx, cy + r)], fill=col)
        glow = im.filter(ImageFilter.GaussianBlur(6))
        frames.append(Image.alpha_composite(glow, im))
    return frames


def logoshine_frames(dur: float) -> list[Image.Image]:
    """O·TIZIM вверху справа, раз в цикл — золотой блик слева направо."""
    text = "O·TIZIM"
    f = font(34, "Montserrat-ExtraBold.ttf")
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    bb = probe.textbbox((0, 0), text, font=f)
    tw = bb[2] - bb[0]
    x, y = W - 52 - tw, 62
    n = int(dur * FPS)
    frames = []
    for i in range(n):
        t = i / FPS
        im = blank()
        d = ImageDraw.Draw(im)
        # матовое стекло: едва заметная плашка + тонкий текст-призрак
        d.rounded_rectangle([x - 18, y - 12, x + tw + 18, y + 44], radius=12,
                            fill=(255, 255, 255, 16), outline=(255, 255, 255, 34), width=1)
        d.text((x, y), text, font=f, fill=(*WHITE, 96))
        # блик: полоса 90px проходит по тексту за 1.1с в начале каждого 7с-цикла
        ph = (t % 7.0) / 1.4
        if ph <= 1.0:
            band_x = x - 90 + ph * (tw + 180)
            gold_txt = blank()
            ImageDraw.Draw(gold_txt).text((x, y), text, font=f, fill=(*GOLD, 130))
            mask = Image.new("L", (W, H), 0)
            ImageDraw.Draw(mask).rectangle([band_x, y - 10, band_x + 90, y + 70], fill=255)
            mask = mask.filter(ImageFilter.GaussianBlur(18))
            im.paste(gold_txt, (0, 0), Image.composite(gold_txt.split()[3], Image.new("L", (W, H), 0), mask))
        frames.append(im)
    return frames


def counter_frames(target: str, suffix: str, size: int, hold: float) -> list[Image.Image]:
    """Цифра крутится 9->target с тиками, суффикс статичен. Центр окна LUX."""
    f_big = font(size)
    f_suf = font(int(size * 0.42))
    cy = 720  # верхняя треть окна LUX — не на лице
    frames = []
    digits = [str(d) for d in range(9, int(target) - 1, -1)]
    seq = []
    for d in digits[:-1]:
        seq += [d] * 2                       # прокрутка
    seq += [digits[-1]] * 3                  # остановка
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    sw = probe.textbbox((0, 0), " " + suffix, font=f_suf)[2]
    for k, d in enumerate(seq + [digits[-1]] * int(hold * FPS)):
        im = blank()
        dr = ImageDraw.Draw(im)
        pop = 1.28 if k == len(seq) - 3 else 1.0
        fb = font(int(size * pop)) if pop != 1.0 else f_big
        dw = dr.textbbox((0, 0), d, font=fb)[2]
        total = dw + sw
        x0 = (W - total) // 2
        blur = k < len(seq) - 3
        col = (*GOLD, 255)
        dr.text((x0, cy), d, font=fb, fill=col, anchor="lm")
        dr.text((x0 + dw, cy + size * 0.12), " " + suffix, font=f_suf, fill=(*WHITE, 255), anchor="lm")
        if blur:
            im = im.filter(ImageFilter.GaussianBlur(2))
        frames.append(im)
    return frames


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", required=True, choices=["heart", "logoshine", "counter"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--dur", type=float, default=2.0)
    ap.add_argument("--target", default="3")
    ap.add_argument("--suffix", default="DAQIQA")
    ap.add_argument("--size", type=int, default=150)
    ap.add_argument("--hold", type=float, default=0.8)
    args = ap.parse_args()

    if args.mode == "heart":
        frames = heart_frames(args.dur)
    elif args.mode == "logoshine":
        frames = logoshine_frames(args.dur)
    else:
        frames = counter_frames(args.target, args.suffix, args.size, args.hold)

    out = Path(args.out).with_suffix(".mov")
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="fx_"))
    try:
        for i, fr in enumerate(frames):
            fr.save(tmp / f"f{i:04d}.png")
        r = subprocess.run([str(FFMPEG), "-y", "-v", "error", "-framerate", str(FPS),
                            "-i", str(tmp / "f%04d.png"), "-c:v", "png", str(out)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stderr[-1500:], file=sys.stderr)
            sys.exit("fx failed")
        print(f"OK {out} frames={len(frames)} dur={len(frames)/FPS:.2f}s")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
