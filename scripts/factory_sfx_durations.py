"""Measure SFX durations; write pick list for short-01."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
FF = PROJECT / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"


def dur(path: Path) -> float:
    r = subprocess.run([str(FF), "-i", str(path)], capture_output=True, text=True)
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
    if not m:
        return 0.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def main():
    rows = []
    for p in sorted((PROJECT / "assets" / "sfx").rglob("*.mp3")):
        d = dur(p)
        rel = p.relative_to(PROJECT).as_posix()
        rows.append({"dur": round(d, 3), "file": rel, "bytes": p.stat().st_size, "folder": p.parent.name})
    rows.sort(key=lambda x: x["dur"])
    out = PROJECT / "research" / "factory" / "qa" / "sfx-durations.json"
    out.write_text(json.dumps(rows, indent=2), encoding="utf-8")

    # picks
    ticks = [r for r in rows if r["dur"] <= 0.25 and r["folder"] in ("ui", "sfx")]
    short_ui = [r for r in rows if 0.05 <= r["dur"] <= 0.45 and "click" in r["file"] or r["folder"] == "ui"]
    whoosh = [r for r in rows if "whoosh" in r["file"] or r["folder"] == "trans"]
    paper = [r for r in rows if "paper" in r["file"] or r["folder"] == "foley"]

    picks = {
        "letter_build_tick": (ticks or short_ui)[:3],
        "cut_whoosh": sorted(whoosh, key=lambda x: abs(x["dur"] - 0.35))[:3],
        "paper_foley": sorted(paper, key=lambda x: x["dur"])[:5],
        "outro_hop": [r for r in rows if 0.08 <= r["dur"] <= 0.35][:5],
        "all_shortest": rows[:10],
    }
    pick_path = PROJECT / "research" / "factory" / "qa" / "SFX-PICKS-SHORT-01.md"
    lines = ["# SFX picks short-01 (by duration)", ""]
    for k, items in picks.items():
        lines.append(f"## {k}")
        for r in items:
            lines.append(f"- `{r['file']}` — {r['dur']}s")
        lines.append("")
    pick_path.write_text("\n".join(lines), encoding="utf-8")
    print("wrote", out, pick_path)
    for r in rows[:8]:
        print(f"{r['dur']:.3f}s {r['file']}")


if __name__ == "__main__":
    main()
