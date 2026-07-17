"""Static preview frames for owner approval (no full short render).

LOCKED short-01 (2026-07-16):
  money: 75M / oy  +  $1500 / oy
  outro: TO'LIQ EPIZOD -> YouTube
  callcenter: 23064 multi

Writes assets/mocks/preview-01-*.png
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
OUT = ROOT / "assets" / "mocks"
OUT.mkdir(parents=True, exist_ok=True)

W, H = 1080, 1920
SOFT_GOLD = (232, 200, 74)
WHITE = (255, 255, 255)
GREEN = (61, 220, 151)  # money_good-ish
MUTED = (180, 180, 180)
STROKE = (0, 0, 0)


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def bg_warm() -> Image.Image:
    im = Image.new("RGB", (W, H), (42, 36, 32))
    d = ImageDraw.Draw(im)
    d.ellipse([120, 280, 960, 1100], fill=(95, 78, 62))
    im = im.filter(ImageFilter.GaussianBlur(48))
    overlay = Image.new("RGB", (W, H), (0, 0, 0))
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([-100, 200, W + 100, H - 200], fill=220)
    mask = mask.filter(ImageFilter.GaussianBlur(80))
    return Image.composite(im, overlay, mask)


def try_broll_bg(path: Path) -> Image.Image | None:
    if not path.exists():
        return None
    try:
        import subprocess
        tmp = OUT / "_tmp_broll_frame.jpg"
        ff = ROOT / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"
        subprocess.run(
            [str(ff), "-y", "-hide_banner", "-loglevel", "error",
             "-ss", "2", "-i", str(path), "-frames:v", "1", "-q:v", "2", str(tmp)],
            check=False,
        )
        if not tmp.exists():
            return None
        im = Image.open(tmp).convert("RGB")
        # cover crop 9:16 center
        iw, ih = im.size
        target_ratio = W / H
        src_ratio = iw / ih
        if src_ratio > target_ratio:
            nw = int(ih * target_ratio)
            left = (iw - nw) // 2
            im = im.crop((left, 0, left + nw, ih))
        else:
            nh = int(iw / target_ratio)
            top = (ih - nh) // 2
            im = im.crop((0, top, iw, top + nh))
        im = im.resize((W, H), Image.Resampling.LANCZOS)
        return im
    except Exception:
        return None


def constant_bottom_feather(im: Image.Image, strength: float = 0.55) -> Image.Image:
    top = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(top)
    for i in range(0, 900):
        y = H - 900 + i
        a = int(255 * strength * (i / 900) ** 1.4)
        td.line([(0, y), (W, y)], fill=(0, 0, 0, a))
    return Image.alpha_composite(im.convert("RGBA"), top).convert("RGB")


def text_with_unified_edge(draw, xy, text, fnt, fill, anchor="mm"):
    """Same black multi-shadow + edge feel for ALL roles (stroke law)."""
    x, y = xy
    for dx, dy in [(0, 2), (0, 4), (2, 3), (-2, 3), (0, 8), (0, 12)]:
        draw.text((x + dx, y + dy), text, font=fnt, fill=STROKE, anchor=anchor)
    draw.text((x, y), text, font=fnt, fill=fill, anchor=anchor)


def frame_callcenter_text() -> Path:
    broll = ROOT / "assets" / "broll" / "callcenter" / "group-of-people-working-on-a-call-center-23064.mp4"
    im = try_broll_bg(broll) or bg_warm()
    im = constant_bottom_feather(im, 0.55)
    d = ImageDraw.Draw(im)
    # side stack left (Oscar mode, calm)
    f_body = font("Montserrat-ExtraBold.ttf", 56)
    f_key = font("BebasNeue-Regular.ttf", 92)
    text_with_unified_edge(d, (120, H - 520), "CALL", f_key, SOFT_GOLD, anchor="lm")
    text_with_unified_edge(d, (120, H - 430), "CENTER", f_key, SOFT_GOLD, anchor="lm")
    text_with_unified_edge(d, (120, H - 340), "4–5  OPERATOR", f_body, WHITE, anchor="lm")
    d.text(
        (W // 2, 70),
        "PREVIEW 1/3 · b-roll 23064 + side stack · 4–5 (rechi To'rttami beshta)",
        font=font("Montserrat-ExtraBold.ttf", 20),
        fill=MUTED,
        anchor="mm",
    )
    # safe guides
    d.rectangle([0, H - 350, W, H], outline=(70, 70, 70), width=1)
    d.rectangle([W - 144, 0, W, H], outline=(70, 70, 70), width=1)
    p = OUT / "preview-01-speech.png"
    im.save(p, quality=95)
    return p


def frame_money_pair() -> Path:
    """Show BOTH locked money plates: 75M / oy  and  $1500 / oy."""
    im = constant_bottom_feather(bg_warm(), 0.45)
    d = ImageDraw.Draw(im)
    fbig = font("Anton-Regular.ttf", 130)
    fsub = font("Montserrat-ExtraBold.ttf", 48)
    # top plate gold
    text_with_unified_edge(d, (W // 2, 720), "75M", fbig, SOFT_GOLD)
    text_with_unified_edge(d, (W // 2, 830), "/ oy", fsub, SOFT_GOLD)
    # bottom plate green
    text_with_unified_edge(d, (W // 2, 1120), "$1500", fbig, GREEN)
    text_with_unified_edge(d, (W // 2, 1230), "/ oy", fsub, GREEN)
    d.text(
        (W // 2, 70),
        "PREVIEW 2/3 · money LOCKED: 75M / oy  +  $1500 / oy",
        font=font("Montserrat-ExtraBold.ttf", 20),
        fill=MUTED,
        anchor="mm",
    )
    d.rectangle([0, H - 350, W, H], outline=(70, 70, 70), width=1)
    p = OUT / "preview-01-money.png"
    im.save(p, quality=95)
    return p


def frame_outro() -> Path:
    im = Image.new("RGB", (W, H), (12, 12, 14))
    d = ImageDraw.Draw(im)
    ring = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rd.ellipse([200, 600, W - 200, 1400], fill=(40, 36, 28, 255))
    ring = ring.filter(ImageFilter.GaussianBlur(80))
    im = Image.alpha_composite(im.convert("RGBA"), ring).convert("RGB")
    d = ImageDraw.Draw(im)
    text_with_unified_edge(d, (W // 2, 860), "TO'LIQ EPIZOD", font("BebasNeue-Regular.ttf", 96), WHITE)
    text_with_unified_edge(d, (W // 2, 1000), "->  YouTube", font("Montserrat-Black.ttf", 68), SOFT_GOLD)
    d.text(
        (W // 2, 70),
        "PREVIEW 3/3 · outro LOCKED · fade+hop done",
        font=font("Montserrat-ExtraBold.ttf", 20),
        fill=MUTED,
        anchor="mm",
    )
    d.rectangle([0, H - 350, W, H], outline=(50, 50, 50), width=1)
    d.rectangle([W - 144, 0, W, H], outline=(50, 50, 50), width=1)
    p = OUT / "preview-01-outro.png"
    im.save(p, quality=95)
    return p


def main():
    paths = [frame_callcenter_text(), frame_money_pair(), frame_outro()]
    for p in paths:
        print(p)


if __name__ == "__main__":
    main()
