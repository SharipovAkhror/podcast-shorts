"""Спросить Gemini про YouTube-видео (или просто текстом).

Ключ берётся из .env (GEMINI_API_KEY) — в чат и логи не попадает.

Примеры:
  python scripts/ask_gemini.py --url https://youtu.be/XXXX --prompt "Опиши стиль монтажа" --out out.md
  python scripts/ask_gemini.py --prompt "привет"
"""
import argparse
import json
import sys
import time
from pathlib import Path

import httpx

PROJECT_DIR = Path(__file__).resolve().parent.parent
API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


def load_api_key() -> str:
    env_file = PROJECT_DIR / ".env"
    if not env_file.exists():
        sys.exit("Нет файла .env — см. SETUP-GEMINI.md")
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("GEMINI_API_KEY=") and len(line) > len("GEMINI_API_KEY="):
            return line.split("=", 1)[1].strip()
    sys.exit("В .env не заполнен GEMINI_API_KEY — см. SETUP-GEMINI.md")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", help="Текст запроса")
    ap.add_argument("--prompt-file", help="Файл с текстом запроса (если запрос длинный)")
    ap.add_argument("--url", help="Ссылка на YouTube-видео (Gemini посмотрит его сам)")
    ap.add_argument("--start", help="Смотреть с секунды N (например 0)")
    ap.add_argument("--end", help="Смотреть до секунды N (например 240)")
    ap.add_argument("--model", default="gemini-3-flash-preview")
    ap.add_argument("--out", help="Куда сохранить ответ (файл .md)")
    args = ap.parse_args()

    if args.prompt_file:
        prompt = Path(args.prompt_file).read_text(encoding="utf-8")
    elif args.prompt:
        prompt = args.prompt
    else:
        sys.exit("Нужен --prompt или --prompt-file")

    parts = []
    if args.url:
        video_part = {"file_data": {"file_uri": args.url}}
        if args.start or args.end:
            meta = {}
            if args.start:
                meta["start_offset"] = f"{args.start}s"
            if args.end:
                meta["end_offset"] = f"{args.end}s"
            video_part["video_metadata"] = meta
        parts.append(video_part)
    parts.append({"text": prompt})

    body = {"contents": [{"parts": parts}]}
    key = load_api_key()

    resp = None
    for attempt in range(1, 6):
        resp = httpx.post(
            f"{API_BASE}/{args.model}:generateContent",
            params={"key": key},
            json=body,
            timeout=600,
        )
        if resp.status_code not in (429, 503):
            break
        wait = 20 * attempt
        print(f"[{resp.status_code}: занято, повтор {attempt}/5 через {wait} c]", file=sys.stderr)
        time.sleep(wait)
    if resp.status_code != 200:
        # Ключ в URL-параметрах — в вывод ошибки не попадает
        try:
            err = resp.json().get("error", {}).get("message", resp.text[:500])
        except json.JSONDecodeError:
            err = resp.text[:500]
        sys.exit(f"Ошибка Gemini API ({resp.status_code}): {err}")

    data = resp.json()
    try:
        text = data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError):
        sys.exit(f"Неожиданный ответ API: {json.dumps(data, ensure_ascii=False)[:800]}")

    usage = data.get("usageMetadata", {})
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"Ответ сохранён: {args.out}")
    else:
        print(text)
    print(
        f"[токены Gemini: вход {usage.get('promptTokenCount', '?')}, "
        f"выход {usage.get('candidatesTokenCount', '?')}]",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
