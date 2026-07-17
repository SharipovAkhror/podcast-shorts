"""Resolve Mixkit SFX human names from download pages; rename files."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0"


def curl(url: str) -> str:
    r = subprocess.run(
        ["curl.exe", "-sL", "-A", UA, "--max-time", "25", url],
        capture_output=True,
    )
    return r.stdout.decode("utf-8", errors="replace")


def slugify(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:55] or "x"


def classify(title: str) -> str:
    t = title.lower()
    if any(k in t for k in ("paper", "page", "book", "coin", "cash", "money", "rustle", "flip", "card", "write")):
        return "foley"
    if any(k in t for k in ("whoosh", "swoosh", "transition", "sweep", "swish", "riser", "wind", "fast", "air")):
        return "trans"
    return "ui"


def resolve(sid: str) -> dict:
    url = f"https://mixkit.co/free-sound-effects/download/{sid}/?context=item+grid"
    html = curl(url)
    title = None
    m = re.search(r"<title>([^<]+)</title>", html, re.I)
    if m:
        title = m.group(1)
        title = re.sub(r"\s*[|\-–].*Mixkit.*$", "", title, flags=re.I).strip()
        title = re.sub(r"^Download\s+", "", title, flags=re.I).strip()
    h1 = re.search(r"<h1[^>]*>([^<]+)</h1>", html, re.I)
    if h1:
        title = h1.group(1).strip()
    # og:title
    og = re.search(r'property="og:title"\s+content="([^"]+)"', html)
    if og:
        title = og.group(1).strip()
    slug_m = re.search(rf"/free-sound-effects/([a-z0-9-]+)-{sid}/?", html)
    slug = slug_m.group(1) if slug_m else None
    fn = re.search(r"filename=([^&\"']+\.mp3)", html)
    filename = fn.group(1) if fn else None
    if not title and slug:
        title = slug.replace("-", " ")
    if not title:
        title = f"sfx {sid}"
    return {"id": sid, "title": title, "slug": slug or slugify(title), "filename": filename, "html_len": len(html)}


def main():
    lib_path = PROJECT / "assets" / "sfx-library.json"
    lib = json.loads(lib_path.read_text(encoding="utf-8"))
    new_lib = []
    for row in lib:
        sid = str(row.get("id", ""))
        m = re.search(r"(\d+)\.mp3$", row.get("file", ""))
        if m:
            sid = m.group(1)
        info = resolve(sid)
        title = info["title"]
        # clean junk titles
        if title.lower() in ("download free sfx", "mixkit", "free sfx"):
            title = info["slug"].replace("-", " ") if info.get("slug") else f"sfx {sid}"
        folder = classify(title)
        new_name = f"{slugify(title)}-{sid}.mp3"
        new_rel = f"assets/sfx/{folder}/{new_name}"
        old = PROJECT / row["file"]
        # also try ui/sfx-ID
        if not old.exists():
            alt = PROJECT / f"assets/sfx/ui/sfx-{sid}.mp3"
            if alt.exists():
                old = alt
        new_path = PROJECT / new_rel
        new_path.parent.mkdir(parents=True, exist_ok=True)
        if old.exists() and old.resolve() != new_path.resolve():
            if new_path.exists():
                new_path.unlink()
            shutil.move(str(old), str(new_path))
        print(f"{sid}: {title} -> {folder}/{new_name} (html {info['html_len']})")
        new_lib.append({
            "id": sid,
            "file": new_rel if new_path.exists() or old.exists() else row["file"],
            "title": title,
            "slug": info["slug"],
            "folder": folder,
            "tags": [folder, "mixkit"],
            "download": row.get("download"),
            "license": "Mixkit Free License",
            "bytes": row.get("bytes"),
        })
    lib_path.write_text(json.dumps(new_lib, ensure_ascii=False, indent=2), encoding="utf-8")
    print("done", len(new_lib))


if __name__ == "__main__":
    main()
