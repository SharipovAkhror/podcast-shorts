"""Анализ YouTube по ссылке (без ffmpeg / yt-dlp / whisper).

Gemini сам смотрит видео по URL. Результат: style/references/deep-<id>.md

Примеры:
  python scripts/analyze_url.py https://www.youtube.com/shorts/XXXX
  python scripts/analyze_url.py https://youtu.be/XXXX --model gemini-3.1-flash-lite-preview

Instagram: Gemini не открывает IG-ссылки как видео. Для IG —
  1) скачай ролик в приложение / браузер, или
  2) скриншоты ключевых кадров + python scripts/ask_gemini.py --prompt-file ...
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
DEFAULT_PROMPT = PROJECT / "style" / "references" / "analysis-prompt-v2.txt"
OUT_DIR = PROJECT / "style" / "references"

YT_ID = re.compile(r"(?:youtu\.be/|v=|shorts/|embed/)([A-Za-z0-9_-]{11})")


def extract_id(url: str) -> str | None:
    m = YT_ID.search(url)
    if m:
        return m.group(1)
    # bare 11-char id
    m2 = re.fullmatch(r"[A-Za-z0-9_-]{11}", url.strip())
    return m2.group(0) if m2 else None


def main() -> None:
    ap = argparse.ArgumentParser(description="YouTube → deep-*.md через Gemini")
    ap.add_argument("url", help="YouTube URL или video id")
    ap.add_argument("--prompt-file", default=str(DEFAULT_PROMPT))
    ap.add_argument("--model", default="gemini-3-flash-preview",
                    help="Запасная: gemini-3.1-flash-lite-preview")
    ap.add_argument("--out", default=None, help="Путь .md (по умолч. style/references/deep-<id>.md)")
    ap.add_argument("--tag", default=None, help="Суффикс в имени: deep-<id>-<tag>.md")
    args = ap.parse_args()

    url = args.url
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", url.strip()):
        url = f"https://www.youtube.com/watch?v={url.strip()}"

    vid = extract_id(url)
    if not vid:
        sys.exit("Не удалось извлечь YouTube id из URL. Нужна ссылка youtube.com / youtu.be / shorts.")

    if "instagram.com" in url or "instagr.am" in url:
        sys.exit(
            "Instagram-ссылки Gemini не смотрит как видео.\n"
            "Варианты: (1) найти тот же ролик на YouTube; "
            "(2) скриншоты + ask_gemini.py --prompt-file style/references/analysis-prompt-v2.txt"
        )

    out = Path(args.out) if args.out else OUT_DIR / (
        f"deep-{vid}-{args.tag}.md" if args.tag else f"deep-{vid}.md"
    )
    out.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        sys.executable,
        str(PROJECT / "scripts" / "ask_gemini.py"),
        "--url", url,
        "--prompt-file", args.prompt_file,
        "--model", args.model,
        "--out", str(out),
    ]
    print(f"-> Gemini смотрит: {url}")
    print(f"-> out: {out}")
    r = subprocess.run(cmd, cwd=PROJECT)
    if r.returncode != 0:
        sys.exit(r.returncode)
    print(f"Готово: {out}")
    print("Дальше: git add + commit + push — подтянешь на машине монтажа.")


if __name__ == "__main__":
    main()
