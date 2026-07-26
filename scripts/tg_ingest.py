"""tg_ingest.py -- приём сырых клипов из Telegram в inbox/clients/<client_id>/.

Что делает: смотрит, какие видео бот ВИДИТ в чате/группе (getUpdates, read-only),
и скачивает новые в inbox/clients/<client_id>/ (getFile). Ничего никуда не
отправляет: только чтение и скачивание.

ЧЕСТНО О ГРАНИЦАХ (читать до того, как строить на этом процесс):
  1. Bot API СКАЧИВАЕТ максимум 20 MB на файл (getFile). Это ДРУГОЙ лимит, чем
     ~50 MB на отправку, вокруг которого пляшет telegram_delivery_bot (GOTCHAS X10).
     Половина готовых шортов в shorts/ уже больше 20 MB -> сырые клипы с телефона
     этот путь чаще всего НЕ вытянет. Обходной путь печатается при первом отказе.
  2. Самый надёжный приём (по разведке 2026-07-26) -- НЕ этот скрипт:
       ранг 1: user-API (Telethon, лимит ~2 GB) -- нужны TELEGRAM_API_ID/HASH
               с my.telegram.org + один вход по коду. Их в .env сейчас НЕТ.
       ранг 2: владелец сам сохраняет файлы из Telegram Desktop в
               inbox/clients/<client_id>/ -- ноль кода, ноль лимитов.
       ранг 3: ЭТОТ скрипт (bot getFile) -- быстро, но упирается в 20 MB.
  3. Скрипт НЕ двигает offset у getUpdates. Плюс: не крадёт апдейты у
     `telegram_delivery_bot.py listen` / `inbox`. Минус: Telegram держит апдейты
     ~24 часа -- то, что старше, бот уже не увидит никакими командами.
  4. Бот видит медиа в группе, потому что он там АДМИН (privacy mode иначе режет
     чужие сообщения). Статус проверен, но на реальном видео НЕ подтверждён --
     если `list` пуст, а видео в группе есть, причина печатается подсказкой.
  5. Чат-гейт fail-closed: без TELEGRAM_GROUP_ID/TELEGRAM_CHAT_ID (или --chat)
     `pull` ОТКАЗЫВАЕТСЯ качать; `list` показывает всё, но громко предупреждает.

CLI:
  PYTHONUTF8=1 python scripts/tg_ingest.py list
  PYTHONUTF8=1 python scripts/tg_ingest.py list --any-chat
  PYTHONUTF8=1 python scripts/tg_ingest.py pull --client meronkul
  PYTHONUTF8=1 python scripts/tg_ingest.py pull --client meronkul --topic 4 --force

Состояние: build/tg_ingest_state.json (last_update_id + уже принятые файлы).
Идемпотентность: файл, который уже лежит в inbox или записан в state, не качается
повторно (перекачать -- только с --force).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

# Reuse the delivery bot's env + HTTP conventions instead of forking them
# (smoke law: import the real thing, no drift). We never modify that module.
import telegram_delivery_bot as bot  # noqa: E402

INBOX = PROJECT / "inbox" / "clients"
STATE_PATH = PROJECT / "build" / "tg_ingest_state.json"
# Bot API file download endpoint: a plain GET to a DIFFERENT host path than
# the /bot<token>/<method> template bot.api() uses.
FILE_API = "https://api.telegram.org/file/bot{token}/{file_path}"

# Bot API DOWNLOAD cap: "bots can currently download files of up to 20MB".
# 20 MB = 20 * 1024 * 1024 = 20 971 520 bytes. Above it getFile answers
# HTTP 400 "file is too big" -- we pre-check AND report the API verdict.
GETFILE_MAX_BYTES = 20 * 1024 * 1024
BORDERLINE_BYTES = 20 * 1000 * 1000  # 20.0 MB decimal: attempt, but warn

VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi", ".mpg", ".mpeg"}
MIME_EXT = {
    "video/mp4": ".mp4",
    "video/quicktime": ".mov",
    "video/x-matroska": ".mkv",
    "video/webm": ".webm",
    "video/x-msvideo": ".avi",
}
CLIENT_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,30}[a-z0-9]$")
# Windows cannot host a folder named after a device, whatever the extension:
# inbox/clients/con/ -> NotADirectoryError deep inside mkdir.
WIN_RESERVED = ({"con", "prn", "aux", "nul"}
                | {f"com{i}" for i in range(10)} | {f"lpt{i}" for i in range(10)})
CHUNK = 1 << 20  # 1 MB
# First bytes of the containers Telegram actually serves. Anything else (an HTML
# error page, a JSON verdict) must NOT be renamed to .mp4 and logged as a clip.
MP4_ATOMS = {b"ftyp", b"moov", b"mdat", b"free", b"skip", b"wide", b"pnot"}
MAGIC_HEAD = {
    b"\x1a\x45\xdf\xa3": "matroska/webm",
    b"RIFF": "avi/riff",
    b"\x00\x00\x01\xba": "mpeg-ps",
    b"\x30\x26\xb2\x75": "asf/wmv",
    b"FLV\x01": "flv",
}


# ------------------------------------------------------------------ output
def say(msg: str = "") -> None:
    """Print that survives a cp866/cp1251 console (GOTCHAS X1)."""
    try:
        print(msg)
    except UnicodeEncodeError:
        enc = sys.stdout.encoding or "ascii"
        print(msg.encode(enc, errors="replace").decode(enc, errors="replace"))


def scrub(text: str, token: str) -> str:
    """Strip the bot token from any text before it can reach the console."""
    if not token:
        return text
    out = text.replace(token, "<TOKEN>")
    if ":" in token:
        out = out.replace(token.split(":", 1)[1], "<TOKEN>")
    return out


def rel(p: Path) -> str:
    """Repo-relative path for printing/state (never raises on an outside path)."""
    try:
        return str(p.relative_to(PROJECT)).replace("\\", "/")
    except ValueError:
        return str(p).replace("\\", "/")


def human(n: int | None) -> str:
    if not n:
        return "?"
    return f"{n / 1e6:.1f} MB"


def hms(sec: int | None) -> str:
    if not sec:
        return "-"
    return f"{sec // 60}:{sec % 60:02d}"


def need_token_msg() -> str:
    """Exactly what the owner must do, 3 lines, Russian."""
    return (
        "Нет токена: в .env нет TELEGRAM_BOT_TOKEN.\n"
        "1) @BotFather -> /mybots -> свой бот -> API Token (или /newbot) -> скопируй токен.\n"
        "2) Впиши в файл .env строку  TELEGRAM_BOT_TOKEN=<токен>  и запусти команду снова."
    )


def oversize_help(client: str | None) -> str:
    dest = f"inbox/clients/{client}/" if client else "inbox/clients/<client_id>/"
    return (
        "ЛИМИТ Bot API: бот скачивает максимум 20 MB на файл (getFile, 20971520 байт).\n"
        "Крупные клипы этим путём НЕ забрать. Два рабочих варианта:\n"
        f"  1) Сейчас, без настройки: Telegram Desktop -> правый клик по видео -> "
        f"'Сохранить как...' -> папка {dest} (лимита нет, качество исходное).\n"
        "  2) Автоматически: user-API (Telethon, лимит ~2 GB). Нужны TELEGRAM_API_ID и "
        "TELEGRAM_API_HASH с my.telegram.org плюс один вход по коду -- скажи, и подключу.\n"
        "Важно: если ты отправлял клипы 'как файл' (без сжатия), они ещё больше -- вариант 1."
    )


def no_chat_msg() -> str:
    """Fail-closed: без фильтра pull забрал бы видео из ЛЮБОГО видимого чата."""
    return (
        "FAIL: чат-фильтр не задан -- скачивание отменено (fail-closed).\n"
        "Без фильтра бот утащил бы в папку клиента видео из ЛЮБОГО чата, который видит.\n"
        "1) Впиши в .env  TELEGRAM_GROUP_ID=<id группы>  (или TELEGRAM_CHAT_ID=<id лички>).\n"
        "2) Не знаешь id: PYTHONUTF8=1 python scripts/tg_ingest.py list --any-chat -- "
        "нужный id в колонке chat=.\n"
        "3) Разово, без .env:  pull --client <id> --chat <chat_id>.\n"
        "   Сознательно без фильтра (диагностика):  pull --client <id> --any-chat."
    )


def truncation_warn(updates: list[dict], limit: int) -> None:
    """getUpdates отдаёт максимум 100 за раз, а offset мы не двигаем -> пагинации нет."""
    asked = max(1, min(limit, 100))
    if len(updates) >= asked:
        say(f"!!! ВНИМАНИЕ: getUpdates отдал {len(updates)} апдейтов = запрошенный максимум "
            f"({asked}). В буфере МОЖЕТ быть больше, и этот скрипт их не достанет: offset не "
            "двигаем, повторный запуск вернёт ТЕ ЖЕ апдейты. Остальное -- Telethon "
            "(CLIENT-INTAKE-PIPELINE.md G0) или папка.")


def empty_help() -> str:
    return (
        "Пусто -- бот не видит ни одного видео. Возможные причины:\n"
        "  - Telegram хранит апдейты ~24 часа: всё, что старше, бот уже не увидит.\n"
        "  - Параллельно запущен `telegram_delivery_bot.py listen` -- он забирает апдейты "
        "себе (общий offset). Останови его и пришли видео заново.\n"
        "  - Видео лежит в другом чате/теме: проверь `list --any-chat`.\n"
        "  - Бот не админ в группе (privacy mode): дай ему админа и пришли видео заново."
    )


# ------------------------------------------------------------------ state
def load_state() -> dict:
    fresh = {"version": 1, "last_update_id": 0, "files": {}}
    if STATE_PATH.exists():
        try:
            st = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            say(f"warn: unreadable {STATE_PATH.name}, starting fresh")
            return fresh
        # Valid JSON is not enough: null / [] / "x" / 42 are all valid JSON.
        if not isinstance(st, dict):
            say(f"warn: {STATE_PATH.name} is not a JSON object, starting fresh")
            return fresh
        if not isinstance(st.get("files"), dict):
            say(f"warn: {STATE_PATH.name}: 'files' is not an object, starting with empty files")
            st["files"] = {}
        # One level deeper (ENGINE-FIXME 7.4): every VALUE must be an object too.
        # `resolve_target()` and the "уже принят ранее" skip line both call
        # .get("path") on it, so a hand-edited "uid": "path/as/a/string" turned the
        # real pull into a raw AttributeError. Junk entries are dropped, loudly:
        # the file itself is still protected by the exists-check in cmd_pull.
        bad = [u for u, v in st["files"].items()
               if not isinstance(v, dict) or not isinstance(v.get("path", ""), str)]
        if bad:
            for u in bad:
                st["files"].pop(u, None)
            shown = ", ".join(str(u)[:24] for u in bad[:5])
            say(f"warn: {STATE_PATH.name}: {len(bad)} record(s) in 'files' are not objects "
                f"with a text path -- dropped ({shown}{', ...' if len(bad) > 5 else ''}). "
                f"Эти клипы будут выглядеть как непринятые; файлы на диске не трогаются, "
                f"повторное скачивание отсечёт проверка «уже в inbox».")
        upd = st.get("last_update_id")
        if isinstance(upd, bool) or not isinstance(upd, int) or upd < 0:
            if upd not in (None, 0):
                say(f"warn: {STATE_PATH.name}: last_update_id={upd!r} is not a "
                    f"non-negative integer, reset to 0")
            st["last_update_id"] = 0
        return st
    return fresh


def save_state(st: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")


# ------------------------------------------------------------------ updates
def allowed_chats(explicit: str | None) -> set[str]:
    """Ingest only from the owner's own chats (same gate idea as bot.authorized).

    An empty result means NOT CONFIGURED, never 'allow everything': `pull` refuses
    (no_chat_msg) and `list` shouts about it (ENGINE-FIXME 7.4)."""
    if explicit:
        return {str(explicit)}
    env = bot.load_env()
    ids = [env.get("TELEGRAM_GROUP_ID"), env.get("TELEGRAM_CHAT_ID"), env.get("TG_CHAT_ID")]
    return {str(i) for i in ids if i}


def fetch_updates(token: str, limit: int) -> list[dict]:
    """Read-only getUpdates: NO offset, so nothing is confirmed/consumed and the
    delivery bot's `listen`/`inbox` keep seeing the same updates."""
    r = bot.api(token, "getUpdates", {"limit": max(1, min(limit, 100)), "timeout": 0})
    if not r.get("ok"):
        raise RuntimeError(f"getUpdates not ok: {str(r)[:200]}")
    return r.get("result", [])


