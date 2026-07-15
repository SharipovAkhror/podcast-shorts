"""PNG mocks for TEXT-DESIGN plates (short-01). Run from project root."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
OUT = ROOT / "assets" / "mocks"
OUT.mkdir(parents=True, exist_ok=True)

paper = (255, 255, 255, 255)
gold = (255, 212, 0, 255)
clay = (232, 93, 4, 255)
grow = (124, 252, 0, 255)
dark_plate = (26, 26, 26, 235)


def load_font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def text_size(draw: ImageDraw.ImageDraw, text: str, f: ImageFont.FreeTypeFont) -> tuple[int, int]:
    b = draw.textbbox((0, 0), text, font=f)
    return b[2] - b[0], b[3] - b[1]


def make_canvas(w: int = 1080, h: int = 1920) -> Image.Image:
    return Image.new("RGBA", (w, h), (0, 0, 0, 255))


def mock_hook() -> None:
    im = make_canvas()
    d = ImageDraw.Draw(im)
    d.rectangle([0, 420, 1080, 1500], fill=(40, 40, 45, 255))
    d.text(
        (540, 960),
        "[ speaker / b-roll ]",
        font=load_font("Montserrat-ExtraBold.ttf", 36),
        fill=(120, 120, 120, 255),
        anchor="mm",
    )
    banner_text = "75 MLN SO'M  →  $1 500"
    f = load_font("Montserrat-Black.ttf", 52)
    tw, th = text_size(d, banner_text, f)
    pad_x, pad_y = 40, 28
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    x0 = (1080 - bw) // 2
    y0 = 120
    d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=40, fill=clay)
    d.text((540, y0 + bh // 2), banner_text, font=f, fill=paper, anchor="mm")
    fs = load_font("Montserrat-ExtraBold.ttf", 72)
    d.text((540, 1680), "oyiga 75 million xarajat", font=fs, fill=paper, anchor="mm")
    d.text((540, 1780), "75 million", font=fs, fill=gold, anchor="mm")
    im.convert("RGB").save(OUT / "short01-mock-01-hook.png", quality=95)


def mock_number() -> None:
    im = make_canvas()
    d = ImageDraw.Draw(im)
    d.rectangle([0, 420, 1080, 1500], fill=(30, 30, 35, 255))
    text = "75 000 000"
    unit = "SO'M / OY"
    f1 = load_font("Montserrat-Black.ttf", 110)
    f2 = load_font("Montserrat-ExtraBold.ttf", 48)
    tw, th = text_size(d, text, f1)
    pad_x, pad_y = 48, 36
    unit_w, _ = text_size(d, unit, f2)
    bw = max(tw, unit_w) + pad_x * 2
    bh = th + 60 + pad_y * 2
    x0 = (1080 - bw) // 2
    y0 = 780
    d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=40, fill=dark_plate)
    d.text((540, y0 + pad_y + th // 2 + 10), text, font=f1, fill=gold, anchor="mm")
    d.text((540, y0 + bh - pad_y - 20), unit, font=f2, fill=paper, anchor="mm")
    im.convert("RGB").save(OUT / "short01-mock-02-75m.png", quality=95)


def mock_contrast() -> None:
    im = make_canvas()
    d = ImageDraw.Draw(im)
    d.rectangle([0, 420, 1080, 1500], fill=(35, 35, 40, 255))
    f = load_font("Montserrat-Black.ttf", 64)
    f_sm = load_font("Montserrat-ExtraBold.ttf", 40)
    d.text((540, 200), "R-LOUD · contrast plates", font=f_sm, fill=(180, 180, 180, 255), anchor="mm")
    pad_x, pad_y = 40, 28
    t1 = "4–5 OPERATOR"
    tw, th = text_size(d, t1, f)
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    x0 = (1080 - bw) // 2
    y0 = 700
    d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=40, fill=dark_plate)
    d.text((540, y0 + bh // 2), t1, font=f, fill=paper, anchor="mm")
    d.text((540, 920), "↓", font=load_font("Montserrat-Black.ttf", 72), fill=paper, anchor="mm")
    t2 = "$1 500 / OY"
    tw2, th2 = text_size(d, t2, f)
    bw2, bh2 = tw2 + pad_x * 2, th2 + pad_y * 2
    x1 = (1080 - bw2) // 2
    y1 = 1000
    d.rounded_rectangle([x1, y1, x1 + bw2, y1 + bh2], radius=40, fill=(20, 40, 20, 240))
    d.text((540, y1 + bh2 // 2), t2, font=f, fill=grow, anchor="mm")
    im.convert("RGB").save(OUT / "short01-mock-03-contrast.png", quality=95)


def mock_quiet() -> None:
    im = make_canvas()
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1080, 1920], fill=(25, 28, 32, 255))
    d.ellipse([240, 500, 840, 1100], fill=(55, 55, 60, 255))
    d.text(
        (540, 800),
        "[ face ]",
        font=load_font("Montserrat-ExtraBold.ttf", 36),
        fill=(100, 100, 100, 255),
        anchor="mm",
    )
    f = load_font("Montserrat-ExtraBold.ttf", 56)
    d.text((540, 1400), "bu elektr energiyaga bog'liq", font=f, fill=paper, anchor="mm")
    d.text(
        (540, 1520),
        "R-QUIET · no heavy plate",
        font=load_font("Montserrat-ExtraBold.ttf", 32),
        fill=(140, 140, 140, 255),
        anchor="mm",
    )
    im.convert("RGB").save(OUT / "short01-mock-04-quiet.png", quality=95)


def main() -> None:
    mock_hook()
    mock_number()
    mock_contrast()
    mock_quiet()
    for p in sorted(OUT.glob("short01-mock-*.png")):
        print(p)


if __name__ == "__main__":
    main()
