"""Fix SFX names from Mixkit slug links in HTML."""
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
    return s[:55] or "x"


def classify(title: str) -> str:
    t = title.lower()
    if any(k in t for k in ("paper", "page", "book", "coin", "cash", "money", "rustle", "flip", "card")):
        return "foley"
    if any(k in t for k in ("whoosh", "swoosh", "transition", "sweep", "swish", "riser", "wind", "fast")):
        return "trans"
    return "ui"


def main():
    id_to_slug = {}
    for html_path in QA.glob("mixkit-*.html"):
        html = html_path.read_text(encoding="utf-8", errors="replace")
        # /free-sound-effects/page-turn-single-1530/
        for m in re.finditer(r"/free-sound-effects/([a-z0-9-]+)-(\d+)/", html):
            slug, sid = m.group(1), m.group(2)
            if slug in ("download", "tag", "category"):
                continue
            id_to_slug[sid] = slug
        # also from preview path nearby titles? fallback: keep id
    print("mapped", len(id_to_slug))
    for k, v in list(id_to_slug.items())[:15]:
        print(k, v)

    lib_path = PROJECT / "assets" / "sfx-library.json"
    lib = json.loads(lib_path.read_text(encoding="utf-8"))
    new_lib = []
    for row in lib:
        sid = str(row.get("id", ""))
        # recover id from file
        m = re.search(r"-(\d+)\.mp3$", row.get("file", ""))
        if m:
            sid = m.group(1)
        slug = id_to_slug.get(sid, f"sfx-{sid}")
        title = slug.replace("-", " ")
        folder = classify(title + " " + slug)
        # also classify by page source if we know paper page
        new_name = f"{slug}.mp3"
        new_rel = f"assets/sfx/{folder}/{new_name}"
        old = PROJECT / row["file"]
        new_path = PROJECT / new_rel
        new_path.parent.mkdir(parents=True, exist_ok=True)
        if old.exists() and old.resolve() != new_path.resolve():
            if new_path.exists():
                new_path.unlink()
            shutil.move(str(old), str(new_path))
        elif not old.exists() and new_path.exists():
            pass
        new_lib.append({
            "id": sid,
            "file": new_rel,
            "title": title,
            "slug": slug,
            "folder": folder,
            "tags": [folder, "mixkit", "preview"],
            "download": row.get("download"),
            "license": "Mixkit Free License",
            "bytes": row.get("bytes"),
        })
        print(f"{sid} -> {folder}/{new_name}")
    lib_path.write_text(json.dumps(new_lib, ensure_ascii=False, indent=2), encoding="utf-8")
    print("total", len(new_lib))


if __name__ == "__main__":
    main()
