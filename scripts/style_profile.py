"""Style profiles for podcast-specific look (STYLE-PROFILES.md, ENGINE-FIXME §5).

Each podcast gets style/profiles/<id>.json. make_short embeds resolved `style`
into NN-words.json; Remotion Page/index read colors/fonts/money/SFX from it.
Missing style_profile → otizim (backward compatible for existing O·TIZIM shorts).

FONT GUARD + APOSTROPHE FALLBACK (ENGINE-FIXME §8) — how it works, in one place
because the decision must be documented somewhere an agent will actually read:

1. `textengine/src/load-font.ts` is the ONLY registry of loadable families. It is
   parsed here (`loaded_fonts()`), so nothing is duplicated and nothing is
   hardcoded: add a FontFace line there and the family becomes legal everywhere.
2. `guard_fonts()` FAILS the build when a profile names a family the loader does
   not load (or whose .ttf is missing on disk). Before this, Chromium silently
   fell back to a system font — that is how a client ships in the wrong
   typeface with exit code 0.
3. Glyph coverage is **measured from the real cmap of the real .ttf**
   (`font_codepoints()`, a ~50-line sfnt/cmap reader — no new pip dependency),
   NOT from a list of font names. A profile may override the measurement with
   an explicit `"glyph_fallback": {"<family>": {"ʻ": "‘"}}` block for cases we
   cannot measure, but nobody has to maintain such a table by hand.
4. When the active font has no U+02BB / U+02BC, `glyph_fallback_for_style()`
   emits a family → {source char: replacement char} map into the `style` block
   of NN-words.json and make_short prints a WARN naming font and substitution.
   The Remotion side (`CaptionedVideo/styleProfile.ts applyGlyphFallback`)
   applies it **at draw time only**. The vtt, words.json `words[]` and every
   plan keep the correct Uzbek U+02BB — substitution never touches source text.
"""
from __future__ import annotations

import json
import re
import struct
from pathlib import Path
from typing import Any

PROJECT = Path(__file__).resolve().parent.parent
PROFILES_DIR = PROJECT / "style" / "profiles"
DEFAULT_ID = "otizim"
# Canonical O·TIZIM source; any other vtt path = "foreign" podcast.
DEFAULT_VTT_SUFFIX = "podcast/podcast.uz.vtt"

# --- font registry / glyph coverage (ENGINE-FIXME §8) ------------------------
LOAD_FONT_TS = PROJECT / "textengine" / "src" / "load-font.ts"
FONT_PUBLIC_DIR = PROJECT / "textengine" / "public"
# Uzbek modifier letters -> typographic quotes of the SAME shape (turned comma /
# comma). Order = preference; ASCII apostrophe is the last resort so a word is
# never rendered with a missing glyph box.
APOSTROPHE_FALLBACK: dict[int, tuple[int, ...]] = {
    0x02BB: (0x2018, 0x27),   # ʻ  oʻ/gʻ  -> ‘ -> '
    0x02BC: (0x2019, 0x27),   # ʼ         -> ’ -> '
}
_CONST_RE = re.compile(r'export\s+const\s+([A-Za-z_$][\w$]*)\s*=\s*"([^"]+)"\s*;')
_FACE_RE = re.compile(
    r'new\s+FontFace\(\s*([A-Za-z_$][\w$]*)\s*,[\s\S]{0,240}?'
    r'staticFile\(\s*"([^"]+\.ttf)"\s*\)',
)

FUNCTION_WORDS_UZ = [
    "u", "va", "biz", "bir", "bu", "ham", "uchun", "yoki", "men", "sen",
    "ular", "shu", "esa", "ya'ni", "lekin", "ammo", "yana", "juda",
    "narsani", "narsa", "qilib",
]


def profiles_dir() -> Path:
    return PROFILES_DIR


def list_profile_ids() -> list[str]:
    if not PROFILES_DIR.is_dir():
        return []
    return sorted(p.stem for p in PROFILES_DIR.glob("*.json"))


def _sfnt_tables(data: bytes) -> dict[str, tuple[int, int]]:
    if len(data) < 12:
        raise ValueError("not a font file (too short)")
    if data[:4] == b"ttcf":
        raise ValueError("TrueType collections (.ttc) are not supported here")
    num = struct.unpack(">H", data[4:6])[0]
    out: dict[str, tuple[int, int]] = {}
    for i in range(num):
        off = 12 + i * 16
        tag, _chk, o, ln = struct.unpack(">4sIII", data[off:off + 16])
        out[tag.decode("latin-1")] = (o, ln)
    return out


