"""Minimal Telegram delivery bot for O·TIZIM shorts packs.

Sends so files OPEN correctly in Telegram:
  - video  -> sendVideo  (plays inline)
  - cover  -> sendPhoto
  - texts  -> messages (copy-paste)

ZIP is optional second message (archive for download).

Setup (owner):
  1. @BotFather -> /newbot -> copy token
  2. Put in .env:
       TELEGRAM_BOT_TOKEN=...
       TELEGRAM_CHAT_ID=...   # your user id or group id
  3. Write /start to the bot once (so it can message you)
  4. Run locally (no cloud host needed for v1):
       PYTHONUTF8=1 python scripts/telegram_delivery_bot.py send 01
       PYTHONUTF8=1 python scripts/telegram_delivery_bot.py listen

Chat id: python scripts/telegram_delivery_bot.py whoami
  (after you messaged the bot, lists recent updates with chat ids)
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
API = "https://api.telegram.org/bot{token}/{method}"


def load_env() -> dict[str, str]:
    env: dict[str, str] = {}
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


def api(token: str, method: str, data: dict | None = None, files: dict | None = None):
    url = API.format(token=token, method=method)
    if files:
        # multipart
        import uuid

        boundary = "----GrokBoundary" + uuid.uuid4().hex
        body = bytearray()
        if data:
            for k, v in data.items():
                body.extend(f"--{boundary}\r\n".encode())
                body.extend(f'Content-Disposition: form-data; name="{k}"\r\n\r\n'.encode())
                body.extend(str(v).encode("utf-8"))
                body.extend(b"\r\n")
        for name, (filename, raw, mime) in files.items():
            body.extend(f"--{boundary}\r\n".encode())
            body.extend(
                f'Content-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'.encode()
            )
            body.extend(f"Content-Type: {mime}\r\n\r\n".encode())
            body.extend(raw)
            body.extend(b"\r\n")
        body.extend(f"--{boundary}--\r\n".encode())
        req = urllib.request.Request(
            url,
            data=bytes(body),
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
    else:
        payload = urllib.parse.urlencode(data or {}).encode()
        req = urllib.request.Request(url, data=payload, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Telegram API {method} {e.code}: {err[:500]}") from e


def cmd_whoami(token: str) -> None:
    r = api(token, "getUpdates", {"limit": 20})
    if not r.get("ok"):
        print(r)
        return
    seen = set()
    for u in r.get("result", []):
        chat = (u.get("message") or u.get("edited_message") or {}).get("chat") or {}
        cid = chat.get("id")
        if cid is None or cid in seen:
            continue
        seen.add(cid)
        print(f"chat_id={cid}  type={chat.get('type')}  title/name={chat.get('title') or chat.get('username') or chat.get('first_name')}")
    if not seen:
        print("No updates. Open the bot in Telegram and send /start, then run whoami again.")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip() if path.exists() else ""


def send_copyblock(token: str, chat_id: str, title: str, body: str) -> None:
    """Send `body` as a Telegram code block — one tap copies the whole thing.

    Telegram renders ``` fenced blocks with a copy button. Owner 2026-07-17:
    the Instagram description must be one-tap-copyable. Falls back to plain
    text if MarkdownV2 is rejected, so delivery never breaks.
    """
    def esc_cap(s: str) -> str:  # MarkdownV2 escaping for the caption line
        for ch in r"_*[]()~`>#+-=|{}.!":
            s = s.replace(ch, "\\" + ch)
        return s

    safe_body = body.replace("\\", "\\\\").replace("`", "\\`")
    text = f"*{esc_cap(title)}*\n```\n{safe_body}\n```"
    try:
        api(token, "sendMessage",
            {"chat_id": chat_id, "text": text, "parse_mode": "MarkdownV2"})
    except Exception as e:
        print(f"copyblock MarkdownV2 failed ({e}); plain fallback")
        api(token, "sendMessage", {"chat_id": chat_id, "text": f"{title}\n\n{body}"})