def pick_media(msg: dict) -> dict | None:
    """Normalize video / video_note / document(video) into one record."""
    if "video" in msg:
        kind, f = "video", msg["video"]
    elif "video_note" in msg:
        kind, f = "video_note", msg["video_note"]
    elif "animation" in msg:
        kind, f = "animation", msg["animation"]
    elif "document" in msg:
        kind, f = "document", msg["document"]
    else:
        return None
    name = f.get("file_name") or ""
    mime = f.get("mime_type") or ""
    ext = Path(name).suffix.lower()
    videoish = kind in ("video", "video_note") or mime.startswith("video/") or ext in VIDEO_EXT
    return {
        "kind": kind,
        "file_id": f.get("file_id"),
        "uid": f.get("file_unique_id"),
        "size": f.get("file_size"),
        "duration": f.get("duration"),
        "file_name": name,
        "mime": mime,
        "videoish": videoish,
    }


def collect(updates: list[dict], chats: set[str] | None, topic: str | None) -> list[dict]:
    """Flatten updates into media items (newest updates last, as Telegram sends).

    `chats=None` means the caller DELIBERATELY turned the filter off; an empty set
    is not the same thing and lets nothing through (no fail-open by omission)."""
    items: list[dict] = []
    for u in updates:
        msg = (u.get("message") or u.get("edited_message")
               or u.get("channel_post") or u.get("edited_channel_post") or {})
        med = pick_media(msg)
        if not med:
            continue
        chat = msg.get("chat") or {}
        thread = msg.get("message_thread_id")
        reasons = []
        if not med["videoish"]:
            reasons.append("not video")
        if chats is not None and str(chat.get("id")) not in chats:
            reasons.append("off-chat")
        if topic is not None and str(thread) != str(topic):
            reasons.append("off-topic")
        items.append({
            **med,
            "update_id": u.get("update_id"),
            "message_id": msg.get("message_id"),
            "date": msg.get("date"),
            "caption": (msg.get("caption") or "").strip(),
            "chat_id": chat.get("id"),
            "chat_title": chat.get("title") or chat.get("username") or chat.get("first_name"),
            "thread": thread,
            "skip": reasons,
        })
    return items