def _cmap_codepoints(data: bytes) -> set[int]:
    """Every codepoint present in the font's cmap (formats 4 and 12).

    Deliberately dependency-free: fontTools is not installed and adding a pip
    dependency is not allowed here. Formats 4 + 12 cover every Google-Fonts ttf
    we ship; an unknown subtable is skipped, never guessed.
    """
    tables = _sfnt_tables(data)
    if "cmap" not in tables:
        return set()
    base = tables["cmap"][0]
    n = struct.unpack(">H", data[base + 2:base + 4])[0]
    cps: set[int] = set()
    for i in range(n):
        rec = base + 4 + i * 8
        _plat, _enc, off = struct.unpack(">HHI", data[rec:rec + 8])
        sub = base + off
        fmt = struct.unpack(">H", data[sub:sub + 2])[0]
        if fmt == 4:
            seg_x2 = struct.unpack(">H", data[sub + 6:sub + 8])[0]
            seg = seg_x2 // 2
            ends = struct.unpack(">%dH" % seg, data[sub + 14:sub + 14 + seg_x2])
            s0 = sub + 14 + seg_x2 + 2
            starts = struct.unpack(">%dH" % seg, data[s0:s0 + seg_x2])
            for a, b in zip(starts, ends):
                if a == 0xFFFF:
                    continue
                cps.update(range(a, min(b, 0xFFFE) + 1))
        elif fmt == 12:
            groups = struct.unpack(">I", data[sub + 12:sub + 16])[0]
            for g in range(groups):
                o = sub + 16 + g * 12
                a, b, _gid = struct.unpack(">III", data[o:o + 12])
                cps.update(range(a, min(b, 0x10FFFF) + 1))
    return cps


_CP_CACHE: dict[str, frozenset[int]] = {}


def font_codepoints(ttf: Path) -> frozenset[int]:
    """Codepoints the given .ttf really covers (cached by path+mtime+size)."""
    st = ttf.stat()
    key = f"{ttf}|{st.st_mtime_ns}|{st.st_size}"
    hit = _CP_CACHE.get(key)
    if hit is None:
        hit = frozenset(_cmap_codepoints(ttf.read_bytes()))
        _CP_CACHE[key] = hit
    return hit


_FONTS_CACHE: dict[str, dict[str, list[str]]] = {}


def loaded_fonts() -> dict[str, list[str]]:
    """family name → .ttf file names, parsed from textengine/src/load-font.ts.

    load-font.ts is the single source of truth for what the renderer can use;
    duplicating the list in Python would drift silently (exactly the class of
    bug ENGINE-FIXME §8.3 is about).
    """
    if not LOAD_FONT_TS.exists():
        raise FileNotFoundError(f"font loader not found: {LOAD_FONT_TS}")
    src = LOAD_FONT_TS.read_text(encoding="utf-8")
    st = LOAD_FONT_TS.stat()
    key = f"{st.st_mtime_ns}|{st.st_size}"
    hit = _FONTS_CACHE.get(key)
    if hit is not None:
        return hit
    consts = {m.group(1): m.group(2) for m in _CONST_RE.finditer(src)}
    fonts: dict[str, list[str]] = {}
    for m in _FACE_RE.finditer(src):
        ident, ttf = m.group(1), m.group(2)
        family = consts.get(ident)
        if not family:
            continue
        fonts.setdefault(family, [])
        if ttf not in fonts[family]:
            fonts[family].append(ttf)
    if not fonts:
        raise ValueError(
            f"parsed 0 FontFace entries from {LOAD_FONT_TS} - the loader format "
            "changed; fix style_profile._FACE_RE before shipping (a silent empty "
            "registry would fail every profile)")
    _FONTS_CACHE[key] = fonts
    return fonts


def loaded_font_families() -> list[str]:
    return sorted(loaded_fonts())


