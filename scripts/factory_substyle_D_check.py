"""D-Stack stress test across varied real phrases (not just the pretty one).
Honest check: does Stack hold up on plain/question phrases, or only on punch?

Writes assets/mocks/dcheck-*.png
"""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
OUT = ROOT / "assets" / "mocks"
from PIL import ImageFont

W, H = 1080, 1920
GOLD = (232, 200, 74)
WHITE = (255, 255, 255)
STROKE = (0, 0, 0)
PAD_B = 350


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


def edge(d, xy, text, fnt, fill, anchor="mm"):
    x, y = xy
    for dx, dy in [(0, 2), (0, 4), (2, 3), (-2, 3), (0, 7), (0, 11)]:
        d.text((x + dx, y + dy), text, font=fnt, fill=STROKE, anchor=anchor)
    d.text((x, y), text, font=fnt, fill=fill, anchor=anchor)


def bg(src_name, darken=0.55):
    src = ROOT / "build" / "check01" / src_name
    im = Image.open(src).convert("RGB")
    iw, ih = im.size
    tr, sr = W / H, iw / ih
    if sr > tr:
        nw = int(ih * tr); im = im.crop(((iw - nw)//2, 0, (iw + nw)//2, ih))
    else:
        nh = int(iw / tr); im = im.crop((0, (ih - nh)//2, iw, (ih + nh)//2))
    im = im.resize((W, H), Image.Resampling.LANCZOS)
    im = Image.blend(im, Image.new("RGB", (W, H), (0, 0, 0)), darken)
    top = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(top)
    for i in range(700):
        y = H - 700 + i
        td.line([(0, y), (W, y)], fill=(0, 0, 0, int(255 * 0.5 * (i/700)**1.4)))
    return Image.alpha_composite(im.convert("RGBA"), top).convert("RGB")


def stack(src, lead, punch, note, out, punch_gold=True):
    im = bg(src)
    d = ImageDraw.Draw(im)
    flead = font("Montserrat-ExtraBold.ttf", 44)
    fpunch = font("Anton-Regular.ttf", 92)
    edge(d, (W//2, H - PAD_B - 72), lead, flead, WHITE)
    edge(d, (W//2, H - PAD_B + 22), punch, fpunch, GOLD if punch_gold else WHITE)
    d.text((W//2, 70), note, font=font("Montserrat-ExtraBold.ttf", 22),
           fill=(185, 185, 185), anchor="mm")
    p = OUT / out
    im.save(p, quality=90)
    return p


if __name__ == "__main__":
    # 1 number phrase (the pretty case)
    print(stack("face-src.jpg", "call center", "4-5 ISHLAYDI",
                "1 · с числом (лучший случай)", "dcheck-1.png"))
    # 2 plain phrase, NO number, NO obvious punch
    print(stack("f-ai.jpg", "sun'iy intellekt", "JAVOB BERADI",
                "2 · обычная фраза без цифры", "dcheck-2.png"))
    # 3 question
    print(stack("f-q.jpg", "arzon bo'ladimi,", "QIMMATMI?",
                "3 · вопрос", "dcheck-3.png"))
    # 4 opening hook
    print(stack("f-open.jpg", "nima joyni biz", "AVTOMATIZATSIYA",
                "4 · хук-открытие (длинное слово)", "dcheck-4.png"))