# ------------------------------------------------------------------ naming
def safe_stem(name: str) -> str:
    stem = Path(name).stem
    stem = re.sub(r"[^A-Za-z0-9._-]+", "-", stem).strip("-._")
    return stem[:60]


def resolve_target(dest_dir: Path, name: str, uid: str | None, st: dict) -> Path:
    """message_id is unique per CHAT, not globally: the same id in the group and
    in the private chat would collide on one filename and silently drop the
    second clip (GOTCHAS X7). If state says this exact name belongs to a
    DIFFERENT file, add the file_unique_id -- still deterministic."""
    target = dest_dir / name
    if not target.exists():
        return target
    owner = next((u for u, v in st.get("files", {}).items() if v.get("path") == rel(target)), None)
    if owner is None or owner == uid:
        return target  # ours (or an earlier ingest) -> the skip rules decide
    # uid is optional in pick_media/collect: keep the name deterministic without it
    # (the caller's exists-check still refuses to overwrite anything).
    tag = uid[:8] if uid else "nouid"
    return dest_dir / f"{target.stem}-{tag}{target.suffix}"


def dest_name(item: dict, api_path: str = "") -> str:
    """Deterministic: tg-<message_id>-<original stem | Telegram message date>.<ext>.

    The date is Telegram's own `message.date` (unix, printed as UTC) -- no clock
    of ours is involved, so the same message always yields the same filename."""
    ext = Path(item.get("file_name") or "").suffix.lower()
    if ext not in VIDEO_EXT:
        ext = MIME_EXT.get(item.get("mime") or "", "")
    if not ext:
        ext = Path(api_path).suffix.lower()
    if ext not in VIDEO_EXT:
        ext = ".mp4"
    stem = safe_stem(item.get("file_name") or "")
    if not stem:
        d = item.get("date")
        stem = time.strftime("%Y%m%d-%H%M%S", time.gmtime(d)) if d else "nodate"
    return f"tg-{item.get('message_id')}-{stem}{ext}"


