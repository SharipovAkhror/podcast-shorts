"""Send finished shorts to Telegram Saved Messages (Избранное).

Needs one of:
  A) Session already logged in (telegram.session next to this script / project root)
  B) Env TELEGRAM_API_ID + TELEGRAM_API_HASH + interactive login first time
  C) Env TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID (bot can only send to a chat,
     not true Saved Messages — use for fallback)

Usage:
  python scripts/send_telegram_saved.py shorts/short-01.mp4 shorts/short-03.mp4 shorts/short-04.mp4
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


def load_dotenv():
    env = PROJECT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


async def send_user_api(paths: list[Path]) -> None:
    from telethon import TelegramClient

    api_id = int(os.environ["TELEGRAM_API_ID"])
    api_hash = os.environ["TELEGRAM_API_HASH"]
    session = PROJECT / "telegram"
    client = TelegramClient(str(session), api_id, api_hash)
    await client.start()  # prompts phone/code on first run
    me = await client.get_me()
    print(f"Logged in as {me.first_name} (@{getattr(me, 'username', None)})")
    for p in paths:
        print(f"Sending {p.name} ({p.stat().st_size // 1_000_000} MB) -> Saved Messages...")
        await client.send_file("me", p, caption=f"ReelArchitect · {p.stem}")
        print(f"  OK {p.name}")
    await client.disconnect()
    print("All sent to Saved Messages (me).")


async def send_bot_api(paths: list[Path]) -> None:
    import urllib.request
    import json

    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat = os.environ["TELEGRAM_CHAT_ID"]
    for p in paths:
        print(f"Bot send {p.name} -> chat {chat}...")
        boundary = "----ReelArchitectBoundary"
        body = bytearray()
        fields = {"chat_id": chat, "caption": f"ReelArchitect · {p.stem}"}
        for k, v in fields.items():
            body += f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
        data = p.read_bytes()
        body += (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"video\"; filename=\"{p.name}\"\r\n"
            f"Content-Type: video/mp4\r\n\r\n"
        ).encode()
        body += data
        body += f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{token}/sendVideo",
            data=bytes(body),
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=600) as resp:
            out = json.loads(resp.read().decode())
        if not out.get("ok"):
            raise SystemExit(f"Bot API fail: {out}")
        print(f"  OK {p.name}")
    print("All sent via bot.")


def main() -> None:
    load_dotenv()
    paths = [Path(a).resolve() for a in sys.argv[1:]]
    if not paths:
        paths = [
            PROJECT / "shorts" / "short-01.mp4",
            PROJECT / "shorts" / "short-03.mp4",
            PROJECT / "shorts" / "short-04.mp4",
        ]
    for p in paths:
        if not p.exists() or p.stat().st_size < 100_000:
            raise SystemExit(f"Missing/too small: {p}")

    if os.environ.get("TELEGRAM_API_ID") and os.environ.get("TELEGRAM_API_HASH"):
        asyncio.run(send_user_api(paths))
    elif os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID"):
        asyncio.run(send_bot_api(paths))
    else:
        print(
            "NO TELEGRAM CREDENTIALS.\n"
            "For Saved Messages (Избранное) add to .env:\n"
            "  TELEGRAM_API_ID=...\n"
            "  TELEGRAM_API_HASH=...\n"
            "Get free at https://my.telegram.org → API development tools\n"
            "First run will ask phone + code once, then session is saved.\n"
            "Fallback (not Saved Messages): TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID"
        )
        raise SystemExit(2)


if __name__ == "__main__":
    main()