def family_codepoints(family: str) -> frozenset[int]:
    """Codepoints usable for a family = present in EVERY registered weight.

    One weight missing the glyph is still a silent per-character system-font
    swap in the frame, so the whole family is treated as lacking it.

    Coverage is DATA, never policy: an unreadable/absent registry or font file
    yields "claims nothing" here, and guard_fonts() is what makes noise.
    """
    try:
        files = loaded_fonts().get(family) or []
    except (OSError, ValueError):
        return frozenset()
    sets: list[frozenset[int]] = []
    for f in files:
        p = FONT_PUBLIC_DIR / f
        if not p.exists():
            continue
        try:
            sets.append(font_codepoints(p))
        except (OSError, ValueError, struct.error):
            return frozenset()
    if not sets:
        return frozenset()
    return frozenset.intersection(*sets) if len(sets) > 1 else sets[0]


def guard_fonts(style: dict[str, Any]) -> str | None:
    """ENGINE-FIXME §8.3: FAIL when a profile names a font the engine can't load.

    Silent system fallback = a client shipped in the wrong typeface with exit 0.
    Returns a FAIL message (with the list of loaded families) or None.
    """
    fonts = (style or {}).get("fonts") or {}
    try:
        registry = loaded_fonts()
    except (OSError, ValueError) as e:
        return f"FAIL: cannot read the font registry: {e}"
    families = sorted(registry)
    bad: list[str] = []
    for role in ("heading", "body", "money"):
        name = str(fonts.get(role) or "").strip()
        if not name:
            continue
        if name not in registry:
            bad.append(f"{role}={name!r} not loaded")
            continue
        missing_files = [f for f in registry[name]
                         if not (FONT_PUBLIC_DIR / f).exists()]
        if missing_files:
            bad.append(f"{role}={name!r} missing file(s) "
                       f"{', '.join(missing_files)} in {FONT_PUBLIC_DIR}")
            continue
        for f in registry[name]:
            try:
                font_codepoints(FONT_PUBLIC_DIR / f)
            except (OSError, ValueError, struct.error) as e:
                bad.append(f"{role}={name!r} file {f} is not a readable ttf: {e}")
    if not bad:
        return None
    pid = str((style or {}).get("id") or "?")
    return (
        f"FAIL: style profile {pid!r} names font(s) the engine does not load: "
        + "; ".join(bad)
        + ". Loaded families: " + ", ".join(families)
        + f". Add a FontFace line in {LOAD_FONT_TS.relative_to(PROJECT).as_posix()} "
        "(+ the .ttf and its OFL licence in textengine/public/) or pick a loaded "
        "family - a silent system fallback would ship the wrong typeface "
        "(ENGINE-FIXME §8.3)."
    )


def glyph_fallback_for_font(family: str) -> dict[str, str]:
    """{source char: replacement char} for chars this family really lacks.

    Measured from the cmap. Empty dict = font covers everything we substitute,
    so nothing is emitted and nothing changes downstream.
    """
    covered = family_codepoints(family)
    if not covered:
        return {}
    out: dict[str, str] = {}
    for src, candidates in APOSTROPHE_FALLBACK.items():
        if src in covered:
            continue
        for cand in candidates:
            if cand in covered:
                out[chr(src)] = chr(cand)
                break
    return out


def glyph_fallback_for_style(
    style: dict[str, Any],
    override: Any = None,
) -> dict[str, dict[str, str]]:
    """family → {char: replacement} for every font this profile actually uses.

    `override` is the profile's optional `glyph_fallback` block: a hand-written
    coverage statement wins over measurement (escape hatch for a font we cannot
    read). Measurement is the default so no table has to be maintained by hand.
    """
    fonts = (style or {}).get("fonts") or {}
    ov = override if isinstance(override, dict) else {}
    out: dict[str, dict[str, str]] = {}
    for role in ("heading", "body", "money"):
        family = str(fonts.get(role) or "").strip()
        if not family or family in out:
            continue
        if family in ov:
            table = {str(k): str(v) for k, v in (ov[family] or {}).items()
                     if str(k) and str(v)}
        else:
            table = glyph_fallback_for_font(family)
        if table:
            out[family] = table
    return out


def load_raw(profile_id: str) -> dict[str, Any]:
    path = PROFILES_DIR / f"{profile_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"style profile not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"style profile must be object: {path}")
    return data


def _expand_function_words(raw: Any) -> list[str]:
    if raw is None or raw == "uz":
        return list(FUNCTION_WORDS_UZ)
    if isinstance(raw, list):
        return [str(w).lower() for w in raw]
    if isinstance(raw, str) and raw.strip():
        # unknown lang key → uz until we add more packs
        if raw.strip().lower() in ("uz", "uz-latn", "uzbek"):
            return list(FUNCTION_WORDS_UZ)
        return list(FUNCTION_WORDS_UZ)
    return list(FUNCTION_WORDS_UZ)