# ------------------------------------------------------------------ download
def get_file_path(token: str, file_id: str) -> tuple[str | None, str]:
    """getFile -> (file_path, error). Translates the 'file is too big' verdict."""
    try:
        r = bot.api(token, "getFile", {"file_id": file_id})
    except RuntimeError as e:
        msg = scrub(str(e), token)
        if "too big" in msg.lower():
            return None, "OVERSIZE (Telegram: file is too big)"
        return None, msg[:200]
    except urllib.error.URLError as e:
        return None, f"network: {scrub(str(e.reason), token)}"
    if not r.get("ok"):
        return None, scrub(str(r.get("description") or r)[:200], token)
    return (r.get("result") or {}).get("file_path"), ""


def sniff_container(head: bytes) -> str:
    """Name the video container from the first bytes, or '' if it is not one.

    Telegram answers a broken/expired file_path with an HTML or JSON body over
    HTTP 200 -- without this check it would land as a .mp4 in the client folder."""
    for magic, name in MAGIC_HEAD.items():
        if head.startswith(magic):
            return name
    if len(head) >= 8 and head[4:8] in MP4_ATOMS:
        return "mp4/mov (" + head[4:8].decode("ascii") + ")"
    # No MPEG-TS check on purpose: its only marker is the byte 0x47 = ASCII 'G',
    # so a plain-text error body ("Gateway Time-out") would pass as video.
    return ""


