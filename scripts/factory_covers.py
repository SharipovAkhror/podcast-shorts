"""COV-1: short-NN covers built on the approved sample-B/C skeleton
(style/font-samples), not a random frame grab.

Skeleton (METHODOLOGY.md sec.4):
  1. Two-line caps headline, key line gold.
  2. Quote-promise in quotes, key word gold.
  3. Handwritten Caveat doubt-question (sample-B only; C drops it).

Usage: python scripts/factory_covers.py 01
Writes assets/mocks/cover-01-A.png / -B.png / -C.png
"""
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
OUT = ROOT / "assets" / "mocks"
OUT.mkdir(parents=True, exist_ok=True)
FFMPEG = ROOT / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"

W, H = 1080, 1920
SOFT_GOLD = (232, 200, 74)
WHITE = (255, 255, 255)
STROKE = (0, 0, 0)

import json

# Default content (short-01). Per-ролик copy overrides via configs/NN.json "cover".
HEAD_1 = "CALL CENTER"
HEAD_2 = "$1500 / OY"
QUOTE = "«to'liq javob beradi»"
QUOTE_KEY = "to'liq"
CAVEAT = "...arzonmi?"
CAVEAT_C = "ARZONMI?"


def load_cover(sid: str) -> None:
    """Override cover copy from configs/NN.json 'cover' block, if present."""
    global HEAD_1, HEAD_2, QUOTE, QUOTE_KEY, CAVEAT, CAVEAT_C
    cfgp = ROOT / "shorts" / "configs" / f"{sid}.json"
    if not cfgp.exists():
        return
    c = json.loads(cfgp.read_text(encoding="utf-8")).get("cover")
    if not c:
        return
    HEAD_1 = c.get("head1", HEAD_1)
    HEAD_2 = c.get("head2", HEAD_2)
    QUOTE = c.get("quote", QUOTE)
    QUOTE_KEY = c.get("quote_key", QUOTE_KEY)
    CAVEAT = c.get("caveat", CAVEAT)
    CAVEAT_C = c.get("caveat_c", CAVEAT_C)


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def edge_text(d, xy, text, fnt, fill, anchor="mm"):
    x, y = xy
    for dx, dy in [(0, 2), (0, 4), (2, 3), (-2, 3), (0, 8), (0, 12)]:
        d.text((x + dx, y + dy), text, font=fnt, fill=STROKE, anchor=anchor)
    d.text((x, y), text, font=fnt, fill=fill, anchor=anchor)


def quote_line(d, y, fnt_body, fnt_key):
    """Quote with one gold key word, rest white — centered as one line."""
    pre, key, post = QUOTE.partition(QUOTE_KEY)
    w_pre = d.textlength(pre, font=fnt_body)
    w_key = d.textlength(key, font=fnt_key)
    w_post = d.textlength(post, font=fnt_body)
    total = w_pre + w_key + w_post
    x = (W - total) / 2
    edge_text(d, (x + w_pre / 2, y), pre, fnt_body, WHITE, anchor="mm")
    x += w_pre
    edge_text(d, (x + w_key / 2, y), key, fnt_key, SOFT_GOLD, anchor="mm")
    x += w_key
    edge_text(d, (x + w_post / 2, y), post, fnt_body, WHITE, anchor="mm")


def bg_frame(video: Path, at_sec: float) -> Image.Image:
    tmp = OUT / "_tmp_broll_frame.jpg"
    subprocess.run(
        [str(FFMPEG), "-y", "-hide_banner", "-loglevel", "error",
         "-ss", str(at_sec), "-i", str(video), "-frames:v", "1", "-q:v", "2", str(tmp)],
        check=False,
    )
    im = Image.open(tmp).convert("RGB")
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


def bg_dark_card() -> Image.Image:
    """Plain dark card — matches sample-B/C exactly (no stock distraction)."""
    im = Image.new("RGB", (W, H), (12, 11, 12))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([120, 500, W - 120, 1200], fill=(40, 34, 22, 255))
    glow = glow.filter(ImageFilter.GaussianBlur(110))
    return Image.alpha_composite(im.convert("RGBA"), glow).convert("RGB")


