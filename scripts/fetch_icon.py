"""Fetch a real, human-made icon from Iconify (keyless) in brand gold.

Only DESIGNER icon sets (Phosphor/Tabler/Lucide/Heroicons...) — generative/AI
icons are FORBIDDEN in this project (AGENTS.md law 2026-07-17 v3).

Usage:
  python scripts/fetch_icon.py ph:x-bold cross
  python scripts/fetch_icon.py ph:arrow-right-bold arrow-right --color %23E8C84A
  python scripts/fetch_icon.py tabler:trending-up trend-up

Saves assets/icons/flat/<slug>.svg and logs to assets/icons-library.json.
Iconify sets: ph=Phosphor, tabler=Tabler, lucide=Lucide, heroicons, mdi, ...
"""
import json
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
FLAT = PROJECT / "assets" / "icons" / "flat"
LIB = PROJECT / "assets" / "icons-library.json"
GOLD = "%23E8C84A"  # soft gold, url-encoded #
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")

# Iconify set -> its open license (for the log; all free for commercial use)
SET_LICENSE = {
    "ph": "Phosphor (MIT)", "tabler": "Tabler (MIT)", "lucide": "Lucide (ISC)",
    "heroicons": "Heroicons (MIT)", "mdi": "Material Design Icons (Apache-2.0)",
}


def fetch(spec: str, slug: str, color: str = GOLD, height: int = 512) -> None:
    if ":" not in spec:
        sys.exit("spec must be <set>:<icon>, e.g. ph:x-bold")
    iset, icon = spec.split(":", 1)
    FLAT.mkdir(parents=True, exist_ok=True)
    out = FLAT / f"{slug}.svg"
    url = f"https://api.iconify.design/{iset}/{icon}.svg?color={color}&height={height}"
    r = subprocess.run(["curl", "-s", "-L", "-A", UA, url],
                       capture_output=True, text=True)
    svg = r.stdout
    if not svg.lstrip().startswith("<svg"):
        sys.exit(f"FAIL {spec}: not an SVG (icon name wrong?) -> {svg[:120]}")
    out.write_text(svg, encoding="utf-8")
    lib = json.loads(LIB.read_text(encoding="utf-8")) if LIB.exists() else []
    lib = [e for e in lib if e.get("slug") != slug]  # replace same slug
    lib.append({
        "slug": slug, "set": iset, "icon": icon,
        "file": f"assets/icons/flat/{slug}.svg",
        "color": color.replace("%23", "#"), "source": url,
        "license": SET_LICENSE.get(iset, f"{iset} (Iconify open)"),
        "bytes": len(svg.encode("utf-8")),
    })
    LIB.write_text(json.dumps(lib, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK {spec} -> {out}  ({len(svg)} bytes)  [{SET_LICENSE.get(iset, iset)}]")


def main() -> None:
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(0)
    spec, slug = sys.argv[1], sys.argv[2]
    color = GOLD
    height = 512
    if "--color" in sys.argv:
        color = sys.argv[sys.argv.index("--color") + 1]
    if "--height" in sys.argv:
        height = int(sys.argv[sys.argv.index("--height") + 1])
    fetch(spec, slug, color, height)


if __name__ == "__main__":
    main()
