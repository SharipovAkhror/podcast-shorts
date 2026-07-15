"""Mock: bottom zone = word-blocks (not plain subs). F-CINEMA layout."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
OUT = ROOT / "assets" / "mocks"
W, H = 1080, 1920


def fnt(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def block(draw, text, cx, cy, *, size, fill_bg, fill_fg, pad_x=28, pad_y=16, radius=None):
    font = fnt("Montserrat-Black.ttf" if size >= 52 else "Montserrat-ExtraBold.ttf", size)
    bb = draw.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    r = radius if radius is not None else min(28, bh // 3)
    x0, y0 = cx - bw // 2, cy - bh // 2
    draw.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=r, fill=fill_bg)
    draw.text((cx, cy), text, font=font, fill=fill_fg, anchor="mm")
    return bw, bh


def main() -> None:
    im = Image.new("RGB", (W, H), (8, 8, 10))
    d = ImageDraw.Draw(im)

    # F-CINEMA: 16:9 band
    vid_h = 608
    vid_y = 360
    d.rectangle([0, vid_y, W, vid_y + vid_h], fill=(45, 45, 52))
    d.text(
        (W // 2, vid_y + vid_h // 2),
        "[ 16:9 podcast band ]",
        font=fnt("Montserrat-ExtraBold.ttf", 36),
        fill=(100, 100, 110),
        anchor="mm",
    )

    d.text(
        (W // 2, 80),
        "F-CINEMA + WORD-BLOCKS (not plain subs)",
        font=fnt("Montserrat-ExtraBold.ttf", 26),
        fill=(150, 150, 150),
        anchor="mm",
    )

    # top hook
    block(d, "75 MLN  ->  $1500", W // 2, 200, size=44, fill_bg=(232, 93, 4), fill_fg=(255, 255, 255), pad_x=40, pad_y=20)

    # bottom word-blocks row 1
    y1 = 1520
    # three blocks with different hierarchy
    block(d, "oyiga", 220, y1, size=40, fill_bg=(30, 30, 34), fill_fg=(220, 220, 220), pad_x=22, pad_y=14)
    block(d, "75 million", 540, y1, size=56, fill_bg=(40, 35, 10), fill_fg=(255, 212, 0), pad_x=28, pad_y=16)
    block(d, "xarajat", 860, y1, size=40, fill_bg=(30, 30, 34), fill_fg=(220, 220, 220), pad_x=22, pad_y=14)

    # row 2 money unit
    y2 = 1680
    block(d, "75 000 000", 480, y2, size=64, fill_bg=(20, 20, 22), fill_fg=(255, 212, 0), pad_x=32, pad_y=18)
    block(d, "SO'M", 860, y2, size=36, fill_bg=(50, 50, 55), fill_fg=(255, 255, 255), pad_x=20, pad_y=12)

    d.text(
        (W // 2, 1840),
        "body  ·  KEY  ·  body   |   MONEY  ·  unit",
        font=fnt("Montserrat-ExtraBold.ttf", 24),
        fill=(120, 120, 120),
        anchor="mm",
    )

    path = OUT / "v5-wordblocks-cinema.png"
    im.save(path, quality=95)
    print(path)

    # second mock: timeline of block build
    im2 = Image.new("RGB", (W, 1400), (8, 8, 10))
    d2 = ImageDraw.Draw(im2)
    d2.text(
        (W // 2, 50),
        "WORD-BLOCKS · appearance timeline (same line)",
        font=fnt("Montserrat-ExtraBold.ttf", 28),
        fill=(160, 160, 160),
        anchor="mm",
    )
    steps = [
        (["oyiga"], "t+0.0s"),
        (["oyiga", "75 million"], "t+0.25s"),
        (["oyiga", "75 million", "xarajat"], "t+0.5s"),
    ]
    colors = {
        "oyiga": ((30, 30, 34), (220, 220, 220), 40),
        "75 million": ((40, 35, 10), (255, 212, 0), 52),
        "xarajat": ((30, 30, 34), (220, 220, 220), 40),
    }
    for i, (words, label) in enumerate(steps):
        y = 160 + i * 380
        d2.rectangle([40, y, W - 40, y + 320], fill=(22, 22, 26))
        d2.text((80, y + 30), label, font=fnt("Montserrat-ExtraBold.ttf", 28), fill=(140, 140, 140))
        x = 200
        for w in words:
            bg, fg, sz = colors[w]
            font = fnt("Montserrat-Black.ttf", sz)
            bb = d2.textbbox((0, 0), w, font=font)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            bw, bh = tw + 44, th + 28
            d2.rounded_rectangle([x, y + 140, x + bw, y + 140 + bh], radius=20, fill=bg)
            d2.text((x + bw // 2, y + 140 + bh // 2), w, font=font, fill=fg, anchor="mm")
            x += bw + 20

    path2 = OUT / "v5-wordblocks-timeline.png"
    im2.save(path2, quality=95)
    print(path2)


if __name__ == "__main__":
    main()
