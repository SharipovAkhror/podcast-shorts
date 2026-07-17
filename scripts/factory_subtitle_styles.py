"""Subtitle STYLE-SYSTEM previews for owner pick (SUB research 2026-07-17).

Renders the SAME real short-01 phrase in 4 distinct caption systems so the
owner can choose a direction by eye. All share the project laws that the
market research (calm/premium 2026) confirms:
  - ONE speech font (Montserrat ExtraBold), NO caps/font jumps mid-phrase
  - centered (owner likes it), safe-zone bottom ~350
  - active word highlighted by COLOR only (no size pop -> no neighbor shove)
  - numbers spoken as digits ("to'rtta beshta" -> "4-5")
  - unified black shadow/edge on every role

Frames written to assets/mocks/substyle-*.png
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
OUT = ROOT / "assets" / "mocks"
FFMPEG = ROOT / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"

W, H = 1080, 1920
GOLD = (232, 200, 74)
WHITE = (255, 255, 255)
DIM = (150, 150, 150)
STROKE = (0, 0, 0)
PAD_B = 350  # safe zone

# real short-01 phrase, active word marked; "4-5" = digits fix (to'rtta beshta)
PHRASE = [("4-5", False), ("call", True), ("center", False), ("ishlaydi", False)]


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


def edge(d, xy, text, fnt, fill, anchor="mm"):
    x, y = xy
    for dx, dy in [(0, 2), (0, 4), (2, 3), (-2, 3), (0, 7), (0, 11)]:
        d.text((x + dx, y + dy), text, font=fnt, fill=STROKE, anchor=anchor)
    d.text((x, y), text, font=fnt, fill=fill, anchor=anchor)


def bg(darken=0.55):
    src = ROOT / "build" / "check01" / "face-src.jpg"
    im = Image.open(src).convert("RGB") if src.exists() else Image.new("RGB", (W, H), (30, 26, 22))
    iw, ih = im.size
    tr, sr = W / H, iw / ih
    if sr > tr:
        nw = int(ih * tr); im = im.crop(((iw - nw)//2, 0, (iw + nw)//2, ih))
    else:
        nh = int(iw / tr); im = im.crop((0, (ih - nh)//2, iw, (ih + nh)//2))
    im = im.resize((W, H), Image.Resampling.LANCZOS)
    dark = Image.new("RGB", (W, H), (0, 0, 0))
    im = Image.blend(im, dark, darken)
    # constant bottom feather
    top = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(top)
    for i in range(700):
        y = H - 700 + i
        a = int(255 * 0.5 * (i / 700) ** 1.4)
        td.line([(0, y), (W, y)], fill=(0, 0, 0, a))
    return Image.alpha_composite(im.convert("RGBA"), top).convert("RGB")


def layout_widths(d, fnt, gap):
    ws = [d.textlength(w, font=fnt) for w, _ in PHRASE]
    total = sum(ws) + gap * (len(PHRASE) - 1)
    x0 = (W - total) / 2
    xs = []
    x = x0
    for wpx in ws:
        xs.append(x + wpx / 2)
        x += wpx + gap
    return xs, ws


def label(im, txt):
    d = ImageDraw.Draw(im)
    d.text((W // 2, 70), txt, font=font("Montserrat-ExtraBold.ttf", 22),
           fill=(185, 185, 185), anchor="mm")


def style_A():
    """Calm highlight: one font, all white, active = gold. No box, no pop."""
    im = bg()
    d = ImageDraw.Draw(im)
    fnt = font("Montserrat-ExtraBold.ttf", 62)
    y = H - PAD_B
    xs, _ = layout_widths(d, fnt, 26)
    for i, (word, active) in enumerate(PHRASE):
        edge(d, (xs[i], y), word, fnt, GOLD if active else WHITE)
    label(im, "A - TINCH  ·  один шрифт, актив = золото, без рамок")
    p = OUT / "substyle-A.png"; im.save(p, quality=95); return p


def style_B():
    """Karaoke fill: spoken=white, active=gold, upcoming=dim. Full phrase."""
    im = bg()
    d = ImageDraw.Draw(im)
    fnt = font("Montserrat-ExtraBold.ttf", 60)
    y = H - PAD_B
    xs, _ = layout_widths(d, fnt, 24)
    seen_active = False
    for i, (word, active) in enumerate(PHRASE):
        if active:
            col = GOLD; seen_active = True
        elif not seen_active:
            col = WHITE  # already spoken
        else:
            col = DIM    # upcoming
        edge(d, (xs[i], y), word, fnt, col)
    label(im, "B - KARAOKE  ·  сказано=бело, актив=золото, дальше=тускло")
    p = OUT / "substyle-B.png"; im.save(p, quality=95); return p


def style_C():
    """Gold pill: active word sits in soft-gold rounded box, dark text."""
    im = bg()
    d = ImageDraw.Draw(im)
    fnt = font("Montserrat-ExtraBold.ttf", 60)
    y = H - PAD_B
    xs, ws = layout_widths(d, fnt, 26)
    for i, (word, active) in enumerate(PHRASE):
        if active:
            wpx = ws[i]; padx, pady = 26, 14
            box = [xs[i]-wpx/2-padx, y-fnt.size/2-pady, xs[i]+wpx/2+padx, y+fnt.size/2+pady]
            d.rounded_rectangle(box, radius=18, fill=GOLD)
            d.text((xs[i], y), word, font=fnt, fill=(20, 18, 10), anchor="mm")
        else:
            edge(d, (xs[i], y), word, fnt, WHITE)
    label(im, "C - PILL  ·  актив в золотой плашке, тёмный текст")
    p = OUT / "substyle-C.png"; im.save(p, quality=95); return p


def style_D():
    """Two-line stack: quiet lead line small, punch word big gold below."""
    im = bg()
    d = ImageDraw.Draw(im)
    lead = font("Montserrat-ExtraBold.ttf", 44)
    punch = font("Anton-Regular.ttf", 96)
    edge(d, (W//2, H - PAD_B - 70), "call center", lead, WHITE)
    edge(d, (W//2, H - PAD_B + 20), "4-5 ISHLAYDI", punch, GOLD)
    label(im, "D - STACK  ·  тихая строка + крупный удар (Anton) снизу")
    p = OUT / "substyle-D.png"; im.save(p, quality=95); return p


def money_frame():
    """Shared: how big numbers render (Anton plate, digits + / oy)."""
    im = bg(0.62)
    d = ImageDraw.Draw(im)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([160, 700, W-160, 1220], fill=(0, 0, 0, 150))
    glow = glow.filter(ImageFilter.GaussianBlur(70))
    im = Image.alpha_composite(im.convert("RGBA"), glow).convert("RGB")
    d = ImageDraw.Draw(im)
    edge(d, (W//2, 900), "$1500", font("Anton-Regular.ttf", 150), GOLD)
    edge(d, (W//2, 1030), "/ oy", font("Montserrat-ExtraBold.ttf", 46), GOLD)
    label(im, "MONEY (общее для всех) · Anton-плата, цифры + / oy")
    p = OUT / "substyle-money.png"; im.save(p, quality=95); return p


if __name__ == "__main__":
    for f in (style_A, style_B, style_C, style_D, money_frame):
        print(f())
