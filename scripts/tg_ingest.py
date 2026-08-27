"""tg_ingest.py -- приём сырых клипов из Telegram в inbox/clients/<client_id>/.

Что делает: смотрит, какие видео есть в чате/группе (через Telethon),
и скачивает новые в inbox/clients/<client_id>/.

ЧЕСТНО О ГРАНИЦАХ:
  1. Этот скрипт использует user-API (Telethon), поэтому НЕТ лимита в 20 МБ!
     Скачиваются видео любого размера (до ~2 GB).
  2. Требует TELEGRAM_API_ID и TELEGRAM_API_HASH в файле .env.
  3. При первом запуске скрипт запросит номер телефона и код из Telegram.
     Сессия сохраняется локально в файл .session (он должен быть в .gitignore).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT / "scripts"))

try:
    import dotenv
    from telethon import TelegramClient
    from telethon.tl.types import DocumentAttributeVideo, DocumentAttributeFilename
    from telethon.errors import SessionPasswordNeededError
except ImportError:
    print("Ошибка: не установлены библиотеки telethon и/или python-dotenv.")
    print("Выполни: pip install telethon python-dotenv")
    sys.exit(1)

dotenv.load_dotenv(PROJECT / ".env", override=True)

INBOX = PROJECT / "inbox" / "clients"
STATE_PATH = PROJECT / "build" / "tg_ingest_state.json"
SESSION_PATH = PROJECT / ".tg_ingest.session"

VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi", ".mpg", ".mpeg"}
CLIENT_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,30}[a-z0-9]$")
WIN_RESERVED = ({"con", "prn", "aux", "nul"}
                | {f"com{i}" for i in range(10)} | {f"lpt{i}" for i in range(10)})


def say(msg: str = "") -> None:
    try:
        print(msg)
    except UnicodeEncodeError:
        enc = sys.stdout.encoding or "ascii"
        print(msg.encode(enc, errors="replace").decode(enc, errors="replace"))


def human(n: int | None) -> str:
    if not n:
        return "?"
    return f"{n / 1e6:.1f} MB"


def hms(sec: int | None) -> str:
    if not sec:
        return "-"
    return f"{sec // 60}:{sec % 60:02d}"


def rel(p: Path) -> str:
    try:
        return str(p.relative_to(PROJECT)).replace("\\", "/")
    except ValueError:
        return str(p).replace("\\", "/")


def load_state() -> dict:
    fresh = {"version": 2, "last_msg_id": 0, "files": {}}
    if STATE_PATH.exists():
        try:
            st = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            say(f"warn: unreadable {STATE_PATH.name}, starting fresh")
            return fresh
        if not isinstance(st, dict):
            return fresh
        if not isinstance(st.get("files"), dict):
            st["files"] = {}
        # clean bad files
        bad = [u for u, v in st["files"].items() if not isinstance(v, dict) or not isinstance(v.get("path", ""), str)]
        for u in bad:
            st["files"].pop(u, None)
        return st
    return fresh


def save_state(st: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")


def allowed_chats(explicit: str | None) -> set[int]:
    if explicit:
        try:
            return {int(explicit)}
        except ValueError:
            pass
    ids = [os.environ.get("TELEGRAM_GROUP_ID"), os.environ.get("TELEGRAM_CHAT_ID"), os.environ.get("TG_CHAT_ID")]
    out = set()
    for i in ids:
        if i:
            try:
                out.add(int(i))
            except ValueError:
                pass
    return out


def no_chat_msg() -> str:
    return (
        "FAIL: чат-фильтр не задан -- скачивание отменено (fail-closed).\n"
        "1) Впиши в .env  TELEGRAM_GROUP_ID=<id группы>  (или TELEGRAM_CHAT_ID=<id лички>).\n"
        "2) Разово:  pull --client <id> --chat <chat_id>.\n"
        "3) Чтобы узнать ID чатов, запусти:  list --any-chat"
    )


def safe_stem(name: str) -> str:
    stem = Path(name).stem
    stem = re.sub(r"[^A-Za-z0-9._-]+", "-", stem).strip("-._")
    return stem[:60]


def dest_name(msg_id: int, date: int, file_name: str | None, mime: str | None) -> str:
    ext = Path(file_name or "").suffix.lower()
    if ext not in VIDEO_EXT:
        if mime == "video/mp4": ext = ".mp4"
        elif mime == "video/quicktime": ext = ".mov"
        else: ext = ".mp4"
    stem = safe_stem(file_name or "")
    if not stem:
        stem = time.strftime("%Y%m%d-%H%M%S", time.gmtime(date))
    return f"tg-{msg_id}-{stem}{ext}"


def resolve_target(dest_dir: Path, name: str, uid: str | None, st: dict) -> Path:
    target = dest_dir / name
    if not target.exists():
        return target
    owner = next((u for u, v in st.get("files", {}).items() if v.get("path") == rel(target)), None)
    if owner is None or owner == uid:
        return target
    tag = uid[:8] if uid else "nouid"
    return dest_dir / f"{target.stem}-{tag}{target.suffix}"


async def get_media_items(client: TelegramClient, chats: set[int] | None, limit: int, topic: int | None) -> tuple[list[dict], int]:
    items = []
    max_id = 0
    
    if not chats:
        return items, max_id

    for chat_id in chats:
        try:
            kwargs = {"limit": limit}
            if topic:
                kwargs["reply_to"] = topic
            
            async for msg in client.iter_messages(chat_id, **kwargs):
                max_id = max(max_id, msg.id)
                if not msg.media or not hasattr(msg.media, 'document'):
                    continue
                
                doc = msg.media.document
                if not doc.mime_type.startswith('video/'):
                    continue
                
                file_name = None
                duration = 0
                for attr in doc.attributes:
                    if isinstance(attr, DocumentAttributeFilename):
                        file_name = attr.file_name
                    elif isinstance(attr, DocumentAttributeVideo):
                        duration = attr.duration

                uid = str(doc.id)
                
                items.append({
                    "msg": msg,
                    "uid": uid,
                    "size": doc.size,
                    "duration": duration,
                    "file_name": file_name,
                    "mime": doc.mime_type,
                    "message_id": msg.id,
                    "date": int(msg.date.timestamp()),
                    "caption": msg.text or "",
                    "chat_id": chat_id,
                    "skip": []
                })
        except Exception as e:
            say(f"warn: ошибка чтения чата {chat_id}: {e}")
            
    items.sort(key=lambda x: x["message_id"])
    return items, max_id


async def cmd_list(client: TelegramClient, args) -> int:
    chats = None if args.any_chat else allowed_chats(args.chat)
    if args.any_chat or not chats:
        say("=== Список доступных диалогов (последние 10) ===")
        async for dialog in client.iter_dialogs(limit=10):
            say(f"ID: {dialog.id:<15} Name: {dialog.name}")
        say("=" * 50)
        
        if not chats and not args.any_chat:
            say(no_chat_msg())
            return 1
            
        if args.any_chat:
            chats = {d.id async for d in client.iter_dialogs(limit=5)}

    items, _ = await get_media_items(client, chats, args.limit, args.topic)
    
    say(f"=== tg_ingest list === media={len(items)}")
    if not items:
        say("Пусто -- не найдено видео в указанных чатах.")
        return 0

    st = load_state()
    for it in items:
        marks = list(it["skip"])
        if it["uid"] in st["files"]:
            marks.append("already ingested")
            
        note = ("  [" + ", ".join(marks) + "]") if marks else "  [ok]"
        name = dest_name(it["message_id"], it["date"], it["file_name"], it["mime"])
        say(f"  msg={it['message_id']} video "
            f"{human(it['size']):>9} {hms(it['duration']):>6}  "
            f"chat={it['chat_id']} -> {name}{note}")
        if it["caption"]:
            say(f"        caption: {it['caption'][:140]}")
    
    say(f"=== visible={len(items)} (ничего не скачано: это list) ===")
    return 0


async def cmd_pull(client: TelegramClient, args) -> int:
    client_slug = (args.client or "").strip().lower()
    if client_slug in WIN_RESERVED or not CLIENT_RE.match(client_slug):
        say(f"FAIL: некорректный --client '{args.client}'. (CLIENT-CLIPS-SPEC п.1).")
        return 1

    chats = allowed_chats(args.chat)
    if not chats:
        say(no_chat_msg())
        return 1

    dest_dir = INBOX / client_slug
    dest_dir.mkdir(parents=True, exist_ok=True)
    
    items, max_upd = await get_media_items(client, chats, args.limit, args.topic)
    st = load_state()
    
    say(f"=== tg_ingest pull -> inbox/clients/{client_slug} === media={len(items)}")
    
    if not items:
        say("Пусто -- видео не найдено.")
        return 0

    dl = skipped = errors = 0
    
    for it in items:
        name = dest_name(it["message_id"], it["date"], it["file_name"], it["mime"])
        if it["skip"]:
            say(f"  SKIP {name}  ({', '.join(it['skip'])})")
            skipped += 1
            continue
            
        target = resolve_target(dest_dir, name, it["uid"], st)
        name = target.name
        known = st["files"].get(it["uid"])
        
        if target.exists() and not args.force:
            say(f"  SKIP {name}  (уже в inbox, {human(target.stat().st_size)})")
            skipped += 1
            continue
        if known and not args.force:
            say(f"  SKIP {name}  (уже принят ранее -> {known.get('path')}; --force чтобы заново)")
            skipped += 1
            continue
            
        say(f"  GET  {name}  {human(it['size'])} {hms(it['duration'])} ...")
        
        try:
            await client.download_media(it["msg"].media.document, file=str(target))
            st["files"][it["uid"]] = {
                "path": rel(target),
                "size": target.stat().st_size,
                "message_id": it["message_id"],
                "date": it["date"],
                "client": client_slug,
                "caption": it["caption"][:200],
            }
            dl += 1
            say(f"  OK   {name}  {human(target.stat().st_size)}")
        except Exception as e:
            say(f"  FAIL {name}  download: {e}")
            errors += 1
            
        save_state(st)

    st["last_msg_id"] = max(st.get("last_msg_id", 0), max_upd)
    save_state(st)
    
    say(f"=== downloaded={dl} skipped={skipped} errors={errors} | state={rel(STATE_PATH)} ===")
    say(f"Папка: {dest_dir}")
    if dl:
        say("Дальше: глазами проверить клипы в папке (звук/кадр), потом сборка.")
        
    return 1 if errors else 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="tg_ingest.py",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = p.add_subparsers(dest="cmd")

    def common(sp):
        sp.add_argument("--chat", help="только этот chat_id (по умолчанию: из .env)")
        sp.add_argument("--any-chat", action="store_true",
                        help="не фильтровать по чату (диагностика, выведет список ID чатов)")
        sp.add_argument("--topic", type=int, help="только эта тема форума (message_thread_id)")
        sp.add_argument("--limit", type=int, default=100,
                        help="глубина поиска сообщений (по умолчанию 100)")

    sp_list = sub.add_parser("list", help="показать видимые видео БЕЗ скачивания")
    common(sp_list)

    sp_pull = sub.add_parser("pull", help="скачать новые видео в inbox/clients/<id>/")
    sp_pull.add_argument("--client", required=True, help="client_id (слаг: meronkul)")
    sp_pull.add_argument("--force", action="store_true",
                         help="перекачать даже то, что уже принято")
    common(sp_pull)
    return p


async def main_async() -> int:
    parser = build_parser()
    if len(sys.argv) < 2:
        parser.print_help()
        return 0
    args = parser.parse_args()

    api_id = os.environ.get("TELEGRAM_API_ID")
    api_hash = os.environ.get("TELEGRAM_API_HASH")

    if not api_id or not api_hash:
        say("Ошибка: отсутствуют ключи TELEGRAM_API_ID и/или TELEGRAM_API_HASH в .env")
        say("1) Зайди на https://my.telegram.org и создай приложение, чтобы получить ключи.")
        say("2) Впиши их в файл .env:")
        say("   TELEGRAM_API_ID=1234567")
        say("   TELEGRAM_API_HASH=abcdef...")
        return 2

    client = TelegramClient(str(SESSION_PATH), int(api_id), api_hash)
    await client.start()

    if args.cmd == "list":
        return await cmd_list(client, args)
    if args.cmd == "pull":
        return await cmd_pull(client, args)

    parser.print_help()
    return 0


if __name__ == "__main__":
    import asyncio
    sys.exit(asyncio.run(main_async()))
