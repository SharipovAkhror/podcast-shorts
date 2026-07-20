"""Style profiles for podcast-specific look (STYLE-PROFILES.md, ENGINE-FIXME §5).

Each podcast gets style/profiles/<id>.json. make_short embeds resolved `style`
into NN-words.json; Remotion Page/index read colors/fonts/money/SFX from it.
Missing style_profile → otizim (backward compatible for existing O·TIZIM shorts).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PROJECT = Path(__file__).resolve().parent.parent
PROFILES_DIR = PROJECT / "style" / "profiles"
DEFAULT_ID = "otizim"
# Canonical O·TIZIM source; any other vtt path = "foreign" podcast.
DEFAULT_VTT_SUFFIX = "podcast/podcast.uz.vtt"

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

    return {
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
