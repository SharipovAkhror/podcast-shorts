"""YouTube-style outro card for shorts (OUT-2, owner redesign 2026-07-17).

Owner: the plain thumbnail didn't read as YouTube. This builds a real
YouTube-card look: thumbnail + red play button + duration badge + channel
avatar/name + video title + red CTA pill. Signals "go watch on YouTube".

build_youtube_outro(cfg, fonts_dir, thumb_path, out_png) -> Path
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
YT_RED = (255, 0, 0)
GOLD = (232, 200, 74)
WHITE = (255, 255, 255)
MUTED = (176, 170, 160)
DARK = (10, 10, 12)


def _font(fonts_dir, name, size):
    return ImageFont.truetype(str(Path(fonts_dir) / name), size)


def _edge(d, xy, text, fnt, fill, anchor="mm"):
    x, y = xy
    for dx, dy in [(0, 2), (0, 4), (2, 3), (-2, 3), (0, 7)]:
        d.text((x + dx, y + dy), text, font=fnt, fill=(0, 0, 0), anchor=anchor)
    d.text((x, y), text, font=fnt, fill=fill, anchor=anchor)


def _cover_crop(im, tw, th):
    iw, ih = im.size
    tr, sr = tw / th, iw / ih
    if sr > tr:
        nw = int(ih * tr); im = im.crop(((iw - nw)//2, 0, (iw + nw)//2, ih))
    else:
        nh = int(iw / tr); im = im.crop((0, (ih - nh)//2, iw, (ih + nh)//2))
    return im.resize((tw, th), Image.Resampling.LANCZOS)


def build_youtube_outro(cfg, fonts_dir, thumb_path, out_png):
    channel = cfg.get("yt_channel", "Uch Avlod")
    handle = cfg.get("yt_handle", "@uchavlod_uz")
    title = cfg.get("yt_title", "Tizimchilar moshenikmi?")
    duration = cfg.get("yt_duration", "41:36")
    cta = cfg.get("yt_cta", "YouTube'da to'liq epizod")

    # background: warm dark + soft glow
    im = Image.new("RGB", (W, H), DARK)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([120, 380, W - 120, 1180], fill=(46, 40, 26, 255))
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    im = Image.alpha_composite(im.convert("RGBA"), glow).convert("RGB")
    d = ImageDraw.Draw(im)

    # eyebrow
    _edge(d, (W // 2, 372), "TO'LIQ EPIZOD", _font(fonts_dir, "BebasNeue-Regular.ttf", 60), GOLD)

    # thumbnail card
    tw, th = 936, 527
    tx, ty = (W - tw) // 2, 452
    thumb = _cover_crop(Image.open(thumb_path).convert("RGB"), tw, th)
    radius = 26
    mask = Image.new("L", (tw, th), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, tw, th], radius=radius, fill=255)
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        [tx - 8, ty + 16, tx + tw + 8, ty + th + 30], radius=radius + 8, fill=(0, 0, 0, 210))
    shadow = shadow.filter(ImageFilter.GaussianBlur(26))
    im = Image.alpha_composite(im.convert("RGBA"), shadow).convert("RGB")
    im.paste(thumb, (tx, ty), mask)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([tx, ty, tx + tw, ty + th], radius=radius, outline=(70, 62, 44), width=2)

    # red YouTube play button (the recognizable signal)
    pbw, pbh = 184, 128
    pcx, pcy = W // 2, ty + th // 2
    pb = [pcx - pbw // 2, pcy - pbh // 2, pcx + pbw // 2, pcy + pbh // 2]
    # subtle dark scrim behind for contrast
    scrim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(scrim).ellipse([pcx - 190, pcy - 150, pcx + 190, pcy + 150], fill=(0, 0, 0, 90))
    scrim = scrim.filter(ImageFilter.GaussianBlur(40))
    im = Image.alpha_composite(im.convert("RGBA"), scrim).convert("RGB")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle(pb, radius=30, fill=YT_RED)
    tri = [(pcx - 26, pcy - 34), (pcx - 26, pcy + 34), (pcx + 38, pcy)]
    d.polygon(tri, fill=WHITE)

    # duration badge (bottom-right inside thumb)
    fbadge = _font(fonts_dir, "Montserrat-ExtraBold.ttf", 30)
    bw = d.textlength(duration, font=fbadge)
    bx2, by2 = tx + tw - 18, ty + th - 18
    d.rounded_rectangle([bx2 - bw - 22, by2 - 44, bx2, by2], radius=8, fill=(0, 0, 0))
    d.text((bx2 - 11, by2 - 22), duration, font=fbadge, fill=WHITE, anchor="rm")

    # channel row: avatar + name, centered
    fname = _font(fonts_dir, "Montserrat-Black.ttf", 44)
    av_r = 42
    name_w = d.textlength(channel, font=fname)
    gap = 20
    group_w = av_r * 2 + gap + name_w
    gx = (W - group_w) / 2
    cy = ty + th + 92
    # avatar circle (gold ring, monogram)
    d.ellipse([gx, cy - av_r, gx + av_r * 2, cy + av_r], fill=(28, 24, 16), outline=GOLD, width=3)
    initials = "".join([w[0] for w in channel.split()[:2]]).upper() or "UA"
    d.text((gx + av_r, cy), initials, font=_font(fonts_dir, "Montserrat-Black.ttf", 34),
           fill=GOLD, anchor="mm")
    _edge(d, (gx + av_r * 2 + gap + name_w / 2, cy), channel, fname, WHITE)

    # video title
    ftitle = _font(fonts_dir, "Montserrat-Black.ttf", 50)
    _edge(d, (W // 2, cy + 96), title, ftitle, WHITE)

    # red CTA pill
    fcta = _font(fonts_dir, "Montserrat-ExtraBold.ttf", 40)
    cta_w = d.textlength(cta, font=fcta)
    # play glyph + text
    pill_pad_x, glyph_w, glyph_gap = 44, 46, 22
    pill_w = pill_pad_x * 2 + glyph_w + glyph_gap + cta_w
    pill_h = 104
    px = (W - pill_w) / 2
    py = cy + 200
    d.rounded_rectangle([px, py, px + pill_w, py + pill_h], radius=pill_h // 2, fill=YT_RED)
    # small white play triangle
    gcx = px + pill_pad_x + glyph_w / 2
    gcy = py + pill_h / 2
    d.polygon([(gcx - 16, gcy - 20), (gcx - 16, gcy + 20), (gcx + 22, gcy)], fill=WHITE)
    d.text((px + pill_pad_x + glyph_w + glyph_gap, py + pill_h / 2), cta,
           font=fcta, fill=WHITE, anchor="lm")

    # handle
    d.text((W // 2, py + pill_h + 54), handle,
           font=_font(fonts_dir, "Montserrat-ExtraBold.ttf", 30), fill=MUTED, anchor="mm")

    im.save(out_png, quality=95)
    return out_png


if __name__ == "__main__":
    import sys
    root = Path(__file__).resolve().parent.parent
    out = build_youtube_outro(
        {}, root / "assets" / "fonts",
        root / "podcast" / "episode-thumb.jpg",
        root / "build" / "outro-yt-test.png")
    print(out)