def resolve(profile_id: str | None = None) -> dict[str, Any]:
    """Load profile and return Remotion-ready `style` block (all fields filled)."""
    pid = (profile_id or DEFAULT_ID).strip() or DEFAULT_ID
    raw = load_raw(pid)

    fonts = raw.get("fonts") or {}
    palette = raw.get("palette") or {}
    money = raw.get("money") or {}
    money_map = money.get("map") or {}

    # Normalize money map entries
    norm_map: dict[str, dict[str, str]] = {}
    for k, v in money_map.items():
        if not isinstance(v, dict):
            continue
        entry: dict[str, str] = {"text": str(v.get("text", k))}
        if v.get("unit"):
            entry["unit"] = str(v["unit"])
        role = str(v.get("role") or "accent")
        entry["role"] = role if role in ("accent", "money_pos") else "accent"
        norm_map[str(k)] = entry

    sfx_set = str(raw.get("sfx_set") or pid or "otizim").strip() or "otizim"

    out = {
        "id": str(raw.get("id") or pid),
        "fonts": {
            "heading": str(fonts.get("heading") or "Anton"),
            "body": str(fonts.get("body") or "Montserrat"),
            "money": str(fonts.get("money") or "Montserrat Black"),
        },
        "palette": {
            "accent": str(palette.get("accent") or "#E8C84A"),
            "money_pos": str(palette.get("money_pos") or "#50FF50"),
            "text": str(palette.get("text") or "#FFFFFF"),
        },
        "money": {
            "unit_suffix": str(money.get("unit_suffix") or "/ oy"),
            "map": norm_map,
        },
        "sfx_set": sfx_set,
        "function_words": _expand_function_words(raw.get("function_words")),
        "caption_lang": str(raw.get("caption_lang") or "uz-latn"),
    }
    # ENGINE-FIXME §8.2: render-layer apostrophe fallback, measured from the
    # real cmap. The key is emitted ONLY when a font actually lacks a glyph, so
    # profiles whose fonts cover oʻ/gʻ (otizim, osonish) keep a byte-identical
    # `style` block in NN-words.json.
    fallback = glyph_fallback_for_style(out, raw.get("glyph_fallback"))
    if fallback:
        out["glyph_fallback"] = fallback
    return out


def is_default_vtt(vtt_rel: str | None) -> bool:
    """True if this is the O·TIZIM canonical transcript path."""
    if not vtt_rel:
        return True
    p = str(vtt_rel).replace("\\", "/").lstrip("./")
    return p == DEFAULT_VTT_SUFFIX or p.endswith("/" + DEFAULT_VTT_SUFFIX)


def guard_style_profile(cfg: dict[str, Any]) -> str | None:
    """Return FAIL message if foreign podcast lacks its own style_profile.

    O·TIZIM defaults (empty / otizim) only allowed for default podcast.uz.vtt.
    """
    vtt = cfg.get("vtt")
    if is_default_vtt(vtt):
        return None
    sp = cfg.get("style_profile")
    if sp is None or str(sp).strip() == "" or str(sp).strip().lower() == DEFAULT_ID:
        return (
            "FAIL: new podcast requires own style_profile "
            "(STYLE-PROFILES.md / ENGINE-FIXME §5). "
            f"vtt={vtt!r}, style_profile={sp!r}"
        )
    pid = str(sp).strip()
    path = PROFILES_DIR / f"{pid}.json"
    if not path.exists():
        return f"FAIL: style_profile {pid!r} not found at {path}"
    return None


def money_display_glyphs(raw: str, style: dict[str, Any] | None = None) -> int:
    """Glyph count for letter-build hold timing (mirrors Page moneySpec)."""
    n = (raw or "").strip()
    if style:
        m = (style.get("money") or {}).get("map") or {}
        if n in m and m[n].get("text"):
            return len(m[n]["text"])
    # otizim legacy fallbacks if style omitted
    if n == "1500":
        return len("$1500")
    if n == "75":
        return len("75M")
    if n == "6-7":
        return len("6–7M")
    if n == "9-10":
        return len("9–10M")
    return len(n)
