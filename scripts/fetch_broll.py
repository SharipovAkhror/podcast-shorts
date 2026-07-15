"""B-roll fetcher: keyless stock sources -> assets/broll/ + broll-library.json.

Sources (no API key required):
  - Mixkit (mixkit.co): free license, direct CDN mp4 (720p), scraped from HTML.
  - Openverse (api.openverse.org): CC photos, anonymous API.

Usage:
  python scripts/fetch_broll.py search "typing keyboard"      # list candidates
  python scripts/fetch_broll.py thumbs "typing keyboard"      # contact sheet of thumbs
  python scripts/fetch_broll.py get <id> --tag office --slug typing-hands
  python scripts/fetch_broll.py photos "factory workers"      # openverse photo search

Agent workflow (taste loop): search -> thumbs -> LOOK at the sheet -> get.
Every download is logged in assets/broll-library.json with source + license.
"""
import argparse
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
BROLL = PROJECT / "assets" / "broll"
LIB = PROJECT / "assets" / "broll-library.json"
FFMPEG = PROJECT / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")

MIXKIT_SEARCH = "https://mixkit.co/free-stock-video/?q={q}"
MIXKIT_CAT = "https://mixkit.co/free-stock-video/{cat}/"


def http_get(url, binary=False, timeout=40):
    # curl instead of urllib: Cloudflare TLS-fingerprints python's ssl stack
    # (urllib gets SSL EOF where curl passes).
    r = subprocess.run(
        ["curl", "-s", "-L", "-A", UA, "--max-time", str(timeout),
         "--fail", url],
        capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"curl failed ({r.returncode}) for {url}")
    return r.stdout if binary else r.stdout.decode("utf-8", errors="replace")


def mixkit_candidates(query):
    """Parse Mixkit search results: [(id, slug-title, thumb_url), ...]."""
    # Mixkit's search lives at /free-stock-video/<hyphenated-query>/ ;
    # the ?q= form silently returns the generic catalog.
    q = query.strip().lower().replace(" ", "-")
    html = http_get(MIXKIT_CAT.format(cat=q))
    # Item links look like /free-stock-video/<slug>-<id>/ and near them sit
    # assets.mixkit.co/videos/<id>/<id>-thumb-360-0.jpg previews.
    items = {}
    for m in re.finditer(r'href="/free-stock-video/([a-z0-9-]+)-(\d+)/"', html):
        slug, vid = m.group(1), m.group(2)
        items[vid] = slug
    out = []
    for vid, slug in items.items():
        thumb = f"https://assets.mixkit.co/videos/{vid}/{vid}-thumb-360-0.jpg"
        mp4 = f"https://assets.mixkit.co/videos/{vid}/{vid}-720.mp4"
        out.append({"id": vid, "slug": slug, "thumb": thumb, "mp4": mp4})
    return out


def cmd_search(args):
    cands = mixkit_candidates(args.query)
    if not cands:
        print("NO RESULTS (page layout change? check manually)")
        return
    for c in cands[: args.limit]:
        print(f"{c['id']}  {c['slug']}")
    print(f"\ntotal: {len(cands)} (showing {min(args.limit, len(cands))})")


def cmd_thumbs(args):
    """Download thumbs of top candidates + build a contact sheet to look at."""
    cands = mixkit_candidates(args.query)[: args.limit]
    if not cands:
        print("NO RESULTS")
        return
    tmp = PROJECT / "assets" / "broll" / "candidates"
    tmp.mkdir(parents=True, exist_ok=True)
    files = []
    for c in cands:
        f = tmp / f"{c['id']}.jpg"
        try:
            f.write_bytes(http_get(c["thumb"], binary=True))
            files.append((c, f))
        except Exception as e:
            print(f"thumb fail {c['id']}: {e}")
    # label each thumb with its id so the sheet is self-describing
    labeled = []
    for c, f in files:
        lf = tmp / f"l-{c['id']}.jpg"
        r = subprocess.run([str(FFMPEG), "-y", "-v", "error", "-i", str(f),
                            "-vf",
                            f"scale=320:180:force_original_aspect_ratio=increase,"
                            f"crop=320:180,"
                            f"drawtext=text='{c['id']}':x=8:y=8:fontsize=28:"
                            f"fontcolor=white:box=1:boxcolor=black@0.6",
                            str(lf)])
        if r.returncode == 0:
            labeled.append(lf)
    if labeled:
        sheet = tmp / "sheet.jpg"
        n = len(labeled)
        cols = 3
        rows = (n + cols - 1) // cols
        inputs = []
        for lf in labeled:
            inputs += ["-i", str(lf)]
        layout = "|".join(
            f"{(i % cols) * 320}_{(i // cols) * 180}" for i in range(n))
        r = subprocess.run([str(FFMPEG), "-y", "-v", "error", *inputs,
                            "-filter_complex",
                            f"xstack=inputs={n}:layout={layout}:fill=black",
                            "-frames:v", "1", str(sheet)])
        if r.returncode == 0:
            print(f"SHEET: {sheet}")
    for c, _ in files:
        print(f"{c['id']}  {c['slug']}")


def probe_duration(path):
    r = subprocess.run([str(FFMPEG), "-i", str(path)],
                       capture_output=True, text=True)
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
    if not m:
        return None
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def cmd_get(args):
    tag_dir = BROLL / args.tag if args.tag else BROLL
    tag_dir.mkdir(parents=True, exist_ok=True)
    slug = args.slug or args.id
    out = tag_dir / f"{slug}-{args.id}.mp4"
    url = f"https://assets.mixkit.co/videos/{args.id}/{args.id}-720.mp4"
    print(f"GET {url}")
    data = http_get(url, binary=True, timeout=180)
    out.write_bytes(data)
    dur = probe_duration(out)
    size_mb = out.stat().st_size / 1e6
    if size_mb < 0.05 or not dur:
        sys.exit(f"FAIL: file too small or unreadable: {out}")
    lib = json.loads(LIB.read_text(encoding="utf-8")) if LIB.exists() else []
    lib.append({
        "file": str(out.relative_to(PROJECT)).replace("\\", "/"),
        "source": f"https://mixkit.co/free-stock-video/{slug}-{args.id}/",
        "license": "Mixkit Free Video License",
        "tags": [args.tag] if args.tag else [],
        "duration": round(dur, 2),
        "query": args.query or "",
    })
    LIB.write_text(json.dumps(lib, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    print(f"OK {out}  {size_mb:.1f}MB  {dur:.1f}s  -> library updated")


def cmd_photos(args):
    url = ("https://api.openverse.org/v1/images/?q="
           + urllib.parse.quote(args.query)
           + "&license_type=commercial&page_size=10")
    data = json.loads(http_get(url))
    for r in data.get("results", [])[:10]:
        print(f"{r['id'][:8]}  {r.get('title','')[:50]}  {r['url']}")


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search"); s.add_argument("query")
    s.add_argument("--limit", type=int, default=15); s.set_defaults(f=cmd_search)
    t = sub.add_parser("thumbs"); t.add_argument("query")
    t.add_argument("--limit", type=int, default=9); t.set_defaults(f=cmd_thumbs)
    g = sub.add_parser("get"); g.add_argument("id")
    g.add_argument("--tag", default=""); g.add_argument("--slug", default="")
    g.add_argument("--query", default=""); g.set_defaults(f=cmd_get)
    ph = sub.add_parser("photos"); ph.add_argument("query")
    ph.set_defaults(f=cmd_photos)
    args = p.parse_args()
    args.f(args)


if __name__ == "__main__":
    main()