def download(token: str, file_path: str, dest: Path, expect: int | None) -> tuple[bool, str]:
    """Stream to <dest>.part, verify size + container, then rename (never leave a
    half file, never rename junk -- GOTCHAS X7: exit 0 != success)."""
    url = FILE_API.format(token=token, file_path=file_path)
    part = dest.with_suffix(dest.suffix + ".part")
    got = 0
    head = b""
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=300) as resp, part.open("wb") as fh:
            while True:
                buf = resp.read(CHUNK)
                if not buf:
                    break
                if len(head) < 32:
                    head += buf[:32 - len(head)]
                fh.write(buf)
                got += len(buf)
    except urllib.error.HTTPError as e:
        part.unlink(missing_ok=True)
        return False, f"HTTP {e.code} {scrub(str(e.reason), token)}"
    except urllib.error.URLError as e:
        part.unlink(missing_ok=True)
        return False, f"network: {scrub(str(e.reason), token)}"
    except OSError as e:
        part.unlink(missing_ok=True)
        return False, f"disk: {e}"
    if expect and got != expect:
        part.unlink(missing_ok=True)
        return False, f"size mismatch: got {got} B, expected {expect} B"
    if got < 10_000:
        part.unlink(missing_ok=True)
        return False, f"too small: {got} B"
    kind = sniff_container(head)
    if not kind:
        part.unlink(missing_ok=True)
        return False, (f"не видео-контейнер: первые байты {head[:12].hex()} "
                       f"(ftyp/matroska/RIFF не найдены) -- {got} B выброшены, "
                       "файл НЕ записан. Если это точно видео, сохрани его из "
                       "Telegram Desktop прямо в папку клиента.")
    part.replace(dest)
    return True, ""