def send_pack(token: str, chat_id: str, sid: str) -> None:
    """Send a clean, low-noise pack that is ALSO a full cloud backup.

    Owner rule 2026-07-17: fewer messages, no spam, and EVERYTHING lands in
    Telegram (zip = complete backup) so the PC copy can be cleaned safely.

    Layout (5 msgs, down from 8):
      1) video  (plays inline; caption = short id)
      2) cover  (photo)
      3) POST   (own message — one-tap copy into Instagram)
      4) INFO   (music + how-to + links combined, structured)
      5) zip    (full delivery archive — cloud backup)
    """
    d = PROJECT / "delivery" / f"short-{sid}"
    if not d.exists():
        import subprocess

        subprocess.run(
            [sys.executable, str(PROJECT / "scripts" / "pack_delivery.py"), sid],
            check=True, cwd=PROJECT,
        )
    video = d / "01-video.mp4"
    cover = d / "02-cover.jpg"
    post = d / "03-POST.txt"
    music = d / "04-MUSIC.txt"
    howto = d / "05-HOW-TO.txt"
    links = d / "06-LINKS.txt"
    zpath = PROJECT / "delivery" / f"short-{sid}.zip"

    sent = 0

    # 1) video (plays inline). Fold the intro into the caption -> no extra msg.
    if video.exists():
        size_mb = video.stat().st_size / 1e6
        print(f"sendVideo {size_mb:.1f} MB ...")
        raw = video.read_bytes()
        if size_mb > 49:
            print("WARN: >49MB — cloud Bot API may reject; sending as document")
            api(token, "sendDocument",
                {"chat_id": chat_id, "caption": f"short-{sid}.mp4"},
                files={"document": (video.name, raw, "video/mp4")})
        else:
            api(token, "sendVideo",
                {"chat_id": chat_id, "caption": f"🎬 short-{sid} · O·TIZIM Reels"},
                files={"video": (video.name, raw, "video/mp4")})
        sent += 1
        time.sleep(0.4)

    # 2) cover
    if cover.exists():
        api(token, "sendPhoto",
            {"chat_id": chat_id, "caption": f"🖼 обложка short-{sid}"},
            files={"photo": (cover.name, cover.read_bytes(), "image/jpeg")})
        sent += 1
        time.sleep(0.3)

    # 3) POST — one-tap copy block (Telegram ``` -> copy button) into IG
    post_txt = _read(post)
    if post_txt:
        send_copyblock(token, chat_id, "Instagram tavsifi · 1 tap = nusxa", post_txt)
        sent += 1
        time.sleep(0.25)

    # 4) INFO — music + how-to + links combined into ONE structured message
    parts = []
    if _read(music):
        parts.append("🎵 МУЗЫКА\n" + _read(music))
    if _read(howto):
        parts.append("📲 КАК ЗАЛИТЬ\n" + _read(howto))
    if _read(links):
        parts.append("🔗 ССЫЛКИ\n" + _read(links))
    if parts:
        info = "\n\n———\n\n".join(parts)
        if len(info) > 4000:
            info = info[:3990] + "\n…"
        api(token, "sendMessage", {"chat_id": chat_id, "text": info})
        sent += 1
        time.sleep(0.25)

    # 5) zip — full backup so nothing lives only on the PC
    if zpath.exists() and zpath.stat().st_size < 49_000_000:
        print("sendDocument zip ...")
        api(token, "sendDocument",
            {"chat_id": chat_id,
             "caption": f"📦 short-{sid}.zip · полный пакет (бэкап в облаке)"},
            files={"document": (zpath.name, zpath.read_bytes(), "application/zip")})
        sent += 1
    elif zpath.exists():
        print("WARN: zip >49MB, cloud Bot API can't send it (use local Bot API later)")

    print(f"DONE send pack {sid} — {sent} messages. Всё в Telegram, "
          f"локальную копию delivery/short-{sid} можно чистить.")


def cmd_listen(token: str, chat_id: str | None) -> None:
    """Simple long-poll: /pack 01  -> send pack."""
    offset = 0
    print("Listening… commands: /pack 01   /start   (Ctrl+C stop)")
    while True:
        r = api(token, "getUpdates", {"timeout": 50, "offset": offset})
        for u in r.get("result", []):
            offset = max(offset, u["update_id"] + 1)
            msg = u.get("message") or {}
            text = (msg.get("text") or "").strip()
            chat = msg.get("chat") or {}
            cid = str(chat.get("id", ""))
            if not text:
                continue
            print(f"<{cid}> {text}")
            if text.startswith("/start"):
                api(
                    token,
                    "sendMessage",
                    {
                        "chat_id": cid,
                        "text": "O·TIZIM delivery bot.\nКоманды:\n/pack 01 — отправить пакет short-01\n(видео откроется для просмотра)",
                    },
                )
            elif text.startswith("/pack"):
                parts = text.split()
                sid = parts[1] if len(parts) > 1 else "01"
                if chat_id and cid != str(chat_id):
                    api(token, "sendMessage", {"chat_id": cid, "text": "Unauthorized chat."})
                    continue
                try:
                    send_pack(token, cid, sid.zfill(2))
                except Exception as e:
                    api(token, "sendMessage", {"chat_id": cid, "text": f"Error: {e}"})
        time.sleep(0.2)


def main() -> None:
    env = load_env()
    token = env.get("TELEGRAM_BOT_TOKEN") or env.get("TG_BOT_TOKEN")
    chat_id = env.get("TELEGRAM_CHAT_ID") or env.get("TG_CHAT_ID")
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(0)
    cmd = sys.argv[1]
    if not token:
        sys.exit("Set TELEGRAM_BOT_TOKEN in .env (from @BotFather)")
    if cmd == "whoami":
        cmd_whoami(token)
    elif cmd == "send":
        sid = sys.argv[2] if len(sys.argv) > 2 else "01"
        if not chat_id:
            sys.exit("Set TELEGRAM_CHAT_ID in .env (run: whoami after /start)")
        send_pack(token, chat_id, sid.zfill(2))
    elif cmd == "listen":
        cmd_listen(token, chat_id)
    else:
        sys.exit("commands: whoami | send NN | listen")


if __name__ == "__main__":
    main()
