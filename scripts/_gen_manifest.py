#!/usr/bin/env python3
"""Generate assets/MANIFEST.md from local libraries + disk scan."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    lines: list[str] = []
    lines.append("# assets/MANIFEST.md — что должно лежать локально (не всё в git)")
    lines.append("")
    lines.append("> Авто-снимок. Обновлять: `python scripts/_gen_manifest.py`")
    lines.append("> Перенос: `PORTABILITY.md`.")
    lines.append("")
    lines.append("## Критично для конвейера")
    lines.append("")
    lines.append("| Путь | В git? | Зачем |")
    lines.append("|---|---|---|")
    crit = [
        ("podcast/podcast-full-1080.mp4", "нет", "HD исходник"),
        ("podcast/podcast.uz.vtt", "да", "титры-правда"),
        ("tools/ffmpeg-8.1.2-essentials_build/bin/ffmpeg.exe", "нет", "рендер"),
        ("tools/deno", "нет", "yt-dlp/deno"),
        ("textengine/node_modules", "нет", "Remotion"),
        (".env", "нет", "TELEGRAM/GEMINI"),
    ]
    for path, git, why in crit:
        p = ROOT / path
        mark = "OK" if p.exists() else "MISSING"
        lines.append(f"| `{path}` | {git} | {why} · **{mark}** |")

    lines.append("")
    lines.append("## Музыка (beds)")
    lines.append("")
    music = json.loads((ROOT / "assets/music-library.json").read_text(encoding="utf-8"))
    lines.append(f"Записей в library: **{len(music)}**")
    lines.append("")
    lines.append("| id | file | on disk | role/mood |")
    lines.append("|---|---|---|---|")
    for m in music:
        fp = m.get("file", "")
        on = "yes" if (ROOT / fp).is_file() else "NO"
        role = m.get("role") or m.get("mood") or ""
        lines.append(f"| {m.get('id')} | `{fp}` | {on} | {role} |")

    lines.append("")
    lines.append("## B-roll")
    lines.append("")
    bdisk = list((ROOT / "assets/broll").rglob("*.mp4"))
    lib = json.loads((ROOT / "assets/broll-library.json").read_text(encoding="utf-8"))
    lines.append(f"На диске mp4: **{len(bdisk)}** · в library: **{len(lib)}**")
    by_tag: Counter[str] = Counter()
    for e in lib:
        for t in e.get("tags") or ["?"]:
            by_tag[t] += 1
    lines.append("")
    lines.append("| tag | library count |")
    lines.append("|---|---|")
    for t, c in by_tag.most_common():
        lines.append(f"| {t} | {c} |")
    cats = Counter(p.parent.name for p in bdisk)
    lines.append("")
    lines.append("| folder | mp4 |")
    lines.append("|---|---|")
    for k, v in sorted(cats.items()):
        lines.append(f"| {k} | {v} |")

    lines.append("")
    lines.append("## SFX / fonts / icons")
    lines.append("")
    sfx = [p for p in (ROOT / "assets/sfx").rglob("*") if p.is_file()]
    fonts = [p for p in (ROOT / "assets/fonts").glob("*") if p.is_file()]
    icons = [p for p in (ROOT / "assets/icons").rglob("*") if p.is_file()]
    lines.append(f"- sfx files: {len(sfx)}")
    lines.append(f"- fonts: {len(fonts)}")
    lines.append(f"- icons files: {len(icons)}")
    lines.append("")
    lines.append("## Заметки")
    lines.append("")
    lines.append("- drama-156: **не дефолт** (owner rejected); свой трек на ролик.")
    lines.append("- Докачка b-roll: `python scripts/fetch_broll.py`")
    lines.append("- Лицензии Mixkit — source URL в library json.")
    lines.append("")

    out = ROOT / "assets" / "MANIFEST.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
