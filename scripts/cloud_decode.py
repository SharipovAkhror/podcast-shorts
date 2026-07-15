"""Облачная расшифровка + разбор видео (YouTube / Instagram / локальный файл).

Движок: Gemini API (ключ в .env → GEMINI_API_KEY).
  • YouTube  — Gemini смотрит по URL (скачивать не обязательно)
  • Instagram — скачиваем yt-dlp → загрузка в Gemini Files API → разбор
  • Локальный файл (.mp4/.mov/…) — сразу в Gemini Files API

Режимы:
  transcript  — полная расшифровка речи (+таймкоды по возможности)
  analyze     — покадровый монтажный разбор (analysis-prompt-v2)
  both        — оба файла

Примеры:
  python scripts/cloud_decode.py --url "https://youtu.be/XXXX" --mode both
  python scripts/cloud_decode.py --url "https://www.instagram.com/reel/XXXX/" --mode transcript
  python scripts/cloud_decode.py --file clip.mp4 --mode analyze --out-dir style/references

Лёгкое устройство: pip install httpx yt-dlp  (+ deno/cookies если IG/YouTube режут)
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

PROJECT = Path(__file__).resolve().parent.parent
API_BASE = "https://generativelanguage.googleapis.com/v1beta"
UPLOAD_BASE = "https://generativelanguage.googleapis.com/upload/v1beta"
DEFAULT_PROMPT = PROJECT / "style" / "references" / "analysis-prompt-v2.txt"
OUT_DEFAULT = PROJECT / "style" / "references"

YT_ID_RE = re.compile(r"(?:youtu\.be/|v=|shorts/|embed/)([A-Za-z0-9_-]{11})")
IG_RE = re.compile(r"(?:instagram\.com|instagr\.am)/(?:reel|p|tv)/([A-Za-z0-9_-]+)")

TRANSCRIPT_PROMPT = """Ты — транскрибатор. Расшифруй ВСЮ речь с этого видео максимально точно.

Формат ответа (markdown):

# Transcript

**Источник:** (url или имя файла, если знаешь)
**Язык:** …

## Полный текст
(сплошной текст, абзацы по смыслу)

## По фразам (с таймкодами)
- [MM:SS] фраза
- [MM:SS] фраза
…

Правила:
- Не выдумывай слова, которых нет.
- Сохраняй язык оригинала (узбекский/русский/английский как в ролике).
- Имена, бренды, суммы — как слышишь.
- Если кусок неразборчив — [нрзб].
- Без анализа монтажа, только речь.
"""


def load_api_key() -> str:
    env = PROJECT / ".env"
    if not env.exists():
        sys.exit("Нет .env — скопируй .env.example и впиши GEMINI_API_KEY")
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("GEMINI_API_KEY=") and len(line) > len("GEMINI_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    sys.exit("В .env пустой GEMINI_API_KEY")


def detect_source(url: str | None, file: Path | None) -> tuple[str, str]:
    """Return (kind, id_or_name). kind: youtube|instagram|file"""
    if file:
        return "file", file.stem[:40]
    assert url
    if "instagram.com" in url or "instagr.am" in url:
        m = IG_RE.search(url)
        return "instagram", (m.group(1) if m else "ig")
    m = YT_ID_RE.search(url)
    if m:
        return "youtube", m.group(1)
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", url.strip()):
        return "youtube", url.strip()
    sys.exit("Не распознал URL. Нужен YouTube, Instagram reel/post или --file")


def normalize_youtube(url: str) -> str:
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", url.strip()):
        return f"https://www.youtube.com/watch?v={url.strip()}"
    return url


def download_media(url: str, dest_dir: Path) -> Path:
    """yt-dlp → best mp4 under dest_dir. Needs yt-dlp (+ cookies for hard cases)."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    out_tmpl = str(dest_dir / "source.%(ext)s")
    cmd = [
        sys.executable, "-m", "yt_dlp",
        "-f", "bv*+ba/b",
        "--merge-output-format", "mp4",
        "-o", out_tmpl,
        "--no-playlist",
        "--max-filesize", "100M",
        url,
    ]
    print(f"→ yt-dlp: {url}", flush=True)
    r = subprocess.run(cmd, cwd=PROJECT, capture_output=True, text=True)
    if r.returncode != 0:
        # retry with cookies from chrome if available
        cmd2 = cmd + ["--cookies-from-browser", "chrome"]
        print("→ yt-dlp retry with Chrome cookies…", flush=True)
        r = subprocess.run(cmd2, cwd=PROJECT, capture_output=True, text=True)
        if r.returncode != 0:
            err = (r.stderr or r.stdout or "")[-1500:]
            sys.exit(
                "Не удалось скачать видео (yt-dlp).\n"
                "Instagram/YouTube часто требуют cookies.\n"
                "Варианты:\n"
                "  1) Закрой Chrome и: python -m yt_dlp --cookies-from-browser chrome URL\n"
                "  2) Скачай ролик вручную → python scripts/cloud_decode.py --file path.mp4\n"
                f"\n{err}"
            )
    files = list(dest_dir.glob("source.*"))
    # prefer video containers
    for ext in (".mp4", ".webm", ".mkv", ".mov"):
        for f in files:
            if f.suffix.lower() == ext:
                return f
    if files:
        return files[0]
    sys.exit("yt-dlp отработал, но файл не найден")


