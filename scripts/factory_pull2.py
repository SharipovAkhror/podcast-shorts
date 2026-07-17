"""Robust factory stock pull: Mixkit HTML inspect + CDN, Pexels video API, icons already done."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)
FFMPEG = PROJECT / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"
CURL = "curl.exe"


def curl(url: str, binary: bool = False, timeout: int = 90, headers: list[str] | None = None) -> bytes | str:
    cmd = [CURL, "-sL", "-A", UA, "--max-time", str(timeout), "--fail"]
    if headers:
        for h in headers:
            cmd += ["-H", h]
    cmd.append(url)
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"curl {r.returncode}: {url[:100]} stderr={r.stderr[:200]!r}")
    return r.stdout if binary else r.stdout.decode("utf-8", errors="replace")


def load_env() -> dict:
    env = {}
    p = PROJECT / ".env"
    if not p.exists():
        return env
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def slugify(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:70] or "x"


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def load_json(path: Path, default):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return default


# ---------- inspect mixkit ----------
def inspect_mixkit():
    qa = PROJECT / "research" / "factory" / "qa"
    qa.mkdir(parents=True, exist_ok=True)
    for name, url in [
        ("paper", "https://mixkit.co/free-sound-effects/paper/"),
        ("whoosh", "https://mixkit.co/free-sound-effects/whoosh/"),
        ("click", "https://mixkit.co/free-sound-effects/click/"),
        ("ambient", "https://mixkit.co/free-stock-music/ambient/"),
        ("calm", "https://mixkit.co/free-stock-music/tag/calm/"),
    ]:
        try:
            html = curl(url, timeout=45)
        except Exception as e:
            print("FAIL", name, e)
            continue
        out = qa / f"mixkit-{name}.html"
        out.write_text(html, encoding="utf-8")
        print(f"{name}: {len(html)} bytes")
        # patterns
        for pat, label in [
            (r"assets\.mixkit\.co[^\"'\s]+", "cdn"),
            (r"/free-sound-effects/download/[^\"']+", "sfx-dl"),
            (r"/free-stock-music/download/[^\"']+", "music-dl"),
            (r"\.mp3", "mp3"),
            (r"__NEXT_DATA__", "next"),
            (r"audioUrl|preview_url|download_url", "json-keys"),
        ]:
            ms = re.findall(pat, html)
            print(f"  {label}: {len(ms)}", (ms[:3] if ms else ""))
        # next data extract
        m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', html, re.S)
        if m:
            jpath = qa / f"mixkit-{name}-next.json"
            jpath.write_text(m.group(1), encoding="utf-8")
            print(f"  wrote next json {len(m.group(1))}")


def extract_from_next(next_path: Path) -> list[dict]:
    data = json.loads(next_path.read_text(encoding="utf-8"))
    text = json.dumps(data)
    # find any mp3 urls
    urls = sorted(set(re.findall(r"https?://[^\"\\]+\.mp3", text)))
    items = []
    for u in urls:
        items.append({"url": u, "name": Path(urllib.parse.urlparse(u).path).name})
    # also relative download paths
    for m in re.finditer(r"/free-sound-effects/download/\d+/\?[^\"]+", text):
        items.append({"url": "https://mixkit.co" + m.group(0).replace("\\u0026", "&"), "name": "dl"})
    return items


# ---------- known good Mixkit CDN SFX (ids from public catalog patterns) ----------
# Mixkit SFX CDN historically: https://assets.mixkit.co/sfx/preview/mixkit-...mp3
# We'll scrape from a search or use pixabay-like free sources + direct preview URLs found in next data.


def pull_sfx_from_inspect():
    qa = PROJECT / "research" / "factory" / "qa"
    lib_path = PROJECT / "assets" / "sfx-library.json"
    lib = load_json(lib_path, [])
    have_urls = {r.get("download") for r in lib}
    dest_map = {
        "paper": "foley", "page": "foley", "book": "foley", "coin": "foley", "money": "foley",
        "whoosh": "trans", "swoosh": "trans", "transition": "trans", "sweep": "trans",
        "click": "ui", "tick": "ui", "pop": "ui", "button": "ui", "type": "ui", "alert": "ui",
        "notify": "ui", "interface": "ui", "keyboard": "ui",
    }
    found = []
    for p in qa.glob("mixkit-*-next.json"):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        blob = json.dumps(data)
        for u in set(re.findall(r"https?:\\?/\\?/assets\.mixkit\.co[^\"\\]+\.mp3", blob)):
            u = u.replace("\\/", "/").replace("\\u0026", "&")
            found.append(u)
        for u in set(re.findall(r"https://assets\.mixkit\.co/[^\"\\]+\.mp3", blob)):
            found.append(u)
    # also scan html
    for p in qa.glob("mixkit-*.html"):
        html = p.read_text(encoding="utf-8", errors="replace")
        for u in set(re.findall(r"https://assets\.mixkit\.co/[^\"'\s]+\.mp3", html)):
            found.append(u)
    found = sorted(set(found))
    print(f"found mp3 urls: {len(found)}")
    for u in found[:40]:
        print(" ", u)

    # Prefer preview -> try download counterpart
    n_ok = 0
    for u in found:
        if u in have_urls:
            continue
        name = Path(urllib.parse.urlparse(u).path).name
        low = name.lower()
        folder = "ui"
        for k, f in dest_map.items():
            if k in low:
                folder = f
                break
        # skip huge music mistaken as sfx
        if "music" in u and "sfx" not in u:
            continue
        if any(x in low for x in ("epic", "orchestra", "trailer", "horror", "gun", "explosion")):
            continue
        # prefer sfx paths
        if "/music/" in u and "/sfx/" not in u:
            continue
        dest_dir = PROJECT / "assets" / "sfx" / folder
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / slugify(Path(name).stem)
        dest = dest.with_suffix(".mp3")
        try:
            data = curl(u, binary=True, timeout=60)
            if len(data) < 800:
                continue
            dest.write_bytes(data)
            lib.append({
                "id": slugify(Path(name).stem),
                "file": str(dest.relative_to(PROJECT)).replace("\\", "/"),
                "title": name,
                "tags": [folder, "mixkit"],
                "download": u,
                "license": "Mixkit Free License",
                "bytes": len(data),
            })
            print(f"OK SFX {folder}/{dest.name} {len(data)}")
            n_ok += 1
            if n_ok >= 30:
                break
        except Exception as e:
            print("fail", name, e)
        time.sleep(0.15)
    save_json(lib_path, lib)
    print("sfx lib", len(lib))


def pull_music_from_inspect():
    qa = PROJECT / "research" / "factory" / "qa"
    lib_path = PROJECT / "assets" / "music-library.json"
    lib = load_json(lib_path, [])
    have = {r.get("download") for r in lib}
    found = []
    for p in list(qa.glob("mixkit-*-next.json")) + list(qa.glob("mixkit-*.html")):
        text = p.read_text(encoding="utf-8", errors="replace")
        for u in set(re.findall(r"https://assets\.mixkit\.co/[^\"'\\]+\.mp3", text)):
            u = u.replace("\\/", "/")
            if "/music/" in u or "mixkit-co" in u:
                found.append(u)
        for u in set(re.findall(r"https?:\\?/\\?/assets\.mixkit\.co[^\"\\]+\.mp3", text)):
            found.append(u.replace("\\/", "/"))
    found = sorted(set(found))
    # filter music-ish
    music_urls = [u for u in found if "/music/" in u or "stock-music" in u]
    if not music_urls:
        music_urls = [u for u in found if "sfx" not in u]
    print("music urls", len(music_urls))
    dest_dir = PROJECT / "assets" / "music" / "beds"
    dest_dir.mkdir(parents=True, exist_ok=True)
    n = 0
    for u in music_urls:
        if u in have:
            continue
        name = Path(urllib.parse.urlparse(u).path).name
        low = name.lower()
        if any(x in low for x in ("epic", "trailer", "battle", "horror", "sport", "trap")):
            continue
        # prefer calm-ish words
        score = sum(1 for k in ("calm", "soft", "ambient", "chill", "relax", "dream", "piano", "hope", "gentle", "corp", "business", "light", "smooth", "lofi", "lo-fi", "minimal") if k in low)
        dest = dest_dir / (slugify(Path(name).stem) + ".mp3")
        try:
            data = curl(u, binary=True, timeout=120)
            if len(data) < 80_000:
                print("tiny", name, len(data))
                continue
            dest.write_bytes(data)
            lib.append({
                "id": slugify(Path(name).stem),
                "file": str(dest.relative_to(PROJECT)).replace("\\", "/"),
                "title": name,
                "mood": "relief-clarity-candidate",
                "score_name": score,
                "download": u,
                "license": "Mixkit Free License",
                "bytes": len(data),
            })
            print(f"OK MUSIC {dest.name} {len(data)} score={score}")
            n += 1
            if n >= 10:
                break
        except Exception as e:
            print("music fail", name, e)
        time.sleep(0.2)
    save_json(lib_path, lib)
    print("music lib", len(lib))


# ---------- Pexels videos ----------
def pexels_search(query: str, per_page: int = 15) -> list[dict]:
    env = load_env()
    key = env.get("PEXELS_API_KEY")
    if not key:
        raise RuntimeError("no PEXELS_API_KEY")
    url = (
        "https://api.pexels.com/videos/search?"
        + urllib.parse.urlencode({"query": query, "per_page": per_page, "orientation": "landscape"})
    )
    raw = curl(url, headers=[f"Authorization: {key}"])
    data = json.loads(raw)
    out = []
    for v in data.get("videos", []):
        files = sorted(v.get("video_files", []), key=lambda f: -(f.get("height") or 0))
        best = None
        for f in files:
            if (f.get("height") or 0) >= 720 and "mp4" in (f.get("file_type") or "mp4"):
                best = f
                break
        if not best and files:
            best = files[0]
        out.append({
            "id": v["id"],
            "duration": v.get("duration"),
            "width": best.get("width") if best else None,
            "height": best.get("height") if best else None,
            "link": best.get("link") if best else None,
            "image": v.get("image"),
            "url": v.get("url"),
            "user": (v.get("user") or {}).get("name"),
        })
    return out


def cmd_pexels_list():
    queries = [
        "call center operators headsets multiple",
        "call center office team",
        "customer service headset office",
        "business team office meeting",
        "data center server room",
        "counting money cash bills",
        "chatbot laptop screen",
        "artificial intelligence technology",
    ]
    all_rows = {}
    for q in queries:
        try:
            rows = pexels_search(q, 12)
        except Exception as e:
            print("pexels fail", q, e)
            continue
        print(f"\n== {q} ({len(rows)}) ==")
        for r in rows:
            print(f"  {r['id']}  {r['duration']}s  {r['width']}x{r['height']}  {r['user']}")
            all_rows[str(r["id"])] = {**r, "query": q}
        time.sleep(0.3)
    save_json(PROJECT / "research" / "factory" / "qa" / "pexels-candidates.json", all_rows)
    # download thumbs
    thumb_dir = PROJECT / "assets" / "broll" / "candidates" / "pexels"
    thumb_dir.mkdir(parents=True, exist_ok=True)
    for rid, r in list(all_rows.items())[:40]:
        if not r.get("image"):
            continue
        dest = thumb_dir / f"{rid}.jpg"
        if dest.exists():
            continue
        try:
            dest.write_bytes(curl(r["image"], binary=True, timeout=30))
            print("thumb", rid)
        except Exception as e:
            print("thumb fail", rid, e)
    print("wrote pexels-candidates.json")


def cmd_pexels_get(ids: list[str], tag: str):
    cand = load_json(PROJECT / "research" / "factory" / "qa" / "pexels-candidates.json", {})
    lib_path = PROJECT / "assets" / "broll-library.json"
    lib = load_json(lib_path, [])
    dest_dir = PROJECT / "assets" / "broll" / tag
    dest_dir.mkdir(parents=True, exist_ok=True)
    for i in ids:
        r = cand.get(str(i))
        if not r or not r.get("link"):
            print("missing", i)
            continue
        dest = dest_dir / f"pexels-{i}.mp4"
        try:
            data = curl(r["link"], binary=True, timeout=180)
            dest.write_bytes(data)
            # probe
            pr = subprocess.run([str(FFMPEG), "-i", str(dest)], capture_output=True, text=True)
            m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", pr.stderr)
            dur = None
            if m:
                dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
            lib.append({
                "file": str(dest.relative_to(PROJECT)).replace("\\", "/"),
                "source": r.get("url"),
                "license": "Pexels License",
                "tags": [tag, "pexels", "hd"],
                "duration": round(dur, 2) if dur else None,
                "query": r.get("query"),
                "pexels_id": i,
                "res": f"{r.get('width')}x{r.get('height')}",
                "bytes": len(data),
            })
            print(f"OK pexels {i} {len(data)/1e6:.1f}MB {dur}s")
        except Exception as e:
            print("get fail", i, e)
        time.sleep(0.2)
    save_json(lib_path, lib)


def cmd_mixkit_get_videos():
    """Download multi-person call center from known Mixkit IDs after eye review list."""
    picks = [
        ("22987", "people-working-in-a-call-center", "callcenter"),
        ("23064", "group-of-people-working-on-a-call-center", "callcenter"),
        ("4658", "man-and-woman-working-in-a-call-center", "callcenter"),
        ("4603", "a-pair-of-employees-working-in-a-call-center", "callcenter"),
        ("4610", "woman-and-man-working-at-a-call-center", "callcenter"),
        ("34690", "work-team-analyzing-graphs-in-office", "office"),
        ("33429", "work-team-working-hard-in-the-office", "office"),
        ("13231", "work-team-planning-a-project-in-the-office", "office"),
    ]
    lib_path = PROJECT / "assets" / "broll-library.json"
    lib = load_json(lib_path, [])
    have_ids = set()
    for row in lib:
        m = re.search(r"-(\d+)\.mp4$", row.get("file", ""))
        if m:
            have_ids.add(m.group(1))
    for vid, slug, tag in picks:
        if vid in have_ids:
            print("have", vid)
            continue
        dest_dir = PROJECT / "assets" / "broll" / tag
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f"{slug}-{vid}.mp4"
        url = f"https://assets.mixkit.co/videos/{vid}/{vid}-720.mp4"
        try:
            data = curl(url, binary=True, timeout=180)
            if len(data) < 50_000:
                print("tiny", vid, len(data))
                continue
            dest.write_bytes(data)
            pr = subprocess.run([str(FFMPEG), "-i", str(dest)], capture_output=True, text=True)
            m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", pr.stderr)
            dur = None
            if m:
                dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
            # contact sheet 0.5s
            sheet = PROJECT / "assets" / "broll" / "candidates" / f"review-{vid}.jpg"
            sheet.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run([
                str(FFMPEG), "-y", "-v", "error", "-i", str(dest),
                "-vf", "fps=2,scale=320:180:force_original_aspect_ratio=increase,crop=320:180,tile=4x3",
                "-frames:v", "1", str(sheet),
            ], check=False)
            lib.append({
                "file": str(dest.relative_to(PROJECT)).replace("\\", "/"),
                "source": f"https://mixkit.co/free-stock-video/{slug}-{vid}/",
                "license": "Mixkit Free Video License",
                "tags": [tag, "multi-person" if "call" in tag or "people" in slug or "group" in slug or "pair" in slug or "team" in slug else tag],
                "duration": round(dur, 2) if dur else None,
                "query": "factory-pull multi",
                "mixkit_id": vid,
                "review_sheet": str(sheet.relative_to(PROJECT)).replace("\\", "/"),
                "bytes": len(data),
            })
            print(f"OK mixkit {vid} {len(data)/1e6:.1f}MB {dur}s sheet={sheet.name}")
        except Exception as e:
            print("mixkit fail", vid, e)
        time.sleep(0.2)
    save_json(lib_path, lib)


def dump_vtt_01():
    sys.path.insert(0, str(PROJECT / "scripts"))
    from vtt_words import words_in_window  # type: ignore
    vtt = PROJECT / "podcast" / "podcast.uz.vtt"
    ws = words_in_window(vtt, 1615.6, 1650.5)
    out = PROJECT / "research" / "factory" / "qa" / "short-01-vtt-words.txt"
    lines = []
    texts = []
    for w in ws:
        if isinstance(w, dict):
            t0 = float(w.get("start", w.get("t", 0)))
            txt = str(w.get("text", w.get("word", "")))
            lines.append(f"{t0:.2f}\t{txt}")
            texts.append(txt)
        elif isinstance(w, (list, tuple)):
            lines.append("\t".join(str(x) for x in w))
            texts.append(str(w[-1]))
    out.write_text("\n".join(lines), encoding="utf-8")
    text_path = PROJECT / "research" / "factory" / "qa" / "short-01-full-text.txt"
    joined = " ".join(texts)
    # cleanup spaces
    joined = re.sub(r"\s+", " ", joined).strip()
    text_path.write_text(joined, encoding="utf-8")
    print("words", len(ws))
    print("TEXT:", joined)
    print("wrote", out)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    if cmd == "inspect":
        inspect_mixkit()
    elif cmd == "sfx":
        pull_sfx_from_inspect()
    elif cmd == "music":
        pull_music_from_inspect()
    elif cmd == "pexels-list":
        cmd_pexels_list()
    elif cmd == "pexels-get":
        ids = sys.argv[2:]
        tag = "callcenter"
        if ids and ids[0].startswith("--tag="):
            tag = ids[0].split("=", 1)[1]
            ids = ids[1:]
        cmd_pexels_get(ids, tag)
    elif cmd == "mixkit-videos":
        cmd_mixkit_get_videos()
    elif cmd == "vtt01":
        dump_vtt_01()
    elif cmd == "all-media":
        inspect_mixkit()
        pull_sfx_from_inspect()
        pull_music_from_inspect()
        cmd_mixkit_get_videos()
        cmd_pexels_list()
        dump_vtt_01()
    else:
        print("cmds: inspect sfx music pexels-list pexels-get mixkit-videos vtt01 all-media")


if __name__ == "__main__":
    main()
