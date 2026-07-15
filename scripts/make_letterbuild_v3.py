"""Letter-build v3: each glyph pops in with scale (Oskar craft), not string-fill."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
OUT = ROOT / "assets" / "mocks"
OUT.mkdir(parents=True, exist_ok=True)

W, H = 1080, 1920
GREEN = (80, 255, 80)
GOLD = (255, 212, 0)
WHITE = (255, 255, 255)
DIM = (55, 55, 60)
GRAY = (140, 140, 140)


def fnt(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def glyph_width(draw: ImageDraw.ImageDraw, ch: str, font: ImageFont.FreeTypeFont) -> int:
    b = draw.textbbox((0, 0), ch if ch != " " else "0", font=font)
    if ch == " ":
        return int((b[2] - b[0]) * 0.45)
    return b[2] - b[0]


def layout_glyphs(text: str, font: ImageFont.FreeTypeFont, draw: ImageDraw.ImageDraw) -> list[tuple[str, int]]:
    """Return list of (char, x_offset) centered as a block."""
    widths = [glyph_width(draw, ch, font) for ch in text]
    total = sum(widths)
    x = (W - total) // 2
    out = []
    for ch, w in zip(text, widths):
        out.append((ch, x))
        x += w
    return out


def draw_frame(
    n_visible: int,
    text: str,
    title: str,
    scale_last: float = 1.0,
    color=GREEN,
) -> Image.Image:
    """n_visible glyphs shown; last one at scale_last (pop)."""
    im = Image.new("RGB", (W, H), (8, 8, 10))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 420, 1080, 1500], fill=(28, 28, 32))
    d.text((W // 2, 100), title, font=fnt("Montserrat-ExtraBold.ttf", 28), fill=GRAY, anchor="mm")

    base = fnt("Montserrat-Black.ttf", 150)
    glyphs = layout_glyphs(text, base, d)
    cy = 960

    for i, (ch, x) in enumerate(glyphs):
        if i >= n_visible:
            break
        if i == n_visible - 1 and scale_last != 1.0:
            size = max(40, int(150 * scale_last))
            f = fnt("Montserrat-Black.ttf", size)
            # re-center this glyph roughly on its slot
            slot_w = glyph_width(d, ch, base)
            gw = glyph_width(d, ch, f)
            d.text((x + slot_w // 2, cy), ch, font=f, fill=color, anchor="mm")
        else:
            d.text((x, cy), ch, font=base, fill=color, anchor="lm")

    # progress dots
    for i in range(len(text)):
        cx = 200 + i * 50
        fill = color if i < n_visible else DIM
        d.ellipse([cx, 1700, cx + 20, 1720], fill=fill)

    d.text(
        (W // 2, 1780),
        f"glyph {n_visible}/{len(text)}  ·  scale last={scale_last:.2f}",
        font=fnt("Montserrat-ExtraBold.ttf", 28),
        fill=GRAY,
        anchor="mm",
    )
    return im


def main() -> None:
    text = "$1500"  # no space for cleaner per-glyph (Oskar often packs money tight)
    # contact sheet: rows = time steps
    # each letter: appear at scale 1.25 then settle 1.0
    frames_spec: list[tuple[int, float, str]] = []
    for i in range(1, len(text) + 1):
        frames_spec.append((i, 1.28, f"POP in '{text[i-1]}'"))
        frames_spec.append((i, 1.00, f"settle '{text[i-1]}'"))

    # save individual key moments
    key = [
        (1, 1.28, "v3-lb-01-first-pop.png"),
        (3, 1.00, "v3-lb-02-mid.png"),
        (5, 1.28, "v3-lb-03-last-pop.png"),
        (5, 1.00, "v3-lb-04-done.png"),
    ]
    for n, sc, name in key:
        draw_frame(n, text, "LETTER-BUILD v3 · each glyph POP", sc, GREEN).save(OUT / name, quality=95)

    # storyboard strip (all pops only — clearer)
    pops = [(i, 1.22) for i in range(1, len(text) + 1)]
    cell_h = 280
    strip_h = 80 + len(pops) * cell_h + 40
    strip = Image.new("RGB", (W, strip_h), (8, 8, 10))
    sd = ImageDraw.Draw(strip)
    sd.text(
        (W // 2, 40),
        "v3 · каждый глиф: scale 0→1.28→1.00 + tick SFX",
        font=fnt("Montserrat-ExtraBold.ttf", 30),
        fill=GRAY,
        anchor="mm",
    )
    base = fnt("Montserrat-Black.ttf", 120)
    for row, (n, sc) in enumerate(pops):
        y0 = 80 + row * cell_h
        sd.rectangle([40, y0, W - 40, y0 + cell_h - 16], fill=(28, 28, 32))
        # mini draw
        glyphs = layout_glyphs(text, base, sd)
        cy = y0 + cell_h // 2
        for i, (ch, x) in enumerate(glyphs):
            if i >= n:
                # empty slot outline for upcoming
                continue
            if i == n - 1:
                f = fnt("Montserrat-Black.ttf", int(120 * sc))
                slot_w = glyph_width(sd, ch, base)
                sd.text((x + slot_w // 2, cy), ch, font=f, fill=GREEN, anchor="mm")
            else:
                sd.text((x, cy), ch, font=base, fill=GREEN, anchor="lm")
        sd.text(
            (60, y0 + 16),
            f"+{ch if n else ''}  t≈{row * 0.1:.1f}s",
            font=fnt("Montserrat-ExtraBold.ttf", 22),
            fill=GRAY,
        )

    strip.save(OUT / "v3-lb-storyboard.png", quality=95)

    # also gold version for 75M first digits feel
    draw_frame(4, "75M", "same motion · money gold", 1.25, GOLD).save(OUT / "v3-lb-05-75m-gold.png", quality=95)

    for p in sorted(OUT.glob("v3-lb-*.png")):
        print(p)


if __name__ == "__main__":
    main()