def upload_to_gemini(path: Path, api_key: str) -> dict:
    """Resumable upload → file resource dict with uri + name."""
    mime = mimetypes.guess_type(path.name)[0] or "video/mp4"
    size = path.stat().st_size
    print(f"→ upload Gemini Files: {path.name} ({size // 1024} KB, {mime})", flush=True)

    # start
    start = httpx.post(
        f"{UPLOAD_BASE}/files",
        params={"key": api_key},
        headers={
            "X-Goog-Upload-Protocol": "resumable",
            "X-Goog-Upload-Command": "start",
            "X-Goog-Upload-Header-Content-Length": str(size),
            "X-Goog-Upload-Header-Content-Type": mime,
            "Content-Type": "application/json",
        },
        json={"file": {"display_name": path.name}},
        timeout=60,
    )
    if start.status_code not in (200, 201):
        sys.exit(f"Upload start failed ({start.status_code}): {start.text[:500]}")
    upload_url = start.headers.get("x-goog-upload-url") or start.headers.get("X-Goog-Upload-URL")
    if not upload_url:
        sys.exit(f"No upload URL in headers: {dict(start.headers)}")

    data = path.read_bytes()
    finish = httpx.post(
        upload_url,
        headers={
            "Content-Length": str(size),
            "X-Goog-Upload-Offset": "0",
            "X-Goog-Upload-Command": "upload, finalize",
        },
        content=data,
        timeout=600,
    )
    if finish.status_code not in (200, 201):
        sys.exit(f"Upload finalize failed ({finish.status_code}): {finish.text[:500]}")
    info = finish.json()
    file_info = info.get("file", info)
    # wait ACTIVE
    name = file_info.get("name")
    uri = file_info.get("uri")
    if not name:
        sys.exit(f"Unexpected upload response: {json.dumps(info)[:400]}")

    for _ in range(60):
        meta = httpx.get(
            f"{API_BASE}/{name}",
            params={"key": api_key},
            timeout=30,
        )
        if meta.status_code != 200:
            time.sleep(2)
            continue
        state = meta.json().get("state") or meta.json().get("file", {}).get("state")
        body = meta.json()
        if "state" not in body and "file" in body:
            body = body["file"]
        state = body.get("state")
        uri = body.get("uri") or uri
        if state == "ACTIVE":
            print(f"→ file ACTIVE: {uri}", flush=True)
            return body
        if state == "FAILED":
            sys.exit(f"Gemini file processing FAILED: {body}")
        time.sleep(2)
    sys.exit("Timeout waiting for Gemini file ACTIVE")


def generate(
    api_key: str,
    model: str,
    prompt: str,
    *,
    youtube_url: str | None = None,
    file_uri: str | None = None,
    mime: str | None = None,
) -> str:
    parts: list[dict] = []
    if youtube_url:
        parts.append({"file_data": {"file_uri": youtube_url}})
    elif file_uri:
        fd: dict = {"file_uri": file_uri}
        if mime:
            fd["mime_type"] = mime
        parts.append({"file_data": fd})
    parts.append({"text": prompt})

    body = {"contents": [{"parts": parts}]}
    resp = None
    for attempt in range(1, 6):
        resp = httpx.post(
            f"{API_BASE}/models/{model}:generateContent",
            params={"key": api_key},
            json=body,
            timeout=600,
        )
        if resp.status_code not in (429, 503):
            break
        wait = 20 * attempt
        print(f"[{resp.status_code}] retry {attempt}/5 in {wait}s", file=sys.stderr)
        time.sleep(wait)
    if resp is None or resp.status_code != 200:
        try:
            err = resp.json().get("error", {}).get("message", resp.text[:600])  # type: ignore
        except Exception:
            err = (resp.text if resp else "")[:600]
        sys.exit(f"Gemini error ({getattr(resp, 'status_code', '?')}): {err}")

    data = resp.json()
    try:
        text = data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError):
        sys.exit(f"Bad API response: {json.dumps(data, ensure_ascii=False)[:800]}")
    usage = data.get("usageMetadata", {})
    print(
        f"[tokens in={usage.get('promptTokenCount', '?')} out={usage.get('candidatesTokenCount', '?')}]",
        file=sys.stderr,
    )
    return text


