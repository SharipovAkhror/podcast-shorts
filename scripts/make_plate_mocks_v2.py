"""Oskar-style TEXT mocks: HUGE type + letter-build sequence. short-01."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
OUT = ROOT / "assets" / "mocks"
OUT.mkdir(parents=True, exist_ok=True)

W, H = 1080, 1920
GOLD = (255, 212, 0)
ORANGE = (255, 140, 0)
WHITE = (255, 255, 255)
GREEN = (80, 255, 80)
DIM = (90, 90, 95)


def fnt(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def canvas(bg=(8, 8, 10)) -> Image.Image:
    return Image.new("RGB", (W, H), bg)


def window(im: Image.Image) -> None:
    d = ImageDraw.Draw(im)
    d.rectangle([0, 420, 1080, 1500], fill=(32, 32, 36))


def fit_text(draw: ImageDraw.ImageDraw, text: str, font_name: str, max_w: int, start: int, min_size: int = 40) -> ImageFont.FreeTypeFont:
    size = start
    while size >= min_size:
        f = fnt(font_name, size)
        bb = draw.textbbox((0, 0), text, font=f)
        if bb[2] - bb[0] <= max_w:
            return f
        size -= 4
    return fnt(font_name, min_size)


def label(draw: ImageDraw.ImageDraw, text: str, y: int = 80) -> None:
    draw.text((W // 2, y), text, font=fnt("Montserrat-ExtraBold.ttf", 28), fill=(140, 140, 140), anchor="mm")


# --- 01: HUGE hook number (fills frame, not a pill) ---
def mock_huge_number() -> None:
    im = canvas()
    window(im)
    d = ImageDraw.Draw(im)
    label(d, "OSKAR-MODE · huge number (not a button)")

    main = "75 000 000"
    f = fit_text(d, main, "Montserrat-Black.ttf", max_w=1000, start=140)
    # soft glow under text
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.text((W // 2, 900), main, font=f, fill=(*GOLD, 90), anchor="mm")
    glow = glow.filter(ImageFilter.GaussianBlur(18))
    im = Image.alpha_composite(im.convert("RGBA"), glow).convert("RGB")
    d = ImageDraw.Draw(im)
    d.text((W // 2, 900), main, font=f, fill=GOLD, anchor="mm")

    sub = "SO'M / OY"
    d.text((W // 2, 1040), sub, font=fnt("Montserrat-ExtraBold.ttf", 56), fill=WHITE, anchor="mm")
    # bottom running (smaller, design secondary)
    d.text((W // 2, 1680), "oyiga 75 million xarajat", font=fnt("Montserrat-ExtraBold.ttf", 48), fill=WHITE, anchor="mm")
    im.save(OUT / "v2-01-huge-75m.png", quality=95)


# --- 02: Contrast — giant before/after stacked, full width ---
def mock_contrast_huge() -> None:
    im = canvas()
    window(im)
    d = ImageDraw.Draw(im)
    label(d, "OSKAR-MODE · contrast (full-width type)")

    f1 = fit_text(d, "4–5 OPERATOR", "Montserrat-Black.ttf", 1000, 96)
    d.text((W // 2, 780), "4–5 OPERATOR", font=f1, fill=WHITE, anchor="mm")

    d.text((W // 2, 920), "→", font=fnt("Montserrat-Black.ttf", 80), fill=ORANGE, anchor="mm")

    f2 = fit_text(d, "$1 500", "Montserrat-Black.ttf", 1000, 160)
    d.text((W // 2, 1080), "$1 500", font=f2, fill=GREEN, anchor="mm")
    d.text((W // 2, 1220), "/ OY", font=fnt("Montserrat-ExtraBold.ttf", 56), fill=WHITE, anchor="mm")
    im.save(OUT / "v2-02-contrast-huge.png", quality=95)


# --- 03: Letter-build sequence (word assembles from letters) ---
def mock_letter_build() -> None:
    """5 frames in one strip: letters of $1 500 appear one by one."""
    target = "$1 500"
    steps = []
    built = ""
    for ch in target:
        built += ch
        steps.append(built)
    # ensure we show progressive builds even for spaces
    # force explicit steps for clearer story
    steps = ["$", "$1", "$1 ", "$1 5", "$1 50", "$1 500"]

    cell_h = 320
    pad = 40
    im = Image.new("RGB", (W, pad + len(steps) * cell_h + pad + 100), (8, 8, 10))
    d = ImageDraw.Draw(im)
    d.text(
        (W // 2, 50),
        "LETTER-BUILD · слово собирается из букв",
        font=fnt("Montserrat-ExtraBold.ttf", 32),
        fill=(160, 160, 160),
        anchor="mm",
    )

    f = fnt("Montserrat-Black.ttf", 110)
    full_bb = ImageDraw.Draw(Image.new("RGB", (1, 1))).textbbox((0, 0), target, font=f)
    full_w = full_bb[2] - full_bb[0]
    for i, partial in enumerate(steps):
        y0 = 100 + i * cell_h
        d.rectangle([40, y0, W - 40, y0 + cell_h - 20], fill=(28, 28, 32))
        # same left origin so letters grow in place (not re-center)
        x0 = (W - full_w) // 2
        cy = y0 + cell_h // 2 - 10
        d.text((x0, cy), target, font=f, fill=DIM, anchor="lm")
        d.text((x0, cy), partial, font=f, fill=GREEN, anchor="lm")
        pbb = d.textbbox((x0, cy), partial, font=f, anchor="lm")
        if i < len(steps) - 1:
            d.rectangle([pbb[2] + 6, pbb[1] + 8, pbb[2] + 16, pbb[3] - 8], fill=GREEN)
        d.text(
            (80, y0 + 24),
            f"t+{i * 0.08:.2f}s",
            font=fnt("Montserrat-ExtraBold.ttf", 24),
            fill=(120, 120, 120),
        )

    im.save(OUT / "v2-03-letter-build.png", quality=95)


# --- 04: Single frame mid-build (how it looks on video) ---
def mock_letter_mid() -> None:
    im = canvas()
    window(im)
    d = ImageDraw.Draw(im)
    label(d, "LETTER-BUILD · кадр середины (как в ролике)")

    ghost = "$1 500"
    partial = "$1 5"
    f = fit_text(d, ghost, "Montserrat-Black.ttf", 1000, 160)
    full_bb = d.textbbox((0, 0), ghost, font=f)
    full_w = full_bb[2] - full_bb[0]
    x0 = (W - full_w) // 2
    cy = 960
    d.text((x0, cy), ghost, font=f, fill=DIM, anchor="lm")
    d.text((x0, cy), partial, font=f, fill=GREEN, anchor="lm")
    bb = d.textbbox((x0, cy), partial, font=f, anchor="lm")
    d.rectangle([bb[2] + 10, bb[1] + 20, bb[2] + 22, bb[3] - 20], fill=GREEN)

    d.text(
        (W // 2, 1680),
        "tick-tick SFX  ·  ~0.08s / glyph",
        font=fnt("Montserrat-ExtraBold.ttf", 36),
        fill=(150, 150, 150),
        anchor="mm",
    )
    im.save(OUT / "v2-04-letter-midframe.png", quality=95)


# --- 05: Hook line as designed TITLE (stacked, huge, not pill) ---
def mock_hook_title() -> None:
    im = canvas()
    window(im)
    d = ImageDraw.Draw(im)
    label(d, "OSKAR-MODE · hook as designed title")

    # two-line stacked giant
    line1 = "75 MLN"
    line2 = "→ $1 500"
    f1 = fit_text(d, line1, "Montserrat-Black.ttf", 1000, 150)
    f2 = fit_text(d, line2, "Montserrat-Black.ttf", 1000, 120)
    d.text((W // 2, 820), line1, font=f1, fill=GOLD, anchor="mm")
    d.text((W // 2, 1000), line2, font=f2, fill=ORANGE, anchor="mm")

    # script accent once
    d.text(
        (W // 2, 1180),
        "call center?",
        font=fnt("Caveat-Bold.ttf", 72),
        fill=(255, 80, 80),
        anchor="mm",
    )
    im.save(OUT / "v2-05-hook-title.png", quality=95)


def main() -> None:
    mock_huge_number()
    mock_contrast_huge()
    mock_letter_build()
    mock_letter_mid()
    mock_hook_title()
    for p in sorted(OUT.glob("v2-*.png")):
        print(p)


if __name__ == "__main__":
    main()