# ------------------------------------------------------------------ commands
def cmd_list(token: str, args) -> int:
    # list только смотрит, поэтому остаётся разрешающим -- но громко говорит об этом.
    chats: set[str] | None = None if args.any_chat else allowed_chats(args.chat)
    unfiltered = not args.any_chat and not chats
    if unfiltered:
        chats = None
    try:
        updates = fetch_updates(token, args.limit)
    except (RuntimeError, urllib.error.URLError) as e:
        say("FAIL getUpdates: " + scrub(str(e), token))
        say("Сеть или токен: проверь интернет; токен -- в .env (не печатаю).")
        return 1
    items = collect(updates, chats, args.topic)
    say(f"=== tg_ingest list === updates={len(updates)} media={len(items)} "
        f"cap={GETFILE_MAX_BYTES} B (20 MB)")
    truncation_warn(updates, args.limit)
    if unfiltered:
        say("!!! ВНИМАНИЕ: ФИЛЬТР ЧАТА НЕ АКТИВЕН -- в .env нет TELEGRAM_GROUP_ID/"
            "TELEGRAM_CHAT_ID, показываю ВСЕ чаты, которые видит бот.")
        say("    Для `pull` этого не хватит: он откажется качать без фильтра "
            "(--chat <id> или TELEGRAM_GROUP_ID в .env).")
    if not items:
        say("")
        say(empty_help())
        return 0
    st = load_state()
    over = 0
    for it in items:
        marks = list(it["skip"])
        if it["uid"] in st["files"]:
            marks.append("already ingested")
        if it["size"] and it["size"] > GETFILE_MAX_BYTES:
            marks.append("OVERSIZE >20MB")
            over += 1
        elif it["size"] and it["size"] > BORDERLINE_BYTES:
            marks.append("borderline ~20MB")
        note = ("  [" + ", ".join(marks) + "]") if marks else "  [ok]"
        say(f"  upd={it['update_id']} msg={it['message_id']} {it['kind']:<10} "
            f"{human(it['size']):>9} {hms(it['duration']):>6}  "
            f"chat={it['chat_id']} thread={it['thread']}  -> {dest_name(it)}{note}")
        if it["caption"]:
            say(f"        caption: {it['caption'][:140]}")
    say(f"=== visible={len(items)} oversize={over} (ничего не скачано: это list) ===")
    if over:
        say("")
        say(oversize_help(None))
    return 0


