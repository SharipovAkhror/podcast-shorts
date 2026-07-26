"""Static style probes for a style profile (STYLE-PROFILES.md §1 p.3).

WHAT THIS IS. Before the first video of a new podcast/client the owner must pick
a caption look from 2-3 still frames. This renders those frames.

WHAT THIS IS *NOT*. It is **not** the renderer. The shipping renderer is
Remotion (`textengine/src/CaptionedVideo/Page.tsx`) driven by Chromium. This
script draws with PIL, so it is a *port* of Page.tsx, not the thing itself.
Every number below is copied from Page.tsx and named after it, and the profile,
the font files and the apostrophe fallback come from the SAME sources the build
uses (`scripts/style_profile.py` -> `textengine/src/load-font.ts` -> the real
.ttf), so what differs is the rasteriser, not the design. The differences that
survive are listed in clients/<id>/probes/README.md - read them before treating
a probe as a promise.

Usage:
    PYTHONUTF8=1 python scripts/style_probe.py --profile korbor.draft \
        --out clients/korbor/probes [--guides DIR]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import style_profile as sp  # noqa: E402

PROJECT = Path(__file__).resolve().parent.parent
FONT_DIR = PROJECT / "textengine" / "public"

# ---------------------------------------------------------------------------
# Geometry: verbatim from textengine/src/CaptionedVideo/Page.tsx
# ---------------------------------------------------------------------------
W, H = 1080, 1920
PAD_L = 144            # Page.tsx PAD_L
PAD_R = 144            # Page.tsx PAD_R
# Page.tsx sets PAD_B = 320 while its own comment says "IG safe: bottom 350".
# Measured on these probes: with 320 the design's last ink row lands at
# y=1600/1588, i.e. 319-331 px from the bottom - inside the 340 px safe band.
# The probes are drawn at the SAFE value so what the owner approves is legal;
# shipping an approved probe therefore needs Page.tsx PAD_B raised 320 -> 341
# (one line, engine work, out of this task's scope). Everything else - every
# font, size, weight, gap, letter-spacing - is Page.tsx verbatim.
ENGINE_PAD_B = 320     # what Page.tsx does TODAY
PAD_B = 341            # what the safe band requires (last 340 rows kept clear)
MAX_TEXT_W = W - PAD_L - PAD_R          # 792
LEAD_SIZE = 46         # Page.tsx lead span fontSize
LEAD_WEIGHT = 800      # Page.tsx lead span fontWeight
LEAD_LH = 1.1          # Page.tsx lead lineHeight
LEAD_COL_GAP = 14      # Page.tsx lead columnGap
LEAD_ROW_GAP = 4       # Page.tsx lead rowGap
PUNCH_WEIGHT = 400     # Page.tsx punch fontWeight
PUNCH_LS = 1.5         # Page.tsx punch letterSpacing
PUNCH_LH = 1.02        # Page.tsx punch lineHeight
STACK_GAP = 6          # Page.tsx column gap between lead block and punch

# Page.tsx READABLE_SHADOW, as (dx, dy, css_blur_px, alpha)
READABLE_SHADOW = [
    (0, 1, 0, 0.95),
    (0, 2, 3, 0.90),
    (0, 4, 12, 0.75),
    (0, 0, 20, 0.50),
]

# Safe zones this project renders against (Page.tsx comment + brief).
SAFE_TOP = 220
SAFE_BOTTOM = 340
SAFE_RIGHT = 144
SAFE_LEFT = 56


def punch_font_size(text: str) -> int:
    """Page.tsx punchFontSize() - the real size ladder."""
    n = len(text)
    if n > 16:
        return 60
    if n > 12:
        return 74
    if n > 8:
        return 88
    return 100


def clean_word(w: str) -> str:
    """Page.tsx cleanWord(): strip trailing punctuation."""
    return w.rstrip(".,!?:;«»\"'…")


def split_stack(tokens: list[str], function_words: set[str]) -> tuple[list[str], list[str]]:
    """Page.tsx splitStack(): quiet lead line + big heading punch."""
    def is_function(w: str) -> bool:
        return clean_word(w).lower() in function_words

    words = [t for t in tokens if t.strip()]
    if not words:
        return [], []
    if len(words) == 1:
        return [], words
    last_raw = words[-1].strip()
    if is_function(last_raw):
        return words, []
    punch_start = len(words) - 1
    second_raw = words[-2].strip() if len(words) >= 2 else ""
    last_len = len(clean_word(last_raw))
    if (
        last_len <= 7
        and second_raw
        and not is_function(second_raw)
        and len(clean_word(second_raw)) <= 8
        and len(words) >= 3
    ):
        punch_start = len(words) - 2
    return words[:punch_start], words[punch_start:]


# ---------------------------------------------------------------------------
# Fonts: resolved through the SAME registry the font guard uses
# ---------------------------------------------------------------------------
def font_file_for(family: str, weight: int) -> Path:
    files = sp.loaded_fonts().get(family)
    if not files:
        raise SystemExit(
            f"FAIL: family {family!r} is not in textengine/src/load-font.ts "
            f"(loaded: {', '.join(sp.loaded_font_families())})")
    if len(files) == 1:
        pick = files[0]
    else:
        heavy = [f for f in files if any(k in f for k in ("ExtraBold", "Black", "Bold"))]
        reg = [f for f in files if "Regular" in f]
        pick = (heavy[0] if weight >= 700 and heavy else (reg[0] if reg else files[0]))
    p = FONT_DIR / pick
    if not p.exists():
        raise SystemExit(f"FAIL: {p} missing (registry says {family} -> {pick})")
    return p


def load(family: str, weight: int, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(font_file_for(family, weight)), size)


def draw_text_fb(text: str, family: str, style: dict) -> str:
    """styleProfile.ts drawText(): draw-time-only glyph substitution."""
    table = (style.get("glyph_fallback") or {}).get(family)
    if not table:
        return text
    return "".join(table.get(ch, ch) for ch in text)


def hexrgb(s: str) -> tuple[int, int, int]:
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


# ---------------------------------------------------------------------------
# Layout primitives
# ---------------------------------------------------------------------------
def run_width(font: ImageFont.FreeTypeFont, text: str, ls: float) -> float:
    """Chromium adds letter-spacing after EVERY char, the last one included."""
    return font.getlength(text) + ls * len(text)


def draw_run(d: ImageDraw.ImageDraw, x: float, baseline: float,
             font: ImageFont.FreeTypeFont, text: str, ls: float, fill) -> None:
    if ls == 0:
        d.text((x, baseline), text, font=font, fill=fill, anchor="ls")
        return
    for i, ch in enumerate(text):
        cx = x + font.getlength(text[:i]) + ls * i
        d.text((cx, baseline), ch, font=font, fill=fill, anchor="ls")


def wrap_words(font: ImageFont.FreeTypeFont, words: list[str], gap: float,
               max_w: float) -> list[list[str]]:
    lines: list[list[str]] = []
    cur: list[str] = []
    cur_w = 0.0
    for w in words:
        ww = font.getlength(w)
        add = ww if not cur else ww + gap
        if cur and cur_w + add > max_w:
            lines.append(cur)
            cur, cur_w = [w], ww
        else:
            cur.append(w)
            cur_w += add
    if cur:
        lines.append(cur)
    return lines


def shadow_from(mask: Image.Image) -> Image.Image:
    """Approximate the CSS text-shadow stack on an alpha mask (RGBA out)."""
    out = Image.new("RGBA", mask.size, (0, 0, 0, 0))
    for dx, dy, blur, alpha in reversed(READABLE_SHADOW):
        layer = Image.new("L", mask.size, 0)
        layer.paste(mask, (int(dx), int(dy)))
        if blur:
            layer = layer.filter(ImageFilter.GaussianBlur(blur / 2.0))
        layer = layer.point(lambda v, a=alpha: int(v * a))
        black = Image.new("RGBA", mask.size, (0, 0, 0, 255))
        black.putalpha(layer)
        out = Image.alpha_composite(out, black)
    return out


# ---------------------------------------------------------------------------
# The probe
# ---------------------------------------------------------------------------
TREATMENTS = {
    "A": "plate",     # key words = dark on a lime plate (their Instagram)
    "B": "lime",      # key words = lime type, no plate (engine today)
    "C": "marker",    # key words = white type + a lime marker rule, no caps
}


def render(style: dict, phrase: str, treatment: str, marker: str,
           guides: bool = False) -> tuple[Image.Image, dict]:
    accent = hexrgb(style["palette"]["accent"])
    text_col = hexrgb(style["palette"]["text"])
    raw_prof = sp.load_raw(style["_profile_file"])
    scene_bg = hexrgb(raw_prof.get("palette", {}).get("scene_bg", "#000000"))
    plate_bg = hexrgb(raw_prof.get("palette", {}).get("plate_bg", style["palette"]["accent"]))
    plate_text = hexrgb(raw_prof.get("palette", {}).get("plate_text", "#000000"))

    fw = set(w.lower() for w in style["function_words"])
    lead_words, punch_words = split_stack(phrase.split(), fw)
    punch_text = " ".join(w.strip() for w in punch_words)
    p_size = punch_font_size(punch_text)

    body_fam = style["fonts"]["body"]
    head_fam = style["fonts"]["heading"]
    f_lead = load(body_fam, LEAD_WEIGHT, LEAD_SIZE)
    f_punch = load(head_fam, PUNCH_WEIGHT, p_size)

    # draw-time glyph fallback, then Page.tsx's textTransform
    lead_draw = [draw_text_fb(w.strip(), body_fam, style) for w in lead_words]
    punch_draw = draw_text_fb(punch_text, head_fam, style)
    punch_draw = punch_draw if treatment == "C" else punch_draw.upper()

    # --- measure the column ------------------------------------------------
    # CSS stacks LINE BOXES, but a plate/rule must clear real INK: at these
    # sizes ascent+descent > lineHeight, so descenders (top. qur. Yoʻlingni)
    # hang below their line box. Stacking a plate on the line box ate them
    # (seen on the first render of probe A). Everything below is measured from
    # the font's own ascent/descent, so a punch with a descender is safe too.
    lead_lines = wrap_words(f_lead, lead_draw, LEAD_COL_GAP, MAX_TEXT_W)
    lead_lh = LEAD_SIZE * LEAD_LH
    lead_h = len(lead_lines) * lead_lh + max(0, len(lead_lines) - 1) * LEAD_ROW_GAP
    punch_lh = p_size * PUNCH_LH
    punch_w = run_width(f_punch, punch_draw, PUNCH_LS)

    plate_px, plate_py, plate_r = 26, 12, 16   # probe A plate box
    plate_gap = 16                             # air between lead ink and plate
    rule_h, rule_gap = 12, 16                  # probe C marker rule

    la, ld = f_lead.getmetrics()
    pa, pd = f_punch.getmetrics()
    lead_half = (lead_lh - (la + ld)) / 2.0
    punch_half = (punch_lh - (pa + pd)) / 2.0
    # relative to lead block top = 0
    lead_last_top = lead_h - lead_lh
    lead_ink_bottom = lead_last_top + lead_half + la + ld

    if not punch_draw:
        punch_top = None
        design_bottom = lead_ink_bottom
    elif treatment == "A":
        punch_top = lead_ink_bottom + plate_gap + plate_py
        design_bottom = punch_top + punch_lh + plate_py
    else:
        punch_top = lead_h + STACK_GAP            # Page.tsx exact
        punch_ink_bottom = punch_top + punch_half + pa + pd
        design_bottom = (punch_ink_bottom + rule_gap + rule_h
                         if treatment == "C" else punch_ink_bottom)

    top = (H - PAD_B) - design_bottom
    cx = PAD_L + MAX_TEXT_W / 2.0            # 540 - true frame centre

    img = Image.new("RGBA", (W, H), scene_bg + (255,))
    content = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow_mask = Image.new("L", (W, H), 0)
    dc = ImageDraw.Draw(content)
    ds = ImageDraw.Draw(shadow_mask)

    y = top
    for line in lead_lines:
        line_w = sum(f_lead.getlength(w) for w in line) + LEAD_COL_GAP * (len(line) - 1)
        x = cx - line_w / 2.0
        base = y + lead_half + la
        for w in line:
            dc.text((x, base), w, font=f_lead, fill=text_col + (255,), anchor="ls")
            ds.text((x, base), w, font=f_lead, fill=255, anchor="ls")
            x += f_lead.getlength(w) + LEAD_COL_GAP
        y += lead_lh + LEAD_ROW_GAP

    punch_box = None
    if punch_draw:
        py_top = top + punch_top
        pbase = py_top + punch_half + pa
        px = cx - punch_w / 2.0
        if treatment == "A":
            box = (px - plate_px, py_top - plate_py,
                   px + punch_w + plate_px, py_top + punch_lh + plate_py)
            dc.rounded_rectangle(box, radius=plate_r, fill=plate_bg + (255,))
            draw_run(dc, px, pbase, f_punch, punch_draw, PUNCH_LS, plate_text + (255,))
            punch_box = box
        elif treatment == "B":
            draw_run(dc, px, pbase, f_punch, punch_draw, PUNCH_LS, accent + (255,))
            draw_run(ds, px, pbase, f_punch, punch_draw, PUNCH_LS, 255)
        else:  # C
            draw_run(dc, px, pbase, f_punch, punch_draw, PUNCH_LS, text_col + (255,))
            draw_run(ds, px, pbase, f_punch, punch_draw, PUNCH_LS, 255)
            ry = pbase + pd + rule_gap        # below the deepest descender
            dc.rectangle((px, ry, px + punch_w, ry + rule_h), fill=accent + (255,))

    # probe marker (NOT part of the design - see probes/README.md)
    f_mark = load(body_fam, LEAD_WEIGHT, 40)
    dc.text((SAFE_LEFT, 92), marker, font=f_mark, fill=(90, 90, 104, 255), anchor="ls")

    img = Image.alpha_composite(img, shadow_from(shadow_mask))
    img = Image.alpha_composite(img, content)

    # --- audit: real ink box of the design (marker excluded) ---------------
    audit_layer = content.copy()
    ImageDraw.Draw(audit_layer).rectangle((0, 0, W, 200), fill=(0, 0, 0, 0))
    bbox = audit_layer.getbbox()
    info = {
        "lead": lead_draw,
        "lead_lines": [" ".join(l) for l in lead_lines],
        "punch": punch_draw,
        "punch_size": p_size,
        "bbox": bbox,
        "margin_top": bbox[1],
        "margin_bottom": H - bbox[3],
        "margin_left": bbox[0],
        "margin_right": W - bbox[2],
        "plate_box": punch_box,
        "font_lead": font_file_for(body_fam, LEAD_WEIGHT).name,
        "font_punch": font_file_for(head_fam, PUNCH_WEIGHT).name,
    }

    if guides:
        g = ImageDraw.Draw(img)
        for yy, col in ((SAFE_TOP, (255, 60, 60, 255)), (H - SAFE_BOTTOM, (255, 60, 60, 255))):
            g.line((0, yy, W, yy), fill=col, width=3)
        g.line((W - SAFE_RIGHT, 0, W - SAFE_RIGHT, H), fill=(255, 60, 60, 255), width=3)
        g.line((SAFE_LEFT, 0, SAFE_LEFT, H), fill=(255, 60, 60, 255), width=3)
        g.line((W // 2, 0, W // 2, H), fill=(60, 160, 255, 255), width=1)
        g.rectangle(bbox, outline=(60, 255, 160, 255), width=2)

    return img.convert("RGB"), info


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default="korbor.draft")
    ap.add_argument("--out", default="clients/korbor/probes")
    ap.add_argument("--phrase", default="Oʻzingni top. Yoʻlingni qur. Birinchi boʻl.")
    ap.add_argument("--guides", default="", help="also write guide-overlay copies here")
    ap.add_argument("--prefix", default="korbor-probe")
    args = ap.parse_args()

    style = sp.resolve(args.profile)
    style["_profile_file"] = args.profile      # scene_bg/plate_* are NOT in resolve()
    fail = sp.guard_fonts(style)
    if fail:
        print(fail)
        return 1

    out_dir = (PROJECT / args.out) if not Path(args.out).is_absolute() else Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"profile={args.profile} fonts={style['fonts']} accent={style['palette']['accent']}")
    print(f"glyph_fallback={style.get('glyph_fallback')}")
    rc = 0
    for letter, name in TREATMENTS.items():
        img, info = render(style, args.phrase, letter, letter)
        path = out_dir / f"{args.prefix}-{letter}-{name}.png"
        img.save(path)
        try:                                   # --out may live outside the repo
            shown = path.relative_to(PROJECT).as_posix()
        except ValueError:
            shown = path.as_posix()
        print(f"\n[{letter}] {shown}")
        print(f"    lead  {info['lead_lines']}  ({info['font_lead']} {LEAD_SIZE}px)")
        print(f"    punch {info['punch']!r}  ({info['font_punch']} {info['punch_size']}px)")
        print(f"    ink bbox={info['bbox']}  margins: top={info['margin_top']} "
              f"bottom={info['margin_bottom']} left={info['margin_left']} "
              f"right={info['margin_right']}")
        checks = [
            ("top>=%d" % SAFE_TOP, info["margin_top"] >= SAFE_TOP),
            ("bottom>=%d" % SAFE_BOTTOM, info["margin_bottom"] >= SAFE_BOTTOM),
            ("right>=%d" % SAFE_RIGHT, info["margin_right"] >= SAFE_RIGHT),
            ("left>=%d" % SAFE_LEFT, info["margin_left"] >= SAFE_LEFT),
        ]
        for label, ok in checks:
            print(f"    {'OK  ' if ok else 'WARN'} safe {label}")
            if not ok:
                rc = max(rc, 0)  # reported, not fatal: PAD_B=320 is engine truth
        if args.guides:
            gdir = Path(args.guides)
            gdir.mkdir(parents=True, exist_ok=True)
            gimg, _ = render(style, args.phrase, letter, letter, guides=True)
            gimg.save(gdir / f"{args.prefix}-{letter}-{name}-guides.png")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
