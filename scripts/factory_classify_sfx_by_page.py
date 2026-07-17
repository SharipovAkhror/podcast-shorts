"""Classify SFX by which Mixkit category page listed them; rename sensibly."""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
QA = PROJECT / "research" / "factory" / "qa"

PAGE_FOLDER = {
    "mixkit-paper.html": ("foley", "paper"),
    "mixkit-whoosh.html": ("trans", "whoosh"),
    "mixkit-click.html": ("ui", "click"),
    "mixkit-ambient.html": ("ui", "misc"),
    "mixkit-calm.html": ("ui", "misc"),
}


def main():
    id_meta = {}
    for page, (folder, tag) in PAGE_FOLDER.items():
        p = QA / page
        if not p.exists():
            continue
        html = p.read_text(encoding="utf-8", errors="replace")
        ids = set(re.findall(r"/free-sound-effects/download/(\d+)/", html))
        ids |= set(re.findall(r"active_storage/sfx/(\d+)/", html))
        for sid in ids:
            # prefer paper/whoosh over misc if multi
            if sid not in id_meta or folder in ("foley", "trans"):
                id_meta[sid] = {"folder": folder, "tag": tag, "page": page}
        print(page, len(ids), "sample", list(ids)[:8])

    lib_path = PROJECT / "assets" / "sfx-library.json"
    lib = json.loads(lib_path.read_text(encoding="utf-8"))
    new_lib = []
    for row in lib:
        sid = str(row.get("id", ""))
        m = re.search(r"(\d+)(?:-\d+)?\.mp3$", Path(row["file"]).name)
        if m:
            sid = m.group(1)
        meta = id_meta.get(sid, {"folder": "ui", "tag": "mixkit"})
        folder = meta["folder"]
        tag = meta["tag"]
        new_name = f"{tag}-{sid}.mp3"
        new_rel = f"assets/sfx/{folder}/{new_name}"
        # find existing file
        candidates = [
            PROJECT / row["file"],
            PROJECT / f"assets/sfx/ui/sfx-{sid}.mp3",
            PROJECT / f"assets/sfx/ui/sfx-{sid}-{sid}.mp3",
            PROJECT / f"assets/sfx/ui/{sid}-preview.mp3",
        ]
        # glob
        for g in (PROJECT / "assets" / "sfx").rglob(f"*{sid}*.mp3"):
            candidates.append(g)
        old = next((c for c in candidates if c.exists()), None)
        new_path = PROJECT / new_rel
        new_path.parent.mkdir(parents=True, exist_ok=True)
        if old and old.resolve() != new_path.resolve():
            if new_path.exists():
                new_path.unlink()
            shutil.move(str(old), str(new_path))
            print(f"move {old.name} -> {new_rel}")
        elif new_path.exists():
            print(f"have {new_rel}")
        else:
            print(f"MISSING {sid}")
            new_rel = row["file"]
        new_lib.append({
            "id": sid,
            "file": new_rel,
            "title": f"{tag} {sid}",
            "folder": folder,
            "tags": [folder, tag, "mixkit"],
            "download": row.get("download"),
            "license": "Mixkit Free License",
            "bytes": row.get("bytes"),
            "use_hint": {
                "foley": "paper/money human",
                "trans": "cut whoosh soft",
                "ui": "tick click letter-build",
            }.get(folder, ""),
        })
    lib_path.write_text(json.dumps(new_lib, ensure_ascii=False, indent=2), encoding="utf-8")
    # summary
    from collections import Counter
    c = Counter(r["folder"] for r in new_lib)
    print("by folder", dict(c))


if __name__ == "__main__":
    main()