def cmd_pull(token: str, args) -> int:
    client = (args.client or "").strip().lower()
    if client in WIN_RESERVED:
        say(f"FAIL: --client '{client}' -- зарезервированное имя устройства Windows "
            f"(con/prn/aux/nul/com0-9/lpt0-9): папку с таким именем создать нельзя. "
            f"Возьми другой слаг, напр. 'meronkul' (CLIENT-CLIPS-SPEC п.1).")
        return 1
    if not CLIENT_RE.match(client):
        say(f"FAIL: --client '{args.client}' -- нужен короткий латинский слаг "
            f"(a-z, 0-9, дефис внутри; 2-32 символа, без дефиса в начале и в конце), "
            f"напр. 'meronkul' (CLIENT-CLIPS-SPEC п.1).")
        return 1
    # Fail-closed: сначала гейт чата, только потом создаём папку клиента.
    chats: set[str] | None = None
    if args.any_chat:
        say("!!! ВНИМАНИЕ: --any-chat -- фильтр чата ОТКЛЮЧЁН вручную: приму видео из "
            "ЛЮБОГО чата, который видит бот.")
    else:
        chats = allowed_chats(args.chat)
        if not chats:
            say(no_chat_msg())
            return 1
    dest_dir = INBOX / client
    dest_dir.mkdir(parents=True, exist_ok=True)
    try:
        updates = fetch_updates(token, args.limit)
    except (RuntimeError, urllib.error.URLError) as e:
        say("FAIL getUpdates: " + scrub(str(e), token))
        say("Сеть или токен: проверь интернет; токен -- в .env (не печатаю).")
        return 1
    items = collect(updates, chats, args.topic)
    st = load_state()
    say(f"=== tg_ingest pull -> inbox/clients/{client} === updates={len(updates)} "
        f"media={len(items)} cap=20 MB")
    truncation_warn(updates, args.limit)
    if not items:
        say("")
        say(empty_help())
        return 0

    dl = skipped = over = errors = 0
    max_upd = st["last_update_id"]
    for u in updates:
        if isinstance(u.get("update_id"), int):
            max_upd = max(max_upd, u["update_id"])
    for it in items:
        name = dest_name(it)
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
        if it["size"] and it["size"] > GETFILE_MAX_BYTES:
            say(f"  FAIL {name}  {human(it['size'])} > 20 MB -- Bot API не отдаст этот файл")
            over += 1
            continue
        file_path, err = get_file_path(token, it["file_id"])
        if not file_path:
            if err.startswith("OVERSIZE"):
                say(f"  FAIL {name}  {err}")
                over += 1
            else:
                say(f"  FAIL {name}  getFile: {err}")
                errors += 1
            continue
        say(f"  GET  {name}  {human(it['size'])} {hms(it['duration'])} ...")
        ok, err = download(token, file_path, target, it["size"])
        if not ok:
            say(f"  FAIL {name}  {err}")
            errors += 1
            continue
        st["files"][it["uid"]] = {
            "path": rel(target),
            "size": target.stat().st_size,
            "message_id": it["message_id"],
            "date": it["date"],
            "client": client,
            "caption": it["caption"][:200],
        }
        dl += 1
        say(f"  OK   {name}  {human(target.stat().st_size)}")

    st["last_update_id"] = max_upd
    save_state(st)
    say(f"=== downloaded={dl} skipped={skipped} oversize={over} errors={errors} "
        f"| last_update_id={max_upd} | state={rel(STATE_PATH)} ===")
    say(f"Папка: {dest_dir}")
    if over:
        say("")
        say(oversize_help(client))
    if dl:
        say("Дальше: глазами проверить клипы в папке (звук/кадр), потом сборка.")
    return 1 if (over or errors) else 0


# ------------------------------------------------------------------ main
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
                        help="не фильтровать по чату (диагностика)")
        sp.add_argument("--topic", help="только эта тема форума (message_thread_id)")
        sp.add_argument("--limit", type=int, default=100,
                        help="сколько апдейтов запросить (1..100, по умолчанию 100)")

    sp_list = sub.add_parser("list", help="показать видимые видео БЕЗ скачивания")
    common(sp_list)

    sp_pull = sub.add_parser("pull", help="скачать новые видео в inbox/clients/<id>/")
    sp_pull.add_argument("--client", required=True, help="client_id (слаг: meronkul)")
    sp_pull.add_argument("--force", action="store_true",
                         help="перекачать даже то, что уже принято")
    common(sp_pull)
    return p


def main() -> int:
    parser = build_parser()
    if len(sys.argv) < 2:
        parser.print_help()
        return 0
    args = parser.parse_args()
    env = bot.load_env()
    token = env.get("TELEGRAM_BOT_TOKEN") or env.get("TG_BOT_TOKEN")
    if not token:
        say(need_token_msg())
        return 2
    if args.cmd == "list":
        return cmd_list(token, args)
    if args.cmd == "pull":
        return cmd_pull(token, args)
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