def bg_broll_dim(video: Path, at_sec: float) -> Image.Image:
    """Real footage frame, darkened, for a cover that still reads as our video."""
    im = bg_frame(video, at_sec)
    dark = Image.new("RGB", (W, H), (0, 0, 0))
    return Image.blend(im, dark, 0.62).filter(ImageFilter.GaussianBlur(3))


def build_common(im: Image.Image, sid: str, label: str,
                  fnt_head1, fnt_head2, fnt_quote, fnt_quote_key,
                  caveat: bool, show_label: bool = True) -> Path:
    d = ImageDraw.Draw(im)
    edge_text(d, (W // 2, 760), HEAD_1, fnt_head1, WHITE)
    edge_text(d, (W // 2, 900), HEAD_2, fnt_head2, SOFT_GOLD)
    quote_line(d, 1120, fnt_quote, fnt_quote_key)
    if caveat:
        fnt_caveat = font("Caveat-Bold.ttf", 92)
        edge_text(d, (W // 2, 1280), CAVEAT, fnt_caveat, SOFT_GOLD)
    else:
        fnt_q2 = font("Anton-Regular.ttf", 56)
        edge_text(d, (W // 2, 1280), CAVEAT_C, fnt_q2, SOFT_GOLD)
    if show_label:
        d.text((W // 2, 60), label, font=font("Montserrat-ExtraBold.ttf", 20),
               fill=(170, 170, 170), anchor="mm")
    p = OUT / f"cover-{sid}-{label.split()[0]}.png"
    im.save(p, quality=95)
    return p


def main():
    sid = sys.argv[1] if len(sys.argv) > 1 else "01"
    load_cover(sid)
    video = ROOT / "shorts" / f"short-{sid}.mp4"

    # A: Bebas + Caveat, dark card bg (closest to sample-B)
    imA = bg_dark_card()
    pA = build_common(
        imA, sid, "A · Bebas+Caveat card",
        font("BebasNeue-Regular.ttf", 108), font("Anton-Regular.ttf", 92),
        font("Montserrat-ExtraBold.ttf", 44), font("Montserrat-Black.ttf", 44),
        caveat=True,
    )

    # B: same skeleton, real video frame (money moment) darkened
    imB = bg_broll_dim(video, 12.0) if video.exists() else bg_dark_card()
    pB = build_common(
        imB, sid, "B · Bebas+Caveat + frame",
        font("BebasNeue-Regular.ttf", 108), font("Anton-Regular.ttf", 92),
        font("Montserrat-ExtraBold.ttf", 44), font("Montserrat-Black.ttf", 44),
        caveat=True,
    )

    # C: Anton strict, no handwritten caveat (sample-C rule)
    imC = bg_dark_card()
    pC = build_common(
        imC, sid, "C · Anton strict",
        font("Anton-Regular.ttf", 100), font("Anton-Regular.ttf", 92),
        font("Montserrat-ExtraBold.ttf", 44), font("Montserrat-Black.ttf", 44),
        caveat=False,
    )

    print(f"[{sid}] covers -> {pA}\n  {pB}\n  {pC}")

    # owner-locked pick -> final clean cover (no comparison label) into shorts/
    final = next((a.split("=")[1] for a in sys.argv if a.startswith("--final=")), None)
    if final == "A":
        im = bg_dark_card()
        build_common(
            im, sid, "A", font("BebasNeue-Regular.ttf", 108), font("Anton-Regular.ttf", 92),
            font("Montserrat-ExtraBold.ttf", 44), font("Montserrat-Black.ttf", 44),
            caveat=True, show_label=False,
        )
        rgb = Image.open(OUT / f"cover-{sid}-A.png").convert("RGB")
        out_jpg = ROOT / "shorts" / f"short-{sid}-cover.jpg"
        rgb.save(out_jpg, quality=95)
        print(f"[{sid}] final cover -> {out_jpg}")


if __name__ == "__main__":
    main()
