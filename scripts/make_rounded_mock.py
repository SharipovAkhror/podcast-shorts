"""Mock: trendy rounded video card + pill type."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
OUT = ROOT / "assets" / "mocks"
W, H = 1080, 1920


def fnt(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def main() -> None:
    im = Image.new("RGB", (W, H), (12, 12, 14))
    d = ImageDraw.Draw(im)
    card = (80, 380, 1000, 1460)

    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.rounded_rectangle(
        [card[0] + 12, card[1] + 18, card[2] + 12, card[3] + 18],
        radius=56,
        fill=(0, 0, 0, 120),
    )
    sh = sh.filter(ImageFilter.GaussianBlur(20))
    im = Image.alpha_composite(im.convert("RGBA"), sh).convert("RGB")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle(card, radius=56, fill=(40, 40, 48))
    d.text(
        (540, 920),
        "[ video ]",
        font=fnt("Montserrat-ExtraBold.ttf", 40),
        fill=(110, 110, 120),
        anchor="mm",
    )

    title = "75 MLN  ->  $1500"
    tf = fnt("Montserrat-Black.ttf", 48)
    bb = d.textbbox((0, 0), title, font=tf)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_x, pad_y = 44, 26
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    x0, y0 = (W - bw) // 2, 160
    d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=bh // 2, fill=(232, 93, 4))
    d.text((540, y0 + bh // 2), title, font=tf, fill=(255, 255, 255), anchor="mm")

    sub = "oyiga 75 million"
    sf = fnt("Montserrat-ExtraBold.ttf", 52)
    bb = d.textbbox((0, 0), sub, font=sf)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    bw, bh = tw + 72, th + 40
    x0, y0 = (W - bw) // 2, 1600
    d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=bh // 2, fill=(26, 26, 30))
    d.text((540, y0 + bh // 2), sub, font=sf, fill=(255, 255, 255), anchor="mm")

    d.text(
        (540, 80),
        "TREND · rounded card + pill type",
        font=fnt("Montserrat-ExtraBold.ttf", 26),
        fill=(140, 140, 140),
        anchor="mm",
    )
    path = OUT / "v4-rounded-card.png"
    im.save(path, quality=95)
    print(path)


if __name__ == "__main__":
    main()
