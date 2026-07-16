"""Пробные кадры шрифт-системы для монтаж-первого формата.
Один и тот же узбекский текст, разные заголовочные шрифты + рукописный акцент.
  python scripts/make_font_samples.py
"""
from __future__ import annotations
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

PROJECT = Path(__file__).resolve().parent.parent
FONTS = PROJECT / "assets" / "fonts"
OUT = PROJECT / "shorts" / "font-samples"
W, H = 720, 1280
GOLD = (232, 200, 74)
WHITE = (242, 240, 235)
DIM = (150, 143, 130)


def f(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def bg() -> Image.Image:
    im = Image.new("RGB", (W, H), (14, 12, 9))
    px = im.load()
    for y in range(H):
        base = 10 + int(14 * (1 - abs(y - H * 0.55) / H))
        for x in range(W):
            vig = 1 - 0.6 * (((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2)
            v = max(6, int(base * max(0.35, vig)))
            px[x, y] = (v + 4, v + 2, v - 2 if v > 2 else 0)
    return im


def line_width(draw, segs) -> int:
    return sum(draw.textlength(t, font=fn) for t, fn, _ in segs)


def draw_center(layer, y, segs):
    d = ImageDraw.Draw(layer)
    total = line_width(d, segs)
    x = (W - total) / 2
    for t, fn, col in segs:
        d.text((x, y), t, font=fn, fill=(*col, 255), anchor="lm")
        x += d.textlength(t, font=fn)


def compose(display_font, label, handwritten=True):
    base = bg()
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    draw_center(layer, 250, [("ENG KATTA", display_font, WHITE)])
    draw_center(layer, 250 + int(display_font.size * 1.02), [("YOLG'ON", display_font, GOLD)])

    body = f("Montserrat-ExtraBold.ttf", 40)
    draw_center(layer, 720, [("«hammasi ", body, WHITE),
                             ("oson", body, GOLD),
                             (" bo'ladi»", body, WHITE)])

    if handwritten:
        acc = f("Caveat-Bold.ttf", 88)
        draw_center(layer, 900, [("...rostmi?", acc, GOLD)])
    else:
        acc = f("Montserrat-Black.ttf", 46)
        draw_center(layer, 900, [("ROSTMI?", acc, GOLD)])

    alpha = layer.split()[3]
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.putalpha(alpha)
    shadow = shadow.filter(ImageFilter.GaussianBlur(7))
    base.paste(shadow, (0, 6), shadow)
    base.paste(layer, (0, 0), layer)

    lab = ImageDraw.Draw(base)
    lab.text((W / 2, 1210), label, font=f("Montserrat-ExtraBold.ttf", 22),
             fill=DIM, anchor="mm")
    return base


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    variants = [
        (f("Anton-Regular.ttf", 118), "A - Anton + Caveat", True, "sample-A.png"),
        (f("BebasNeue-Regular.ttf", 150), "B - Bebas Neue + Caveat", True, "sample-B.png"),
        (f("Anton-Regular.ttf", 118), "C - Anton, bez rukopisnogo (strogo)", False, "sample-C.png"),
    ]
    for df, label, hw, fn in variants:
        img = compose(df, label, hw)
        img.save(OUT / fn)
        print("OK", OUT / fn)


if __name__ == "__main__":
    main()
