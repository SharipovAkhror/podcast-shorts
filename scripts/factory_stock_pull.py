"""Deep pull of free natural SFX, music beds, icons for the content factory.

Usage:
  PYTHONUTF8=1 python scripts/factory_stock_pull.py sfx
  PYTHONUTF8=1 python scripts/factory_stock_pull.py music
  PYTHONUTF8=1 python scripts/factory_stock_pull.py icons
  PYTHONUTF8=1 python scripts/factory_stock_pull.py all
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)
LIB_SFX = PROJECT / "assets" / "sfx-library.json"
LIB_MUSIC = PROJECT / "assets" / "music-library.json"
LIB_ICONS = PROJECT / "assets" / "icons-library.json"


def curl(url: str, binary: bool = False, timeout: int = 60) -> bytes | str:
    r = subprocess.run(
        ["curl", "-sL", "-A", UA, "--max-time", str(timeout), "--fail", url],
        capture_output=True,
    )
    if r.returncode != 0:
        raise RuntimeError(f"curl fail {r.returncode}: {url[:120]}")
    return r.stdout if binary else r.stdout.decode("utf-8", errors="replace")


def load_lib(path: Path) -> list:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return []


def save_lib(path: Path, rows: list) -> None:
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


def slugify(name: str) -> str:
    s = name.lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:80] or "item"


# ---------- SFX ----------
SFX_PAGES = [
    "https://mixkit.co/free-sound-effects/paper/",
    "https://mixkit.co/free-sound-effects/whoosh/",
    "https://mixkit.co/free-sound-effects/swoosh/",
    "https://mixkit.co/free-sound-effects/click/",
    "https://mixkit.co/free-sound-effects/transition/",
    "https://mixkit.co/free-sound-effects/interface/",
    "https://mixkit.co/free-sound-effects/technology/",
    "https://mixkit.co/free-sound-effects/money/",
    "https://mixkit.co/free-sound-effects/notification/",
    "https://mixkit.co/free-sound-effects/ui/",
    "https://mixkit.co/free-sound-effects/typewriter/",
    "https://mixkit.co/free-sound-effects/keyboard/",
]

# Prefer human/foley-ish names; skip epic trailer words later
WANT_KEYWORDS = [
    "paper", "page", "book", "whoosh", "swoosh", "soft", "air", "click",
    "tick", "button", "typewriter", "keyboard", "coin", "money", "cash",
    "transition", "sweep", "pop", "tap", "ui", "interface", "notify",
    "alert", "ding", "chime", "shimmer", "swish", "flip", "rustle",
]
SKIP_KEYWORDS = [
    "epic", "trailer", "orchestra", "horror", "scream", "gun", "explosion",
    "braam", "monster", "laser big", "war",
]


def classify_sfx(title: str) -> tuple[str, str]:
    t = title.lower()
    if any(k in t for k in ("paper", "page", "book", "rustle", "flip", "coin", "cash", "money")):
        return "foley", t
    if any(k in t for k in ("whoosh", "swoosh", "transition", "sweep", "swish", "riser")):
        return "trans", t
    return "ui", t


def discover_mixkit_sfx() -> list[dict]:
    found: dict[str, dict] = {}
    for page in SFX_PAGES:
        try:
            html = curl(page)
        except Exception as e:
            print(f"  page fail {page}: {e}")
            continue
        # Common patterns on Mixkit SFX pages
        for m in re.finditer(
            r'href="(/free-sound-effects/download/(\d+)/?\?[^"]*filename=([^"&]+))"',
            html,
        ):
            path, sid, fname = m.group(1), m.group(2), urllib.parse.unquote(m.group(3))
            found[sid] = {
                "id": sid,
                "filename": fname,
                "download": "https://mixkit.co" + path.replace("&amp;", "&"),
                "page": page,
            }
        for m in re.finditer(
            r'https://assets\.mixkit\.co/sfx/download/([^\s"\']+\.mp3)',
            html,
        ):
            fname = m.group(1).split("/")[-1]
            sid = re.sub(r"\W+", "-", fname)
            found[sid] = {
                "id": sid,
                "filename": fname,
                "download": "https://assets.mixkit.co/sfx/download/" + m.group(1),
                "page": page,
            }
        # item pages
        for m in re.finditer(r'href="(/free-sound-effects/[a-z0-9-]+-(\d+)/)"', html):
            item_path, sid = m.group(1), m.group(2)
            if sid in found:
                continue
            found[sid] = {
                "id": sid,
                "filename": "",
                "download": "",
                "item": "https://mixkit.co" + item_path,
                "page": page,
            }
        print(f"  scrape {page.split('/')[-2]}: total unique ids {len(found)}")
        time.sleep(0.3)
    # resolve item pages without direct download
    for sid, row in list(found.items()):
        if row.get("download"):
            continue
        item = row.get("item")
        if not item:
            continue
        try:
            html = curl(item)
        except Exception:
            continue
        m = re.search(
            r'href="(/free-sound-effects/download/\d+/\?[^"]*filename=([^"&]+))"',
            html,
        )
        if m:
            row["download"] = "https://mixkit.co" + m.group(1).replace("&amp;", "&")
            row["filename"] = urllib.parse.unquote(m.group(2))
        else:
            m2 = re.search(
                r'https://assets\.mixkit\.co/sfx/download/([^\s"\']+\.mp3)',
                html,
            )
            if m2:
                row["download"] = "https://assets.mixkit.co/sfx/download/" + m2.group(1)
                row["filename"] = m2.group(1).split("/")[-1]
        time.sleep(0.15)
    return [r for r in found.values() if r.get("download")]


def score_sfx(title: str) -> int:
    t = title.lower()
    if any(k in t for k in SKIP_KEYWORDS):
        return -100
    score = 0
    for k in WANT_KEYWORDS:
        if k in t:
            score += 3
    if "soft" in t or "light" in t or "short" in t or "small" in t:
        score += 2
    if "epic" in t or "cinematic tunnel" in t:
        score -= 5
    return score


def cmd_sfx(_args) -> None:
    print("== Discover Mixkit SFX ==")
    items = discover_mixkit_sfx()
    print(f"downloadable: {len(items)}")
    # rank
    ranked = []
    for it in items:
        title = it.get("filename") or it.get("id")
        sc = score_sfx(title)
        if sc < 1:
            continue
        folder, _ = classify_sfx(title)
        ranked.append((sc, folder, it, title))
    ranked.sort(key=lambda x: -x[0])
    # take diverse top
    picked = []
    used_names = set()
    for sc, folder, it, title in ranked:
        slug = slugify(Path(title).stem if title.endswith(".mp3") else title)
        if slug in used_names:
            continue
        used_names.add(slug)
        picked.append((sc, folder, it, title, slug))
        if len(picked) >= 28:
            break

    lib = load_lib(LIB_SFX)
    have = {r.get("id") for r in lib}
    for sc, folder, it, title, slug in picked:
        if it["id"] in have:
            print(f"  skip have {slug}")
            continue
        dest_dir = PROJECT / "assets" / "sfx" / folder
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f"{slug}.mp3"
        try:
            data = curl(it["download"], binary=True, timeout=90)
            if len(data) < 1000:
                print(f"  tiny file skip {slug} {len(data)}")
                continue
            dest.write_bytes(data)
            row = {
                "id": it["id"],
                "file": str(dest.relative_to(PROJECT)).replace("\\", "/"),
                "title": title,
                "tags": [folder, "mixkit", "natural-ish"],
                "source": it.get("item") or it.get("page"),
                "download": it["download"],
                "license": "Mixkit Free License",
                "score": sc,
                "bytes": len(data),
            }
            lib.append(row)
            print(f"  OK [{sc}] {folder}/{slug}.mp3 ({len(data)} bytes)")
        except Exception as e:
            print(f"  FAIL {slug}: {e}")
        time.sleep(0.25)
    save_lib(LIB_SFX, lib)
    print(f"SFX library entries: {len(lib)}")


# ---------- MUSIC ----------
MUSIC_PAGES = [
    "https://mixkit.co/free-stock-music/ambient/",
    "https://mixkit.co/free-stock-music/tag/calm/",
    "https://mixkit.co/free-stock-music/tag/corporate/",
    "https://mixkit.co/free-stock-music/mood/relaxed/",
    "https://mixkit.co/free-stock-music/tag/soft/",
    "https://mixkit.co/free-stock-music/hip-hop/",
]


def discover_mixkit_music() -> list[dict]:
    found: dict[str, dict] = {}
    for page in MUSIC_PAGES:
        try:
            html = curl(page)
        except Exception as e:
            print(f"  music page fail {page}: {e}")
            continue
        for m in re.finditer(r'href="(/free-stock-music/[a-z0-9-]+-(\d+)/)"', html):
            path, mid = m.group(1), m.group(2)
            found[mid] = {
                "id": mid,
                "item": "https://mixkit.co" + path,
                "page": page,
                "slug": path.strip("/").split("/")[-1],
            }
        print(f"  music scrape {page}: {len(found)} ids")
        time.sleep(0.3)
    out = []
    for mid, row in found.items():
        try:
            html = curl(row["item"])
        except Exception:
            continue
        m = re.search(
            r'href="(/free-stock-music/download/\d+/\?[^"]*filename=([^"&]+))"',
            html,
        )
        if m:
            row["download"] = "https://mixkit.co" + m.group(1).replace("&amp;", "&")
            row["filename"] = urllib.parse.unquote(m.group(2))
            out.append(row)
        else:
            m2 = re.search(
                r'https://assets\.mixkit\.co/music/download/([^\s"\']+\.mp3)',
                html,
            )
            if m2:
                row["download"] = "https://assets.mixkit.co/music/download/" + m2.group(1)
                row["filename"] = m2.group(1).split("/")[-1]
                out.append(row)
        time.sleep(0.2)
    return out


MUSIC_WANT = [
    "calm", "soft", "ambient", "corporate", "relax", "chill", "lofi", "lo-fi",
    "piano", "inspiring", "hope", "gentle", "peace", "dream", "light", "smooth",
    "business", "modern", "clean", "minimal", "pad", "meditation",
]
MUSIC_SKIP = [
    "epic", "trailer", "battle", "horror", "trap hard", "aggressive", "dark techno",
    "sport", "action", "war", "metal",
]


def score_music(title: str, page: str) -> int:
    t = (title + " " + page).lower()
    if any(k in t for k in MUSIC_SKIP):
        return -50
    sc = 0
    for k in MUSIC_WANT:
        if k in t:
            sc += 4
    if "ambient" in t or "calm" in t or "corporate" in t or "relax" in t:
        sc += 5
    return sc


def cmd_music(_args) -> None:
    print("== Discover Mixkit music beds ==")
    items = discover_mixkit_music()
    print(f"downloadable music: {len(items)}")
    ranked = []
    for it in items:
        title = it.get("filename") or it.get("slug") or it["id"]
        sc = score_music(title, it.get("page", ""))
        if sc < 4:
            continue
        ranked.append((sc, it, title))
    ranked.sort(key=lambda x: -x[0])
    lib = load_lib(LIB_MUSIC)
    have = {r.get("id") for r in lib}
    dest_dir = PROJECT / "assets" / "music" / "beds"
    dest_dir.mkdir(parents=True, exist_ok=True)
    n = 0
    for sc, it, title in ranked:
        if it["id"] in have:
            continue
        slug = slugify(Path(title).stem if str(title).endswith(".mp3") else title)
        dest = dest_dir / f"{slug}.mp3"
        try:
            data = curl(it["download"], binary=True, timeout=120)
            if len(data) < 50_000:
                print(f"  tiny music skip {slug}")
                continue
            dest.write_bytes(data)
            lib.append({
                "id": it["id"],
                "file": str(dest.relative_to(PROJECT)).replace("\\", "/"),
                "title": title,
                "mood": "relief-clarity-candidate",
                "tags": ["bed", "mixkit", "calm-ish"],
                "source": it.get("item"),
                "license": "Mixkit Free License",
                "score": sc,
                "bytes": len(data),
            })
            print(f"  OK music [{sc}] {slug}.mp3 ({len(data)})")
            n += 1
            if n >= 8:
                break
        except Exception as e:
            print(f"  FAIL music {slug}: {e}")
        time.sleep(0.3)
    save_lib(LIB_MUSIC, lib)
    print(f"Music library entries: {len(lib)}")


# ---------- ICONS ----------
ICON_SPECS = [
    # set, name, slug
    ("lucide", "factory", "factory"),
    ("lucide", "warehouse", "warehouse"),
    ("lucide", "handshake", "handshake"),
    ("lucide", "chart-line", "chart-line"),
    ("lucide", "badge-dollar-sign", "money"),
    ("lucide", "triangle-alert", "warning"),
    ("lucide", "circle-check", "check"),
    ("lucide", "clock", "clock"),
    ("lucide", "users", "users"),
    ("lucide", "phone", "phone"),
    ("lucide", "shield", "shield"),
    ("lucide", "file-text", "file-text"),
    ("lucide", "settings", "gear"),
    ("lucide", "building-2", "building"),
    ("lucide", "bot", "bot"),
    ("lucide", "headset", "headset"),
    ("lucide", "server", "server"),
    ("lucide", "sparkles", "sparkles"),
    ("ph", "factory", "ph-factory"),
    ("ph", "handshake", "ph-handshake"),
    ("ph", "currency-dollar", "ph-dollar"),
    ("ph", "warning", "ph-warning"),
    ("ph", "chart-line-up", "ph-chart"),
    ("ph", "buildings", "ph-buildings"),
    ("material-symbols", "call-center", "ms-call-center"),
    ("material-symbols", "smart-toy", "ms-ai"),
    ("material-symbols", "payments", "ms-payments"),
    ("material-symbols", "account-balance", "ms-bank"),
]


def cmd_icons(_args) -> None:
    print("== Iconify gold icons ==")
    dest_dir = PROJECT / "assets" / "icons" / "flat"
    dest_dir.mkdir(parents=True, exist_ok=True)
    lib = load_lib(LIB_ICONS)
    have = {r.get("slug") for r in lib}
    for set_name, icon, slug in ICON_SPECS:
        if slug in have:
            print(f"  skip {slug}")
            continue
        url = (
            f"https://api.iconify.design/{set_name}/{icon}.svg"
            f"?color=%23E8C84A&height=512"
        )
        try:
            data = curl(url, binary=True, timeout=30)
            text = data.decode("utf-8", errors="replace")
            if "<svg" not in text.lower() or len(data) < 80:
                # try without color param
                url2 = f"https://api.iconify.design/{set_name}/{icon}.svg?height=512"
                data = curl(url2, binary=True, timeout=30)
                text = data.decode("utf-8", errors="replace")
                if "<svg" not in text.lower():
                    print(f"  FAIL not svg {set_name}/{icon}")
                    continue
            dest = dest_dir / f"{slug}.svg"
            dest.write_bytes(data)
            lib.append({
                "slug": slug,
                "set": set_name,
                "icon": icon,
                "file": str(dest.relative_to(PROJECT)).replace("\\", "/"),
                "color": "#E8C84A",
                "source": url,
                "license": f"Iconify / {set_name} open license",
                "bytes": len(data),
            })
            print(f"  OK {slug} ({len(data)}b)")
        except Exception as e:
            print(f"  FAIL {set_name}/{icon}: {e}")
        time.sleep(0.1)
    save_lib(LIB_ICONS, lib)
    print(f"Icons: {len(lib)}")


def cmd_all(args) -> None:
    cmd_sfx(args)
    cmd_music(args)
    cmd_icons(args)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["sfx", "music", "icons", "all"])
    args = ap.parse_args()
    {"sfx": cmd_sfx, "music": cmd_music, "icons": cmd_icons, "all": cmd_all}[args.cmd](args)


if __name__ == "__main__":
    main()
