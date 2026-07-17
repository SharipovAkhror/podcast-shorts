"""Label Mixkit SFX/music with human titles from scraped HTML; reclassify folders."""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
QA = PROJECT / "research" / "factory" / "qa"


def slugify(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:60] or "x"


def parse_sfx_titles() -> dict[str, str]:
    """id -> title from mixkit html pages."""
    mapping = {}
    for html_path in QA.glob("mixkit-*.html"):
        html = html_path.read_text(encoding="utf-8", errors="replace")
        # pattern: download/1530/ near title text
        # Mixkit cards often: aria-label or item title then download id
        for m in re.finditer(
            r'/free-sound-effects/download/(\d+)/[^"]*".{0,400}?>([^<]{3,80})</',
            html,
            re.S,
        ):
            sid, title = m.group(1), re.sub(r"\s+", " ", m.group(2)).strip()
            if title and sid not in mapping:
                mapping[sid] = title
        for m in re.finditer(
            r'>([^<]{3,80})</a>\s*<a[^>]+/free-sound-effects/download/(\d+)/',
            html,
            re.S,
        ):
            title, sid = re.sub(r"\s+", " ", m.group(1)).strip(), m.group(2)
            if title and sid not in mapping:
                mapping[sid] = title
        # active_storage/sfx/ID/
        for m in re.finditer(
            r'active_storage/sfx/(\d+)/(\d+)-preview\.mp3',
            html,
        ):
            sid = m.group(1)
            # find nearby title within 500 chars before
            idx = m.start()
            window = html[max(0, idx - 800) : idx]
            tm = re.findall(r'>([A-Za-z][^<]{2,70})</', window)
            if tm and sid not in mapping:
                # last text before url often title
                for t in reversed(tm):
                    t = t.strip()
                    if len(t) > 3 and "mixkit" not in t.lower() and "download" not in t.lower():
                        mapping[sid] = t
                        break
        # data attributes
        for m in re.finditer(r'data-item-id="(\d+)"[^>]*data-item-name="([^"]+)"', html):
            mapping[m.group(1)] = m.group(2)
        for m in re.finditer(r'data-item-name="([^"]+)"[^>]*data-item-id="(\d+)"', html):
            mapping[m.group(2)] = m.group(1)
    return mapping


def parse_music_titles() -> dict[str, str]:
    mapping = {}
    for html_path in QA.glob("mixkit-*.html"):
        html = html_path.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(
            r'/free-stock-music/download/(\d+)/',
            html,
        ):
            sid = m.group(1)
            idx = m.start()
            window = html[max(0, idx - 1000) : idx]
            tm = re.findall(r'>([A-Za-z][^<]{2,80})</', window)
            if tm and sid not in mapping:
                for t in reversed(tm):
                    t = t.strip()
                    if len(t) > 3 and "mixkit" not in t.lower() and "download" not in t.lower() and "play" not in t.lower():
                        mapping[sid] = t
                        break
        for m in re.finditer(r'data-item-id="(\d+)"[^>]*data-item-name="([^"]+)"', html):
            mapping[m.group(1)] = m.group(2)
    return mapping


def classify(title: str) -> str:
    t = title.lower()
    if any(k in t for k in ("paper", "page", "book", "coin", "cash", "money", "rustle", "flip")):
        return "foley"
    if any(k in t for k in ("whoosh", "swoosh", "transition", "sweep", "swish", "riser", "wind")):
        return "trans"
    return "ui"


def main():
    sfx_map = parse_sfx_titles()
    music_map = parse_music_titles()
    print("sfx titles", len(sfx_map), list(sfx_map.items())[:10])
    print("music titles", len(music_map), list(music_map.items())[:10])

    # rewrite sfx library with titles + move to folders by class
    lib_path = PROJECT / "assets" / "sfx-library.json"
    lib = json.loads(lib_path.read_text(encoding="utf-8")) if lib_path.exists() else []
    new_lib = []
    for row in lib:
        # file like assets/sfx/ui/1101-preview.mp3
        m = re.search(r"/(\d+)-preview\.mp3$", row.get("file", ""))
        sid = m.group(1) if m else row.get("id", "")
        title = sfx_map.get(sid, row.get("title", sid))
        folder = classify(title)
        old = PROJECT / row["file"]
        new_name = f"{slugify(title)}-{sid}.mp3"
        new_rel = f"assets/sfx/{folder}/{new_name}"
        new_path = PROJECT / new_rel
        new_path.parent.mkdir(parents=True, exist_ok=True)
        if old.exists():
            if new_path.resolve() != old.resolve():
                shutil.move(str(old), str(new_path))
        row2 = {
            **row,
            "id": sid,
            "title": title,
            "file": new_rel,
            "tags": [folder, "mixkit", "preview"],
            "folder": folder,
        }
        new_lib.append(row2)
        print(f"SFX {sid}: {title} -> {folder}/{new_name}")
    lib_path.write_text(json.dumps(new_lib, ensure_ascii=False, indent=2), encoding="utf-8")

    # music
    mlib_path = PROJECT / "assets" / "music-library.json"
    mlib = json.loads(mlib_path.read_text(encoding="utf-8")) if mlib_path.exists() else []
    new_m = []
    beds = PROJECT / "assets" / "music" / "beds"
    for row in mlib:
        m = re.search(r"/(\d+)\.mp3$", row.get("file", ""))
        mid = m.group(1) if m else row.get("id", "")
        title = music_map.get(mid, row.get("title", mid))
        new_name = f"{slugify(title)}-{mid}.mp3"
        old = PROJECT / row["file"]
        new_rel = f"assets/music/beds/{new_name}"
        new_path = PROJECT / new_rel
        if old.exists() and new_path.resolve() != old.resolve():
            shutil.move(str(old), str(new_path))
        # mood guess
        low = title.lower()
        if any(k in low for k in ("calm", "soft", "relax", "peace", "dream", "ambient", "gentle")):
            mood = "relief-clarity"
        elif any(k in low for k in ("hope", "inspire", "uplift", "positive")):
            mood = "warm-hope"
        elif any(k in low for k in ("corp", "business", "tech", "modern")):
            mood = "premium-business"
        else:
            mood = "candidate-listen"
        row2 = {**row, "id": mid, "title": title, "file": new_rel, "mood": mood}
        new_m.append(row2)
        print(f"MUSIC {mid}: {title} [{mood}]")
    mlib_path.write_text(json.dumps(new_m, ensure_ascii=False, indent=2), encoding="utf-8")
    print("done")


if __name__ == "__main__":
    main()
