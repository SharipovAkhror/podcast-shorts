#!/usr/bin/env python3
"""Send a beautiful per-short cost report into the group Cost topic.

Usage:
  PYTHONUTF8=1 python scripts/send_cost_report.py 01 --minutes 18 --steps "cut 2m|remotion 8m|composite 3m|qa 3m|send 1m" --applied "face-first hook; music_vol 0.11; unique b-roll" --missing "none" --score 8.5
"""
from __future__ import annotations

import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_env() -> dict:
    env = {}
    p = ROOT / ".env"
    if not p.exists():
        return env
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def api(token: str, method: str, data: dict) -> dict:
    url = f"https://api.telegram.org/bot{token}/{method}"
    body = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=body, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def parse_args(argv: list[str]) -> dict:
    if len(argv) < 2:
        sys.exit("usage: send_cost_report.py NN [--minutes N] [--steps ...] [--applied ...] [--missing ...] [--score N] [--tokens TEXT]")
    out = {
        "sid": argv[1],
        "minutes": "?",
        "steps": "",
        "applied": "",
        "missing": "—",
        "score": "?",
        "tokens": "точный токен-счёт не виден агенту Grok (смотреть в интерфейсе сессии)",
    }
    i = 2
    while i < len(argv):
        if argv[i] == "--minutes" and i + 1 < len(argv):
            out["minutes"] = argv[i + 1]
            i += 2
        elif argv[i] == "--steps" and i + 1 < len(argv):
            out["steps"] = argv[i + 1]
            i += 2
        elif argv[i] == "--applied" and i + 1 < len(argv):
            out["applied"] = argv[i + 1]
            i += 2
        elif argv[i] == "--missing" and i + 1 < len(argv):
            out["missing"] = argv[i + 1]
            i += 2
        elif argv[i] == "--score" and i + 1 < len(argv):
            out["score"] = argv[i + 1]
            i += 2
        elif argv[i] == "--tokens" and i + 1 < len(argv):
            out["tokens"] = argv[i + 1]
            i += 2
        else:
            i += 1
    return out


def main() -> None:
    a = parse_args(sys.argv)
    env = load_env()
    token = env.get("TELEGRAM_BOT_TOKEN")
    chat = env.get("TELEGRAM_GROUP_ID") or env.get("TELEGRAM_CHAT_ID")
    thread = env.get("TG_TOPIC_COST") or env.get("TG_TOPIC_BUS")
    if not token or not chat:
        sys.exit("missing TELEGRAM_BOT_TOKEN / TELEGRAM_GROUP_ID")

    stamp = time.strftime("%Y-%m-%d %H:%M")
    steps_lines = ""
    if a["steps"]:
        for part in a["steps"].split("|"):
            part = part.strip()
            if part:
                steps_lines += f"  • {part}\n"

    applied_lines = ""
    if a["applied"]:
        for part in a["applied"].split(";"):
            part = part.strip()
            if part:
                applied_lines += f"  ✓ {part}\n"

    # Plain text (no HTML) — Telegram HTML often 400s on special chars in long reports.
    text = (
        f"UChYOT short-{a['sid']}\n"
        f"{stamp} | Grok 4.5 | O.TIZIM\n"
        f"----------------------------\n"
        f"Vremya: ~{a['minutes']} min wall-clock\n"
        f"Score: {a['score']}/10\n"
        f"Tokens: {a['tokens']}\n"
        f"\n"
        f"Shagi:\n{steps_lines or '  -\n'}"
        f"\n"
        f"Primenil:\n{applied_lines or '  -\n'}"
        f"\n"
        f"Ne hvatalo:\n  - {a['missing']}\n"
        f"----------------------------\n"
        f"Log: research/factory/VIDEO-COST-LOG.md"
    )
    # Prefer Cyrillic pretty version if ASCII-safe path fails (we send one message)
    text_ru = (
        f"УЧЁТ · short-{a['sid']}\n"
        f"{stamp} · Grok 4.5 · O·TIZIM\n"
        f"----------------------------\n"
        f"Время: ~{a['minutes']} мин wall-clock\n"
        f"Самооценка: {a['score']}/10\n"
        f"Токены: {a['tokens']}\n"
        f"\n"
        f"Шаги:\n{steps_lines or '  -\n'}"
        f"\n"
        f"Что применил:\n{applied_lines or '  -\n'}"
        f"\n"
        f"Чего не хватало:\n  - {a['missing']}\n"
        f"----------------------------\n"
        f"Сырой лог: research/factory/VIDEO-COST-LOG.md"
    )

    data = {
        "chat_id": chat,
        "text": text_ru,
        "disable_web_page_preview": "true",
    }
    if thread:
        data["message_thread_id"] = str(thread)

    try:
        j = api(token, "sendMessage", data)
    except Exception as e:
        # retry without thread / with ascii
        print("retry plain", e)
        data["text"] = text_ru
        data.pop("message_thread_id", None)
        j = api(token, "sendMessage", data)
    if not j.get("ok"):
        sys.exit(f"send failed: {j}")
    mid = j["result"]["message_id"]
    thr = data.get("message_thread_id", thread)
    print(f"cost report short-{a['sid']} -> chat {chat} thread {thr} msg {mid}")


if __name__ == "__main__":
    main()
