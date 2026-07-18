#!/usr/bin/env python3
"""Create forum topic 'Cost' in the OTIZIM group and save TG_TOPIC_COST to .env."""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_env() -> dict:
    env = {}
    p = ROOT / ".env"
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def main() -> None:
    env = load_env()
    token = env["TELEGRAM_BOT_TOKEN"]
    gid = env["TELEGRAM_GROUP_ID"]
    print("GROUP", gid)
    for k in ("TG_TOPIC_ROLIKLAR", "TG_TOPIC_BUS", "TG_TOPIC_OPUS", "TG_TOPIC_COST"):
        print(k, env.get(k))

    if env.get("TG_TOPIC_COST"):
        print("TG_TOPIC_COST already set:", env["TG_TOPIC_COST"])
        return

    url = f"https://api.telegram.org/bot{token}/createForumTopic"
    data = urllib.parse.urlencode(
        {"chat_id": gid, "name": "📊 Учёт · Cost", "icon_color": 16766590}
    ).encode()
    req = urllib.request.Request(url, data=data, method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        j = json.loads(r.read().decode())
    print(json.dumps(j, ensure_ascii=False)[:800])
    if not j.get("ok"):
        raise SystemExit("createForumTopic failed")
    tid = j["result"]["message_thread_id"]
    env_path = ROOT / ".env"
    text = env_path.read_text(encoding="utf-8")
    if not text.endswith("\n"):
        text += "\n"
    text += f"TG_TOPIC_COST={tid}\n"
    env_path.write_text(text, encoding="utf-8")
    print("saved TG_TOPIC_COST=", tid)

    # intro message in the topic
    url2 = f"https://api.telegram.org/bot{token}/sendMessage"
    intro = (
        "📊 <b>УЧЁТ ПРОИЗВОДСТВА</b>\n"
        "Топик для отчётов Grok по каждому ролику:\n"
        "• время wall-clock\n"
        "• что применил (законы / market / b-roll)\n"
        "• чего не хватало\n"
        "• самооценка\n"
        "• токены (честно: если не видны — пишем об этом)\n\n"
        "Сырой лог в репо: <code>research/factory/VIDEO-COST-LOG.md</code>"
    )
    body = urllib.parse.urlencode(
        {
            "chat_id": gid,
            "message_thread_id": tid,
            "text": intro,
            "parse_mode": "HTML",
        }
    ).encode()
    req2 = urllib.request.Request(url2, data=body, method="POST")
    with urllib.request.urlopen(req2, timeout=30) as r:
        print("intro", json.loads(r.read().decode()).get("ok"))


if __name__ == "__main__":
    main()