def main() -> None:
    ap = argparse.ArgumentParser(description="Cloud decode: YouTube / Instagram / file → transcript & analyze")
    ap.add_argument("--url", help="YouTube или Instagram URL")
    ap.add_argument("--file", help="Локальный video/audio файл")
    ap.add_argument("--mode", choices=("transcript", "analyze", "both"), default="both")
    ap.add_argument("--model", default="gemini-3-flash-preview",
                    help="Запас: gemini-3.1-flash-lite-preview")
    ap.add_argument("--prompt-file", default=str(DEFAULT_PROMPT),
                    help="Промпт для --mode analyze")
    ap.add_argument("--out-dir", default=str(OUT_DEFAULT))
    ap.add_argument("--tag", default=None, help="Суффикс в имени файла")
    ap.add_argument("--keep-download", action="store_true",
                    help="Не удалять скачанный IG/YT файл из temp")
    args = ap.parse_args()

    if not args.url and not args.file:
        sys.exit("Нужен --url или --file")

    local_file = Path(args.file) if args.file else None
    if local_file and not local_file.exists():
        sys.exit(f"Файл не найден: {local_file}")

    kind, sid = detect_source(args.url, local_file)
    api_key = load_api_key()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    suffix = f"-{args.tag}" if args.tag else ""

    youtube_url = None
    file_uri = None
    mime = None
    tmp_dir = None
    media_path: Path | None = local_file

    try:
        if kind == "youtube":
            youtube_url = normalize_youtube(args.url)  # type: ignore
            print(f"→ YouTube (cloud URL, без скачивания): {youtube_url}")
        elif kind == "instagram":
            tmp_dir = Path(tempfile.mkdtemp(prefix="cloud_decode_"))
            media_path = download_media(args.url, tmp_dir)  # type: ignore
            uploaded = upload_to_gemini(media_path, api_key)
            file_uri = uploaded.get("uri")
            mime = uploaded.get("mimeType") or mimetypes.guess_type(media_path.name)[0]
        elif kind == "file":
            assert media_path
            uploaded = upload_to_gemini(media_path, api_key)
            file_uri = uploaded.get("uri")
            mime = uploaded.get("mimeType") or mimetypes.guess_type(media_path.name)[0]

        written: list[Path] = []

        if args.mode in ("transcript", "both"):
            out_t = out_dir / f"transcript-{sid}{suffix}.md"
            print(f"→ transcript → {out_t}", flush=True)
            text = generate(
                api_key, args.model, TRANSCRIPT_PROMPT,
                youtube_url=youtube_url, file_uri=file_uri, mime=mime,
            )
            header = f"<!-- source: {args.url or args.file} | kind: {kind} | model: {args.model} -->\n\n"
            out_t.write_text(header + text, encoding="utf-8")
            written.append(out_t)

        if args.mode in ("analyze", "both"):
            out_a = out_dir / f"deep-{sid}{suffix}.md"
            prompt = Path(args.prompt_file).read_text(encoding="utf-8")
            print(f"→ analyze → {out_a}", flush=True)
            text = generate(
                api_key, args.model, prompt,
                youtube_url=youtube_url, file_uri=file_uri, mime=mime,
            )
            header = f"<!-- source: {args.url or args.file} | kind: {kind} | model: {args.model} -->\n\n"
            out_a.write_text(header + text, encoding="utf-8")
            written.append(out_a)

        print("\nГотово:")
        for p in written:
            print(f"  {p}")
        print("\nНа лёгком устройстве: git add style/references/ && git commit && git push")
    finally:
        if tmp_dir and not args.keep_download:
            import shutil
            shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
