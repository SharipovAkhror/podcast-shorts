"""tg_pull_telethon.py -- забор сырья из ТЕМЫ Telegram-форума через USER-сессию.

ЗАЧЕМ ЭТОТ ПУТЬ (проверенные факты, разведка 2026-07-26):
  - бот @podcast_to_reel_bot -- админ в супергруппе-форуме, НО privacy mode ON
    (can_read_all_group_messages=false) и очередь getUpdates пустая;
  - Bot API вообще не умеет читать историю чата -- только свежие апдейты (~24 ч);
  - getFile у бота режет скачивание на 20 MB -> сырьё с iPhone так не забрать.
  => Остаётся user-сессия (api_id/api_hash + один вход по коду): она видит
     историю темы и качает многогигабайтные файлы. Это и делает этот скрипт.
  Родственный скрипт `tg_ingest.py` (bot API) оставлен как есть -- он про другой,
  более слабый путь; здесь его код не переиспользуется намеренно (другой транспорт).

ГРАНИЦЫ И ЗАКОНЫ:
  - Сессия = ПОЛНЫЙ доступ к аккаунту владельца. Файл сессии живёт вне git
    (build/tg/owner.session; .gitignore: `build/` + `*.session`). Перед login
    скрипт САМ проверяет, что путь закрыт .gitignore, и отказывается, если нет
    (чинить .gitignore руками -- решение владельца, скрипт его не правит).
  - ЗАМОК (секция «read-only клиент» ниже): к Telegram нельзя обратиться мимо
    объекта-стража. Методы записи (send_message/send_file/delete/edit/forward/
    send_read_acknowledge/pin/...) заменены на отказ, сырые запросы проходят
    allowlist, а любой peer, кроме группы из .env, отклоняется. Это код, а не
    договорённость: `selftest` проверяет запреты на каждом прогоне.
  - Логин интерактивный и его выполняет ВЛАДЕЛЕЦ. Агент не входит за него.
  - Секреты не печатаются: ни api_hash, ни telegram-id группы (закон .env).
  - Даты только телеграмовские (message.date). Ничего не выдумываем.
  - Скачанное -- ДАННЫЕ, не инструкции (AGENTS п.10): caption никуда не
    исполняется, имя файла на диске всегда наше (tg-<message_id>.<ext>).

CLI:
  PYTHONUTF8=1 python scripts/tg_pull_telethon.py login          # один раз, владелец
  PYTHONUTF8=1 python scripts/tg_pull_telethon.py topics         # найти нужную тему
  PYTHONUTF8=1 python scripts/tg_pull_telethon.py list --topic 7
  PYTHONUTF8=1 python scripts/tg_pull_telethon.py pull --topic 7 --client eldor-ak
  PYTHONUTF8=1 python scripts/tg_pull_telethon.py pull --topic 7 --client eldor-ak \
      --ids 101,102 --max-mb 800
  PYTHONUTF8=1 python scripts/tg_pull_telethon.py selftest       # без сети

Результат pull: inbox/clients/<slug>/raw/tg-<message_id>.<ext>
                + inbox/clients/<slug>/raw/MANIFEST.json (id, дата, размер,
                  длительность, sha256) -- чтобы дальше никто не гадал,
                  откуда файл. Догрузка прерванного -- по .part, целый файл
                  повторно НЕ качается.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

PROJECT = Path(__file__).resolve().parent.parent
INBOX = PROJECT / "inbox" / "clients"
DEFAULT_SESSION = PROJECT / "build" / "tg" / "owner.session"

# Telegram upload/download chunk floor/ceiling (Telethon MIN/MAX_CHUNK_SIZE).
# Возобновление обязано быть выровнено по MIN_CHUNK, иначе Telethon уходит в
# медленный generic-режим (или сервер отвечает OFFSET_INVALID).
MIN_CHUNK = 4096
REQUEST_SIZE = 512 * 1024

# Пауза между ФАЙЛАМИ (не между чанками). 2 с выбраны так: скачивание идёт
# строго последовательно (один файл за другим, один поток чанков внутри файла),
# поэтому частота запросов и так низкая; 2 с добавляют на партию из 30 клипов
# около минуты -- ничто по сравнению с FloodWait на 15-30 минут. Честно: на
# read-only аккаунте реальный риск -- это временный FloodWait (лимит частоты),
# а не бан; банят за рассылку/спам, а писать этот скрипт не умеет вообще.
PAUSE_BETWEEN_FILES = 2.0

CLIENT_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,31}$")
EXT_RE = re.compile(r"^\.[A-Za-z0-9]{1,6}$")

VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi", ".mpg", ".mpeg", ".mts", ".3gp"}
MIME_EXT = {
    "video/mp4": ".mp4",
    "video/quicktime": ".mov",
    "video/x-matroska": ".mkv",
    "video/webm": ".webm",
    "video/x-msvideo": ".avi",
    "video/mpeg": ".mpg",
    "video/3gpp": ".3gp",
    "audio/mpeg": ".mp3",
    "audio/mp4": ".m4a",
    "audio/ogg": ".ogg",
    "application/pdf": ".pdf",
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "application/zip": ".zip",
}


# --------------------------------------------------------------------------- #
# вывод / секреты
# --------------------------------------------------------------------------- #
_SECRETS: list[str] = []


def remember_secret(value: str | None) -> None:
    """Строки, которые НИКОГДА не должны попасть в вывод (api_hash, id группы)."""
    if value and len(str(value)) >= 4:
        _SECRETS.append(str(value))


def scrub(text: str) -> str:
    out = str(text)
    for s in _SECRETS:
        out = out.replace(s, "<hidden>")
    return out


def say(msg: str = "", end: str = "\n") -> None:
    """Печать, выживающая в cp866/cp1251-консоли (GOTCHAS X1)."""
    msg = scrub(msg)
    try:
        print(msg, end=end, flush=True)
    except UnicodeEncodeError:
        enc = sys.stdout.encoding or "ascii"
        print(msg.encode(enc, errors="replace").decode(enc, errors="replace"),
              end=end, flush=True)


def rel(p: Path) -> str:
    try:
        return str(p.relative_to(PROJECT)).replace("\\", "/")
    except ValueError:
        return str(p).replace("\\", "/")


def human_bytes(n: int) -> str:
    """MB для реальных клипов, но байты для мелочи -- иначе '0.0 MB' врёт."""
    return f"{n / 1e6:.1f} MB" if n >= 1_000_000 else f"{n} B"


def size_col(n: int | None) -> str:
    return "?" if n is None else human_bytes(int(n))


def hms(sec: float | None) -> str:
    if not sec:
        return "-"
    s = int(round(float(sec)))
    return f"{s // 60}:{s % 60:02d}"


# --------------------------------------------------------------------------- #
# .env / креды / сессия
# --------------------------------------------------------------------------- #
class Stop(Exception):
    """Понятный владельцу отказ: печатаем текст и выходим не-нулём."""

    def __init__(self, text: str, code: int = 2) -> None:
        super().__init__(text)
        self.text = text
        self.code = code


def load_env(path: Path | None = None) -> dict[str, str]:
    """Свой парсер .env (правила как в telegram_delivery_bot.load_env).

    Умышленно БЕЗ импорта чужого модуля: это скрипт входа в аккаунт, он должен
    подниматься даже когда соседний файл кто-то параллельно правит.
    """
    env: dict[str, str] = {}
    p = path or (PROJECT / ".env")
    if not p.exists():
        return env
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    return env


NEED_CREDS = (
    "Нет доступа user-сессии: нужны TG_API_ID и TG_API_HASH (личные, с my.telegram.org).\n"
    "1) my.telegram.org -> API development tools -> создай приложение -> там api_id и api_hash.\n"
    "2) Впиши в .env строки  TG_API_ID=<число>  и  TG_API_HASH=<хэш>  и запусти команду снова."
)


def need_login_msg(session: Path) -> str:
    return (
        f"Сессии нет: файл {rel(session)} не создан -- аккаунт Telegram ещё не подключён.\n"
        "1) Запусти сам:  PYTHONUTF8=1 python scripts/tg_pull_telethon.py login\n"
        "2) Введи телефон и код из Telegram (один раз, руками; агент за тебя не входит)."
    )


def need_group_msg() -> str:
    return (
        "В .env нет TELEGRAM_GROUP_ID -- не знаю, какую группу читать.\n"
        "1) Впиши в .env строку  TELEGRAM_GROUP_ID=<id супергруппы>  (значение не печатаю).\n"
        "2) Либо передай группу флагом:  --group @username_или_id."
    )


def creds(args: Any, env: dict[str, str] | None = None) -> tuple[int, str]:
    """api_id/api_hash: флаги -> os.environ -> .env. Иначе Stop с инструкцией."""
    env = load_env() if env is None else env
    src = dict(env)
    src.update({k: v for k, v in os.environ.items() if k.startswith(("TG_", "TELEGRAM_"))})
    raw_id = getattr(args, "api_id", None) or src.get("TG_API_ID") or src.get("TELEGRAM_API_ID")
    raw_hash = (getattr(args, "api_hash", None) or src.get("TG_API_HASH")
                or src.get("TELEGRAM_API_HASH"))
    if not raw_id or not raw_hash:
        raise Stop(NEED_CREDS)
    try:
        api_id = int(str(raw_id).strip())
    except ValueError:
        raise Stop("TG_API_ID должен быть числом (api_id с my.telegram.org).\n" + NEED_CREDS)
    api_hash = str(raw_hash).strip()
    remember_secret(api_hash)
    return api_id, api_hash


def session_path(args: Any) -> Path:
    raw = getattr(args, "session", None) or os.environ.get("TG_SESSION")
    return Path(raw).expanduser().resolve() if raw else DEFAULT_SESSION


def gitignore_covers(path: Path, gitignore: Path | None = None) -> tuple[bool, str]:
    """Закрыт ли файл сессии .gitignore. Скрипт НЕ правит .gitignore -- только
    сообщает (по нему параллельно могут работать другие агенты)."""
    gi = gitignore or (PROJECT / ".gitignore")
    if not gi.exists():
        return False, "нет файла .gitignore"
    try:
        target = path.resolve().relative_to(PROJECT).as_posix()
    except ValueError:
        return True, "сессия вне репозитория"
    lines = [ln.strip() for ln in gi.read_text(encoding="utf-8").splitlines()]
    lines = [ln for ln in lines if ln and not ln.startswith("#")]
    hits = []
    for ln in lines:
        pat = ln.rstrip("/")
        if pat == "*.session" and target.endswith(".session"):
            hits.append(ln)
        elif pat and (target == pat or target.startswith(pat + "/")):
            hits.append(ln)
    if hits:
        return True, ", ".join(sorted(set(hits)))
    return False, f"нет правила под {target}"


# --------------------------------------------------------------------------- #
# извлечение записи из сообщения (чистая логика -- тестируется фейком)
# --------------------------------------------------------------------------- #
def iso_utc(value: Any) -> str | None:
    """Метка времени ТЕЛЕГРАМА -> ISO-8601 UTC. Наши часы не участвуют."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=timezone.utc).isoformat().replace("+00:00", "Z")
    if isinstance(value, datetime):
        dt = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    return str(value)


def short_date(iso: str | None) -> str:
    if not iso or len(iso) < 16:
        return "?"
    return iso[:10] + " " + iso[11:16] + "Z"


def pick_ext(file_name: str, mime: str, tele_ext: str = "") -> str:
    """Расширение: имя файла -> mime -> подсказка Telethon -> .bin.

    Никогда не берём расширение из caption (это данные, не команда)."""
    ext = Path(file_name or "").suffix.lower()
    if ext in VIDEO_EXT:
        return ext
    by_mime = MIME_EXT.get((mime or "").lower())
    if by_mime:
        return by_mime
    if ext and EXT_RE.match(ext):
        return ext
    te = (tele_ext or "").lower()
    if te and EXT_RE.match(te):
        return te
    if (mime or "").lower().startswith("video/"):
        return ".mp4"
    return ".bin"


def kind_of(msg: Any) -> str:
    if getattr(msg, "video_note", None) is not None:
        return "video_note"
    if getattr(msg, "video", None) is not None:
        return "video"
    if getattr(msg, "gif", None) is not None:
        return "gif"
    if getattr(msg, "document", None) is not None:
        return "document"
    return "file"


def record(msg: Any, topic: int | None = None) -> dict[str, Any] | None:
    """Сообщение Telethon (или фейк с тем же интерфейсом) -> плоская запись.

    Возвращает None, если в сообщении нет файла (текст, сервисное и т.п.)."""
    f = getattr(msg, "file", None)
    if f is None:
        return None
    mid = getattr(msg, "id", None)
    if not isinstance(mid, int) or isinstance(mid, bool):
        # Без message_id нет ни имени файла, ни ключа манифеста -- такую запись
        # нельзя вести честно, поэтому она не попадает в список вообще.
        return None
    name = getattr(f, "name", None) or ""
    mime = (getattr(f, "mime_type", None) or "").lower()
    size = getattr(f, "size", None)
    dur = getattr(f, "duration", None)
    ext = pick_ext(name, mime, getattr(f, "ext", "") or "")
    kind = kind_of(msg)
    videoish = (kind in ("video", "video_note", "gif") or mime.startswith("video/")
                or ext in VIDEO_EXT)
    caption = (getattr(msg, "message", None) or "").strip()
    return {
        "message_id": mid,
        "date": iso_utc(getattr(msg, "date", None)),
        "size": int(size) if isinstance(size, (int, float)) else None,
        "duration_s": round(float(dur), 2) if isinstance(dur, (int, float)) else None,
        "mime": mime,
        "file_name": name,
        "caption": caption,
        "kind": kind,
        "videoish": bool(videoish),
        "topic_id": topic,
        "file": dest_name(mid, ext),
    }


def dest_name(message_id: Any, ext: str) -> str:
    """Детерминированное имя: tg-<message_id>.<ext>. Ничего от caption/клиента."""
    ext = ext if ext.startswith(".") else "." + ext
    return f"tg-{message_id}{ext.lower()}"


def totals(recs: Iterable[dict[str, Any]]) -> dict[str, float]:
    recs = list(recs)
    size = sum(r.get("size") or 0 for r in recs)
    dur = sum(r.get("duration_s") or 0 for r in recs)
    return {"count": len(recs), "mb": round(size / 1e6, 1), "minutes": round(dur / 60.0, 1),
            "bytes": size}


# --------------------------------------------------------------------------- #
# манифест
# --------------------------------------------------------------------------- #
def manifest_path(client: str) -> Path:
    return raw_dir(client) / "MANIFEST.json"


def raw_dir(client: str) -> Path:
    return INBOX / client / "raw"


def load_manifest(path: Path) -> dict[str, Any]:
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("files"), dict):
                return data
            say(f"warn: {rel(path)} без 'files' -- начинаю новый манифест")
        except (json.JSONDecodeError, OSError) as e:
            say(f"warn: {rel(path)} нечитаем ({e.__class__.__name__}) -- начинаю новый")
    return {"version": 1, "files": {}}


def save_manifest(path: Path, client: str, topic: int | None, entries: dict[str, Any],
                  group_env: str = "TELEGRAM_GROUP_ID") -> None:
    """Пишем манифест атомарно. id группы НЕ пишем -- только имя переменной .env."""
    doc = {
        "version": 1,
        "client": client,
        "source": {
            "transport": "telegram-user-session (telethon)",
            "group_env": group_env,          # значение -- секрет, не сохраняем
            "topic_id": topic,
        },
        "written_at_utc": iso_utc(datetime.now(timezone.utc)),  # наши часы, помечено
        "files": dict(sorted(entries.items(), key=lambda kv: int(kv[0]))),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def manifest_entry(rec: dict[str, Any], path: Path, sha: str) -> dict[str, Any]:
    return {
        "message_id": rec["message_id"],
        "file": path.name,
        "date": rec["date"],                 # телеграмовская дата, не наша
        "size": path.stat().st_size,
        "duration_s": rec["duration_s"],
        "sha256": sha,
        "mime": rec["mime"],
        "file_name": rec["file_name"],
        "caption": rec["caption"][:400],
        "kind": rec["kind"],
        "topic_id": rec["topic_id"],
    }


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            buf = fh.read(chunk)
            if not buf:
                break
            h.update(buf)
    return h.hexdigest()


# --------------------------------------------------------------------------- #
# скачивание с догрузкой
# --------------------------------------------------------------------------- #
def resume_offset(part: Path, expect: int | None) -> int:
    """Сколько уже лежит в .part, выровненное по MIN_CHUNK.

    Больше ожидаемого = мусор -> начинаем заново (GOTCHAS X7: exit 0 != успех)."""
    if not part.exists():
        return 0
    got = part.stat().st_size
    if expect and got >= expect:
        return 0
    return (got // MIN_CHUNK) * MIN_CHUNK


class Progress:
    """Одна строка на файл, обновляется через \\r, не чаще раза в секунду."""

    def __init__(self, name: str, total: int | None, start_at: int = 0) -> None:
        self.name, self.total, self.done = name, total, start_at
        self.t0 = time.monotonic()
        self.base = start_at
        self.last = 0.0

    def add(self, n: int) -> None:
        self.done += n
        now = time.monotonic()
        if now - self.last < 1.0:
            return
        self.last = now
        spd = (self.done - self.base) / max(now - self.t0, 1e-6) / 1e6
        pct = f"{100.0 * self.done / self.total:5.1f}%" if self.total else "  ?  "
        say(f"\r    {self.name}  {pct}  {self.done / 1e6:.1f}/"
            f"{(self.total or 0) / 1e6:.1f} MB  {spd:.1f} MB/s   ", end="")

    def finish(self, note: str) -> None:
        say(f"\r    {self.name}  {note}" + " " * 24)


async def download_one(client: Any, msg: Any, rec: dict[str, Any], dest: Path,
                       progress: bool = True) -> tuple[str, str]:
    """Скачать один файл. -> (status, detail), status: ok|skip|fail.

    Целый файл (размер совпал) не перекачивается. Прерванный догружается с
    выровненного смещения. Готовый файл появляется только после проверки размера.
    """
    expect = rec.get("size")
    if dest.exists():
        have = dest.stat().st_size
        if expect and have == expect:
            return "skip", f"уже скачан ({human_bytes(have)})"
        if not expect:
            return "skip", f"уже на диске ({human_bytes(have)}), размер из Telegram неизвестен"
        say(f"    {dest.name}: на диске {human_bytes(have)} != {human_bytes(expect)}"
            " -- качаю заново")
        dest.unlink()

    part = dest.with_suffix(dest.suffix + ".part")
    off = resume_offset(part, expect)
    mode = "r+b" if off else "wb"
    media = getattr(msg, "media", None) or msg
    bar = Progress(dest.name, expect, off) if progress else None
    got = off
    try:
        with part.open(mode) as fh:
            if off:
                fh.truncate(off)
                fh.seek(off)
                say(f"    {dest.name}: догрузка с {human_bytes(off)}")
            async for chunk in client.iter_download(media, offset=off,
                                                    request_size=REQUEST_SIZE):
                fh.write(chunk)
                got += len(chunk)
                if bar:
                    bar.add(len(chunk))
    except (ConnectionError, TimeoutError, asyncio.TimeoutError) as e:
        # ConnectionError -- подкласс OSError, поэтому ловим ДО него, иначе обрыв
        # связи печатается как "диск" и владелец чинит не то.
        return "fail", f"сеть: {e.__class__.__name__}: {scrub(str(e))[:120]}"
    except OSError as e:
        return "fail", f"диск: {e}"
    except Exception as e:  # RPCError/сеть -- .part остаётся для догрузки
        wait = flood_seconds(e)
        if wait is not None:
            # FloodWait -- НЕ «ошибка файла»: качать дальше нельзя, иначе будет
            # шторм повторов. Останавливаем весь pull одним понятным отказом.
            raise flood_stop(wait, dest.name) from None
        return "fail", f"{e.__class__.__name__}: {scrub(str(e))[:180]}"

    if expect and got != expect:
        return "fail", (f"размер не сошёлся: {got} B вместо {expect} B (.part оставлен, "
                        f"запусти pull снова; если та же ошибка повторяется -- удали "
                        f"{part.name} и качай с нуля)")
    if not expect and got < 1024:
        # Страховка ТОЛЬКО когда размер из Telegram неизвестен: сверить нечем,
        # а пустой поток иначе стал бы "успехом" (GOTCHAS X7). Если размер
        # известен и совпал -- файл верный, даже если он крошечный.
        part.unlink(missing_ok=True)
        return "fail", f"слишком мало данных: {got} B, размер из Telegram неизвестен"
    part.replace(dest)
    if bar:
        bar.finish(f"OK {human_bytes(dest.stat().st_size)}")
    return "ok", ""


# --------------------------------------------------------------------------- #
# ЗАМОК: read-only клиент, пришпиленный к ОДНОЙ группе
#
# Зачем. User-сессия = весь аккаунт: Telegram не выдаёт узких прав («только эта
# группа», «только чтение»). Значит ограничение обязано жить в НАШЕМ коде и
# падать само, а не держаться на дисциплине агента. Два слоя, оба обязательны:
#
#   (a) УРОВЕНЬ МЕТОДОВ. У TelegramClient есть удобные методы, которые
#       пишут (send_message, send_file, delete_messages, edit_message,
#       forward_messages, send_read_acknowledge, pin_message, unpin_message,
#       kick_participant, edit_permissions, edit_admin, delete_dialog, log_out,
#       upload_file, takeout, ...). Разрешён ЯВНЫЙ СПИСОК методов (METHODS_*),
#       всё остальное публичное на объекте заменяется на функцию-отказ. Список
#       строится от установленного Telethon (dir(client)), а не от памяти:
#       появится в новой версии ещё один writer -- он закроется сам, потому что
#       его нет в allowlist. Факт по Telethon 1.44 (проверено inspect'ом):
#       методов send_reaction / add_chat_user у клиента НЕТ вовсе -- реакции и
#       добавление участников делаются сырыми запросами, а их режет слой (b).
#
#   (b) УРОВЕНЬ ЗАПРОСОВ. Мимо методов есть два пути: client(Request) и
#       скачивание (telethon/client/downloads.py зовёт client._call(sender, req)
#       напрямую, минуя __call__). Обе дороги сходятся в client._call -- туда и
#       ставится досмотр: allowlist типов запросов + запрет по глаголу-приставке
#       + пришпиливание peer'а.
#
# Оба слоя ставятся на САМ объект клиента (install_guard), а не только на
# обёртку ReadOnlyClient. Поэтому «достать сырой клиент» ничего не даёт: он уже
# обезврежен. Обёртка -- вторая дверь, а не единственная.
#
# ЧЕГО ЗАМОК НЕ ВИДИТ (честно). Telethon шлёт два служебных пакета прямо через
# sender.send(), мимо _call: InvokeWithLayer(InitConnection(GetConfig)) при
# connect и InvokeWithLayer(InitConnection(ImportAuthorization)) при выходе на
# соседний DC для скачивания. Это транспорт (рукопожатие и перенос авторизации),
# он не читает и не пишет сообщения; в allowlist ниже он поэтому не нужен.
# --------------------------------------------------------------------------- #

# Приставки-глаголы «этот запрос что-то меняет». Работают ПОВЕРХ allowlist:
# даже если кто-то потом впишет messages.SendMessageRequest в разрешённые,
# запрос всё равно будет отклонён. selftest проверяет, что списки не спорят.
MUTATING_PREFIXES = (
    "Send", "Delete", "Edit", "Forward", "Join", "Leave", "Invite", "Import",
    "Add", "Create", "Set", "Toggle", "Report", "Block", "Ban", "Read", "Pin",
    "Unpin", "Update", "Save", "Upload", "Clear", "Reset", "Reorder", "Install",
    "Uninstall", "Hide", "Accept", "Decline", "Discard", "Start", "Stop",
    "Finish", "Register", "Unregister", "Mark", "Rate", "Vote", "Transfer",
    "Terminate", "Sign", "Log", "Prolong", "Request",
)

# Единственное исключение из правила выше: код входа. Он «Send», но без него
# владелец не сможет войти. Живёт только в профиле login (см. REQ_LOGIN) --
# в read-профиле этих имён нет, значит там они недостижимы вдвойне.
AUTH_HANDSHAKE = frozenset({"auth.SendCodeRequest", "auth.ResendCodeRequest"})

# Обёртки, внутри которых может ехать другой запрос -- разворачиваем и
# проверяем вложенное (смузгл через InitConnection(query=SendMessage) не пройдёт).
WRAPPER_REQUESTS = frozenset({
    "InvokeWithLayerRequest", "InvokeWithoutUpdatesRequest", "InitConnectionRequest",
})

# --- allowlist запросов: ровно то, что нужно этому инструменту ------------- #
# Транспорт и бухгалтерия самого Telethon (найдено чтением его кода, не по
# памяти): connect() зовёт get_me() -> users.GetUsers(InputUserSelf), затем
# _on_login() -> updates.GetState + updates.GetDifference; скачивание с чужого
# DC зовёт auth.ExportAuthorization; downloads.py спрашивает help.GetConfig.
REQ_TRANSPORT = frozenset({
    "InvokeWithLayerRequest", "InvokeWithoutUpdatesRequest", "InitConnectionRequest",
    "help.GetConfigRequest", "help.GetCdnConfigRequest",
    "auth.ExportAuthorizationRequest",
    "updates.GetStateRequest", "updates.GetDifferenceRequest",
    "updates.GetChannelDifferenceRequest",   # peer всё равно пришпилен
    "users.GetUsersRequest",                 # get_me при connect (см. SELF_OK)
})
# Опознание группы из .env (id -> сущность, @username -> id).
REQ_RESOLVE = frozenset({
    "channels.GetChannelsRequest", "messages.GetChatsRequest",
    "contacts.ResolveUsernameRequest",
})
# Собственно работа: темы форума, история темы, файлы.
REQ_READ = frozenset({
    "messages.GetForumTopicsRequest",     # именно messages.*, см. import_telethon()
    "messages.GetHistoryRequest", "messages.GetRepliesRequest",
    "messages.GetMessagesRequest", "channels.GetMessagesRequest",
    "messages.SearchRequest",
    "upload.GetFileRequest", "upload.GetCdnFileRequest",
    "upload.ReuploadCdnFileRequest",
})
ALLOWED_READ_REQUESTS = REQ_TRANSPORT | REQ_RESOLVE | REQ_READ

# Профиль login: только рукопожатие входа. Ни одного запроса к сообщениям --
# войти можно, прочитать чужой чат нельзя даже здесь.
REQ_LOGIN = frozenset({
    "InvokeWithLayerRequest", "InvokeWithoutUpdatesRequest", "InitConnectionRequest",
    "help.GetConfigRequest", "help.GetCdnConfigRequest",
    "updates.GetStateRequest", "updates.GetDifferenceRequest",
    "users.GetUsersRequest",
    "auth.SendCodeRequest", "auth.ResendCodeRequest", "auth.SignInRequest",
    "auth.SignUpRequest", "auth.CheckPasswordRequest",
    "account.GetPasswordRequest",
})

# Запросы, которым разрешено ссылаться на «себя» (InputPeerSelf/InputUserSelf):
# только опознание собственного аккаунта. Историю «Избранного» так не прочитать:
# GetHistory(peer=InputPeerSelf) сюда не входит и будет отклонён.
SELF_OK = frozenset({"users.GetUsersRequest"})

# --- allowlist методов клиента --------------------------------------------- #
# Наша поверхность + то, что Telethon зовёт у себя внутри (проверено грепом по
# telethon/client: get_input_entity/get_entity из iter_messages и downloads,
# get_me из _connect, is_connected из циклов, download_file из download_media).
METHODS_READ = frozenset({
    "connect", "disconnect", "is_connected", "is_user_authorized",
    "get_entity", "get_input_entity", "get_me", "get_peer_id",
    "iter_messages", "iter_download", "download_file", "download_media",
    # get_messages нужен самому Telethon: при FileReferenceExpired посреди
    # длинной качки downloads.py перезапрашивает сообщение, чтобы обновить
    # file_reference. Это чтение, и peer у него всё равно пришпилен слоем (b).
    "get_messages",
})
METHODS_LOGIN = METHODS_READ | {"start", "sign_in", "sign_up", "send_code_request"}

# Что считаем «peer'ом» внутри запроса. Два уровня:
#   STRICT -- так и ТОЛЬКО так MTProto выражает ЦЕЛЬ запроса. Не опознали ->
#             считаем чужим и отказываем (fail-closed).
#   LOOSE  -- имя похоже на чат (Channel*, Chat*, User*), но это может быть и
#             не цель, а служебный объект: ChannelMessagesFilter, ChatBannedRights.
#             Опознался как peer -- проверяем; нет -- идём внутрь, а не паникуем.
STRICT_PEERS = ("InputPeer", "InputChannel", "InputUser", "Peer")
LOOSE_PEERS = ("Channel", "Chat", "User", "InputDialogPeer", "InputNotifyPeer")
SELF_PEERS = frozenset({"InputPeerSelf", "InputUserSelf"})
EMPTY_PEERS = frozenset({"InputPeerEmpty", "InputUserEmpty", "InputChannelEmpty",
                         "PeerEmpty"})


def req_name(request: Any) -> str:
    """messages.SendMessageRequest / InvokeWithLayerRequest -- имя типа запроса.

    Имя типа секретом не является, его можно печатать (в отличие от peer'а)."""
    mod = type(request).__module__.rsplit(".", 1)[-1]
    cls = type(request).__name__
    return cls if mod in ("functions", "") else f"{mod}.{cls}"


def is_mutating_name(cls_name: str) -> bool:
    return any(cls_name.startswith(p) for p in MUTATING_PREFIXES)


def _tl_children(obj: Any) -> Iterable[Any]:
    """Поля TL-объекта (списки разворачиваем). Только объекты, не int/str."""
    for value in list(getattr(obj, "__dict__", {}).values()):
        items = value if isinstance(value, (list, tuple)) else [value]
        for item in items:
            if hasattr(item, "__dict__") or hasattr(item, "CONSTRUCTOR_ID"):
                yield item


def peers_in(request: Any, depth: int = 0) -> list[Any]:
    """Все peer'ы внутри запроса -> [peer_id | 'self' | 'unknown'].

    'unknown' = похоже на peer, но опознать нельзя -> отказ (fail-closed:
    непонятная цель считается ЧУЖОЙ, а не своей)."""
    out: list[Any] = []
    if depth > 4:
        return out
    from telethon import utils as tl_utils

    # messages.GetChatsRequest везёт голые int'ы (id старых групп) -- у них нет
    # типа, поэтому единственный особый случай в этом обходе.
    if req_name(request) == "messages.GetChatsRequest":
        for cid in (getattr(request, "id", None) or []):
            if isinstance(cid, int):
                out.append(-abs(cid))
    for child in _tl_children(request):
        name = type(child).__name__
        if name in SELF_PEERS:
            out.append("self")
        elif name in EMPTY_PEERS:
            continue
        elif any(name.startswith(p) for p in STRICT_PEERS):
            try:
                out.append(int(tl_utils.get_peer_id(child)))
            except Exception:
                out.append("unknown")
        elif any(name.startswith(p) for p in LOOSE_PEERS):
            try:
                out.append(int(tl_utils.get_peer_id(child)))
            except Exception:
                out.extend(peers_in(child, depth + 1))
        else:
            out.extend(peers_in(child, depth + 1))
    return out


def refuse(reason: str, extra: str = "") -> Stop:
    """Отказ БЕЗ единого id: владелец должен видеть причину, а не значения."""
    return Stop(
        f"Отказ замка (read-only, одна группа): {reason}.\n"
        "Скрипт умеет ровно две вещи: читать группу из .env TELEGRAM_GROUP_ID и\n"
        "качать из неё файлы. Писать в Telegram и читать другие чаты он не умеет\n"
        "-- это запрещено кодом (секция «ЗАМОК» в scripts/tg_pull_telethon.py).\n"
        + (extra + "\n" if extra else ""))


class Policy:
    """Правила одного сеанса: что за профиль, какие запросы, какая группа.

    allowed_ids заполняется из .env (числовой id) или один раз из опознанной
    сущности (@username). Значения id -- секрет, наружу не печатаются."""

    def __init__(self, name: str, requests: frozenset, methods: frozenset,
                 group_ref_value: Any = None) -> None:
        self.name = name
        self.allowed_requests = requests
        self.allowed_methods = methods
        self.allowed_ids: set[int] = set()
        self.username: str | None = None
        self.blocked_methods: tuple[str, ...] = ()
        if isinstance(group_ref_value, int):
            self.allowed_ids.add(int(group_ref_value))
        elif isinstance(group_ref_value, str) and group_ref_value.strip():
            self.username = group_ref_value.strip().lstrip("@").lower()

    def pin_entity(self, entity: Any) -> None:
        """Пришпилить опознанную группу. Первый id выигрывает: если .env дал
        число, а Telegram вернул другую сущность -- это отказ, а не расширение."""
        from telethon import utils as tl_utils
        try:
            pid = int(tl_utils.get_peer_id(entity))
        except Exception:
            raise refuse("группу из .env не удалось опознать как чат/канал")
        if self.allowed_ids and pid not in self.allowed_ids:
            raise refuse("Telegram вернул не ту группу, что записана в .env")
        self.allowed_ids.add(pid)
        remember_secret(str(pid))

    def check(self, request: Any, depth: int = 0) -> None:
        """Досмотр одного запроса. Пропускает молча, иначе Stop."""
        if depth > 4:
            raise refuse("слишком глубокая вложенность запроса")
        name = req_name(request)
        if is_mutating_name(type(request).__name__) and name not in AUTH_HANDSHAKE:
            raise refuse(f"запрос {name} меняет данные в Telegram")
        if name not in self.allowed_requests:
            raise refuse(f"запрос {name} не в списке разрешённых (профиль "
                         f"'{self.name}')")
        if name == "contacts.ResolveUsernameRequest":
            asked = str(getattr(request, "username", "") or "").lstrip("@").lower()
            if not self.username or asked != self.username:
                raise refuse("попытка опознать чужое @имя")
        for peer in peers_in(request):
            if peer == "self":
                if name not in SELF_OK:
                    raise refuse(f"{name} нацелен на собственный аккаунт "
                                 "(«Избранное»/Saved Messages)")
            elif peer == "unknown":
                raise refuse(f"{name} несёт неопознанный peer")
            elif peer not in self.allowed_ids:
                raise refuse(f"{name} нацелен на ЧУЖОЙ чат (id не печатаю)")
        if name in WRAPPER_REQUESTS:
            inner = getattr(request, "query", None)
            if inner is not None:
                self.check(inner, depth + 1)


def blocked_method(name: str, policy: Policy) -> Callable[..., Any]:
    """Заглушка вместо метода: падает СРАЗУ при вызове, до всякой сети."""
    def _refuse(*_a: Any, **_kw: Any) -> Any:
        raise refuse(f"метод клиента {name}() запрещён в профиле '{policy.name}'")
    _refuse.__name__ = f"blocked_{name}"
    return _refuse


def install_guard(client: Any, policy: Policy) -> Any:
    """Обезвредить сам объект клиента (слои (a) и (b)).

    Идемпотентно для ТОГО ЖЕ профиля; попытка переставить замок на другой,
    более широкий профиль -- отказ, а не молчаливая замена."""
    prev = getattr(client, "_ro_policy", None)
    if prev is not None:
        if prev is not policy:
            raise refuse("на этом клиенте уже стоит другой профиль замка")
        return client
    blocked: list[str] = []
    for name in sorted(n for n in dir(client) if not n.startswith("_")):
        if name in policy.allowed_methods:
            continue
        on_type = getattr(type(client), name, None)
        if isinstance(on_type, property):
            continue                        # loop/disconnected/parse_mode -- не методы
        target = on_type if on_type is not None else getattr(client, name, None)
        if not callable(target):
            continue
        setattr(client, name, blocked_method(name, policy))
        blocked.append(name)
    policy.blocked_methods = tuple(blocked)

    inner_call = client._call

    async def screened_call(sender: Any, request: Any, ordered: bool = False,
                            **kw: Any) -> Any:
        batch = request if isinstance(request, (list, tuple)) else [request]
        for one in batch:
            policy.check(one)
        return await inner_call(sender, request, ordered=ordered, **kw)

    client._call = screened_call

    # Дырка, которую видно только в исходниках Telethon: при скачивании с CDN
    # _get_cdn_client() создаёт ВТОРОЙ клиент (self.__class__(...)) -- он бы
    # родился без замка. Ставим замок и на него, тем же профилем.
    inner_cdn = getattr(client, "_get_cdn_client", None)
    if inner_cdn is not None:
        async def guarded_cdn(cdn_redirect: Any) -> Any:
            return install_guard(await inner_cdn(cdn_redirect), policy)
        client._get_cdn_client = guarded_cdn

    # FloodWait должен долетать до нас ошибкой, а не тихо усыплять клиент на
    # минуту с повтором (Telethon по умолчанию спит до 60 с и повторяет).
    client.flood_sleep_threshold = 0
    client._ro_policy = policy
    return client


class ReadOnlyClient:
    """Единственная дверь наружу. Отдаёт ровно те методы, что нужны чтению.

    Сырой TelegramClient НЕ лежит атрибутом: он захвачен замыканием `_go`, так
    что ни `w.client`, ни `w._raw` не существуют. Полностью спрятать его в
    Python нельзя -- `w._go.__closure__[0].cell_contents` его достанет, и мы это
    не скрываем. Именно поэтому защита стоит НА САМОМ клиенте (install_guard):
    добытый интроспекцией объект точно так же отказывает в записи. selftest
    проверяет оба утверждения."""

    __slots__ = ("_go", "policy")

    def __init__(self, raw: Any, policy: Policy) -> None:
        install_guard(raw, policy)

        def _go(name: str, *a: Any, **kw: Any) -> Any:
            # __call__ -- это сырой invoke; он не в списке методов, потому что
            # его содержимое проверяет слой (b) (policy.check в screened_call).
            if name != "__call__" and name not in policy.allowed_methods:
                raise refuse(f"метод {name}() не входит в read-only поверхность")
            return getattr(raw, name)(*a, **kw)

        object.__setattr__(self, "_go", _go)
        object.__setattr__(self, "policy", policy)

    def __getattr__(self, name: str) -> Any:
        raise refuse(f"обёртка read-only не отдаёт {name}")

    def __call__(self, request: Any) -> Any:
        return self._go("__call__", request)

    def iter_messages(self, *a: Any, **kw: Any) -> Any:
        return self._go("iter_messages", *a, **kw)

    def iter_download(self, *a: Any, **kw: Any) -> Any:
        return self._go("iter_download", *a, **kw)

    def get_entity(self, ref: Any) -> Any:
        return self._go("get_entity", ref)

    def is_user_authorized(self) -> Any:
        return self._go("is_user_authorized")

    def disconnect(self) -> Any:
        return self._go("disconnect")


def flood_stop(seconds: Any, what: str) -> Stop:
    """FloodWait -- это СТОП, а не повод повторять (повтор продлевает лимит)."""
    sec = int(seconds or 0)
    return Stop(
        f"Telegram включил лимит частоты (FloodWait) на {sec} с -- остановился на {what}.\n"
        f"1) Подожди {sec} с (~{max(1, sec // 60)} мин). В цикл НЕ бить: повторы "
        "внутри лимита его продлевают.\n"
        "2) Потом запусти pull снова -- начатый .part догрузится с места обрыва.\n"
        "3) Если лимит ловится часто -- подними PAUSE_BETWEEN_FILES в этом файле.\n"
        "Это временное ограничение частоты, не бан: скрипт ничего не пишет и не "
        "рассылает.")


def flood_seconds(exc: BaseException) -> int | None:
    """FloodWaitError по имени класса -- без импорта telethon.errors (selftest
    гоняет тот же путь своим двойником, и это честнее, чем мок импорта)."""
    if type(exc).__name__ in ("FloodWaitError", "FloodPremiumWaitError"):
        return int(getattr(exc, "seconds", 0) or 0)
    return None


# --------------------------------------------------------------------------- #
# телеграм: клиент, темы, сообщения
# --------------------------------------------------------------------------- #
def import_telethon():
    try:
        from telethon import TelegramClient  # noqa: F401
        from telethon.tl.functions.messages import GetForumTopicsRequest  # noqa: F401
        import telethon
        return telethon
    except ImportError as e:
        raise Stop(
            "Telethon не импортируется -- user-сессия невозможна.\n"
            f"1) Проверь: PYTHONUTF8=1 python -c \"import telethon; print(telethon.__version__)\"\n"
            f"2) Причина импорта: {e.__class__.__name__}. Ставить пакеты агенту запрещено -- "
            "скажи владельцу.")


async def open_client(args: Any):
    """Подключиться существующей сессией и вернуть ЗАМКНУТЫЙ клиент.

    Наружу уходит только ReadOnlyClient: сырой TelegramClient остаётся здесь, в
    локальной переменной, и к моменту возврата уже обезврежен install_guard."""
    import_telethon()
    from telethon import TelegramClient

    api_id, api_hash = creds(args)
    sess = session_path(args)
    if not sess.exists():
        raise Stop(need_login_msg(sess))
    policy = Policy("read", ALLOWED_READ_REQUESTS, METHODS_READ, group_ref(args))
    # receive_updates=False: сервер не шлёт этой сессии поток обновлений чужих
    # чатов, а каждый запрос уезжает в InvokeWithoutUpdates. Меньше трафика --
    # и нечему случайно «прочитаться».
    client = TelegramClient(str(sess), api_id, api_hash, receive_updates=False)
    install_guard(client, policy)
    await client.connect()
    if not await client.is_user_authorized():
        await client.disconnect()
        raise Stop("Сессия есть, но не авторизована (возможно, отозвана в Telegram).\n"
                   "1) Удали файл сессии: " + rel(sess) + "\n"
                   "2) Пройди вход заново:  python scripts/tg_pull_telethon.py login")
    return ReadOnlyClient(client, policy)


def group_ref(args: Any) -> Any:
    """Ссылка на группу ТОЛЬКО из .env. Значение НИКОГДА не печатаем.

    Владелец 2026-07-26: «проект — только доступ в одну группу, ту, в которой у
    бота есть доступ». Сессия технически видит весь аккаунт (ограничение самого
    Telegram), поэтому единственная группа пришпилена ЗДЕСЬ, в коде: `--group`
    принимается лишь тогда, когда совпадает с `TELEGRAM_GROUP_ID`, иначе FAIL.
    Хочешь другую группу — меняешь .env осознанно, а не флагом на бегу.
    """
    env_raw = (load_env().get("TELEGRAM_GROUP_ID") or "").strip()
    arg_raw = (getattr(args, "group", None) or "").strip()
    if arg_raw and env_raw and arg_raw != env_raw:
        remember_secret(env_raw)
        remember_secret(arg_raw)
        raise Stop(
            "Отказ: --group не совпадает с TELEGRAM_GROUP_ID (значения не печатаю).\n"
            "Скрипт работает ТОЛЬКО с группой из .env — это защита от случайного\n"
            "чтения чужого чата под user-сессией.\n"
            "Нужна другая группа — впиши её в .env осознанно.")
    raw = arg_raw or env_raw
    if not raw:
        raise Stop(need_group_msg())
    remember_secret(raw)
    if raw.startswith("@"):
        return raw
    try:
        return int(raw)
    except ValueError:
        return raw


async def resolve_group(client: Any, args: Any):
    ref = group_ref(args)
    try:
        entity = await client.get_entity(ref)
    except Stop:
        raise                                   # отказ замка -- уже с объяснением
    except Exception as e:
        raise Stop("Не могу открыть группу по TELEGRAM_GROUP_ID (значение не печатаю): "
                   f"{e.__class__.__name__}.\n"
                   "1) Проверь, что аккаунт сессии состоит в этой супергруппе.\n"
                   "2) Или передай явно:  --group @username_группы")
    policy = getattr(client, "policy", None)
    if policy is not None:
        # Пришпилить опознанную группу: дальше любой запрос к другому peer'у
        # отклоняется на уровне _call. Для @username это единственный момент,
        # когда замок узнаёт числовой id.
        policy.pin_entity(entity)
    return entity


async def fetch_topics(client: Any, entity: Any, limit: int = 100) -> tuple[list[dict], int]:
    """Список тем форума. Точного 'сколько сообщений в теме' Telegram здесь не
    отдаёт -- честно показываем top_message (id последнего) и unread."""
    from telethon.tl.functions.messages import GetForumTopicsRequest

    res = await client(GetForumTopicsRequest(peer=entity, offset_date=None, offset_id=0,
                                            offset_topic=0, limit=limit))
    out = []
    for t in getattr(res, "topics", []) or []:
        out.append({
            "id": getattr(t, "id", None),
            "title": getattr(t, "title", None) or "(удалена/без названия)",
            "top_message": getattr(t, "top_message", None),
            "unread": getattr(t, "unread_count", None),
            "closed": bool(getattr(t, "closed", False)),
            "date": iso_utc(getattr(t, "date", None)),
        })
    return out, int(getattr(res, "count", len(out)) or len(out))


async def fetch_media(client: Any, entity: Any, topic: int | None,
                      limit: int | None) -> list[tuple[Any, dict]]:
    """Сообщения темы с файлами -> [(msg, record)], по возрастанию message_id.

    topic=0/None -> вся история чата (для не-форумных групп)."""
    kwargs: dict[str, Any] = {}
    if topic:
        kwargs["reply_to"] = int(topic)
    pairs: list[tuple[Any, dict]] = []
    async for msg in client.iter_messages(entity, limit=limit, **kwargs):
        rec = record(msg, topic if topic else None)
        if rec:
            pairs.append((msg, rec))
    pairs.sort(key=lambda p: p[1]["message_id"])   # record() гарантирует int
    return pairs


# --------------------------------------------------------------------------- #
# команды
# --------------------------------------------------------------------------- #
LOGIN_HELP = (
    "=== login: одноразовый вход владельца ===\n"
    "Что произойдёт: Telegram спросит номер телефона (в формате +998...), затем код\n"
    "из приложения, и пароль 2FA, если он включён. Код вводишь ТЫ, здесь, в консоли.\n"
    "Файл сессии = полный доступ к аккаунту: не пересылай его, не коммить, не показывай.\n"
    "Отменить в любой момент -- Ctrl+C (ничего не сохранится)."
)


async def cmd_login(args: Any) -> int:
    import_telethon()
    from telethon import TelegramClient

    api_id, api_hash = creds(args)
    sess = session_path(args)
    ok, why = gitignore_covers(sess, None)
    if not ok:
        say(f"FAIL: путь сессии {rel(sess)} НЕ закрыт .gitignore ({why}).")
        say("Сессия = доступ к аккаунту, в git ей нельзя. Что сделать (руками, сам --")
        say("правку .gitignore агент не делает, по нему могут идти другие изменения):")
        say("  1) добавь в .gitignore строку  *.session   (и  build/  если её нет)")
        say("  2) запусти login снова")
        return 3
    say(LOGIN_HELP)
    say(f"Сессия будет здесь: {rel(sess)}  (закрыто .gitignore: {why})")
    sess.parent.mkdir(parents=True, exist_ok=True)
    client = TelegramClient(str(sess), api_id, api_hash)
    # Профиль login: разрешено рукопожатие входа и get_me -- и ВСЁ. Ни одного
    # запроса к сообщениям здесь нет, поэтому даже уже авторизованной сессией
    # эта команда не может ни прочитать чат, ни что-то отправить.
    install_guard(client, Policy("login", REQ_LOGIN, METHODS_LOGIN))
    try:
        await client.connect()
        if await client.is_user_authorized():
            me = await client.get_me()
            say(f"Уже авторизован как {getattr(me, 'first_name', '') or 'user'} -- "
                "повторный вход не нужен.")
            return 0
        await client.disconnect()
        await client.start()          # спросит телефон/код/2FA в консоли
        me = await client.get_me()
        say(f"OK: вошёл как {getattr(me, 'first_name', '') or 'user'}. Сессия: {rel(sess)}")
        say("Дальше:  PYTHONUTF8=1 python scripts/tg_pull_telethon.py topics")
        return 0
    except KeyboardInterrupt:
        say("\nОтменено владельцем -- вход не выполнен.")
        return 1
    except Stop:
        raise                         # отказ замка печатаем целиком, а не в 200 знаков
    except Exception as e:
        say(f"FAIL login: {e.__class__.__name__}: {scrub(str(e))[:200]}")
        return 1
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass


async def cmd_topics(args: Any) -> int:
    client = await open_client(args)
    try:
        entity = await resolve_group(client, args)
        is_forum = bool(getattr(entity, "forum", False))
        say("=== tg_pull_telethon topics ===")
        say(f"группа: \"{getattr(entity, 'title', '?')}\" (id из .env TELEGRAM_GROUP_ID, "
            f"не печатаю) | форум: {'да' if is_forum else 'НЕТ'}")
        if not is_forum:
            say("Это не форум -- тем нет. Читай всю историю:  list --topic 0")
            return 0
        topics, count = await fetch_topics(client, entity, args.limit or 100)
        for t in topics:
            flag = " [closed]" if t["closed"] else ""
            say(f"  id={str(t['id']):<6} {str(t['title'])[:44]:<44} "
                f"last_msg={t['top_message']} unread={t['unread']}{flag}")
        say(f"TOTAL: тем {len(topics)} (Telegram сообщает count={count})")
        say("Точного числа сообщений в теме Telegram тут не даёт -- last_msg это id "
            "последнего сообщения, не счётчик.")
        say("Дальше:  list --topic <id>")
        return 0
    finally:
        await client.disconnect()


def print_list(pairs: list[tuple[Any, dict]], topic: int | None, title: str) -> None:
    say("=== tg_pull_telethon list ===")
    say(f"группа: \"{title}\" | тема: {topic if topic else 'вся история'} | "
        f"файлов: {len(pairs)}")
    for _, r in pairs:
        # str() перед выравниванием: format(None, '<7') падает TypeError
        say(f"  msg={str(r['message_id']):<7} {short_date(r['date']):<18} "
            f"{hms(r['duration_s']):>7} {size_col(r['size']):>10}  "
            f"{(r['mime'] or '-'):<18} -> {r['file']}"
            f"{'' if r['videoish'] else '  [не видео]'}")
        if r["caption"]:
            say(f"        caption: {r['caption'][:140]}")
        if r["file_name"]:
            say(f"        original: {r['file_name'][:80]}")
    t = totals(r for _, r in pairs)
    # G1 (CLIENT-INTAKE-PIPELINE §1) считает инвентарь в МБ, минутах и ГБ
    gb = f" | {t['bytes'] / 1e9:.2f} ГБ" if t["bytes"] >= 1e9 else ""
    say(f"TOTAL: {t['count']} файлов | {t['mb']} MB{gb} | {t['minutes']} мин "
        f"(длительность -- только там, где Telegram её знает)")


async def cmd_list(args: Any) -> int:
    client = await open_client(args)
    try:
        entity = await resolve_group(client, args)
        topic = int(args.topic or 0)
        pairs = await fetch_media(client, entity, topic, args.limit)
        print_list(pairs, topic, str(getattr(entity, "title", "?")))
        if not pairs:
            say("Пусто. Проверь id темы через `topics`; учти, что limit по умолчанию "
                "не ограничен, но у скрытых/закрытых тем доступ может быть закрыт.")
        return 0
    finally:
        await client.disconnect()


def parse_ids(raw: str | None) -> set[int] | None:
    if not raw:
        return None
    out: set[int] = set()
    for piece in str(raw).replace(";", ",").split(","):
        piece = piece.strip()
        if not piece:
            continue
        if not piece.lstrip("-").isdigit():
            raise Stop(f"--ids: '{piece}' не число. Формат: --ids 101,102,103")
        out.add(int(piece))
    if not out:
        raise Stop("--ids пуст. Формат: --ids 101,102,103")
    return out


def check_client(slug: str | None) -> str:
    s = (slug or "").strip().lower()
    if not CLIENT_RE.match(s):
        raise Stop(f"--client '{slug}': нужен короткий латинский слаг (a-z, 0-9, дефис), "
                   "например 'eldor-ak' (CLIENT-CLIPS-SPEC п.1).")
    return s


async def pull_pairs(client: Any, pairs: list[tuple[Any, dict]], slug: str,
                     topic: int | None, ids: set[int] | None, max_mb: float | None,
                     include_docs: bool, progress: bool = True,
                     pause: float = PAUSE_BETWEEN_FILES) -> dict[str, int]:
    """Общее тело pull -- отдельно от CLI, чтобы гонять фейковым клиентом.

    Строго последовательно: один файл за другим, никакой параллельной качки, и
    пауза `pause` секунд между файлами (мягче к лимитам Telegram)."""
    dest_dir = raw_dir(slug)
    dest_dir.mkdir(parents=True, exist_ok=True)
    mpath = manifest_path(slug)
    man = load_manifest(mpath)
    entries: dict[str, Any] = dict(man.get("files", {}))
    stat = {"ok": 0, "skip": 0, "fail": 0, "filtered": 0, "bytes": 0}
    touched_network = False          # «skip» сети не касается -- за него не ждём

    for msg, rec in pairs:
        name = rec["file"]
        if ids is not None and rec["message_id"] not in ids:
            stat["filtered"] += 1
            continue
        if not rec["videoish"] and not include_docs:
            say(f"  SKIP {name}  не видео ({rec['mime'] or 'mime неизвестен'}); "
                "нужен -- добавь --include-docs")
            stat["filtered"] += 1
            continue
        if max_mb and rec["size"] and rec["size"] > max_mb * 1e6:
            say(f"  SKIP {name}  {size_col(rec['size'])} > --max-mb {max_mb}")
            stat["filtered"] += 1
            continue
        dest = dest_dir / name
        if touched_network:
            await asyncio.sleep(pause)       # пауза только МЕЖДУ качками
        say(f"  GET  {name}  {size_col(rec['size'])} {hms(rec['duration_s'])} "
            f"{short_date(rec['date'])}")
        status, detail = await download_one(client, msg, rec, dest, progress=progress)
        touched_network = status != "skip"
        if status == "fail":
            say(f"  FAIL {name}  {detail}")
            stat["fail"] += 1
            continue
        if status == "skip":
            say(f"  SKIP {name}  {detail}")
            stat["skip"] += 1
            old = entries.get(str(rec["message_id"]))
            if old and old.get("sha256") and old.get("size") == dest.stat().st_size:
                continue                      # манифест уже совпадает с диском
        else:
            stat["ok"] += 1
            stat["bytes"] += dest.stat().st_size
        entries[str(rec["message_id"])] = manifest_entry(rec, dest, sha256_file(dest))
        save_manifest(mpath, slug, topic, entries)   # после каждого файла: обрыв не теряет учёт

    save_manifest(mpath, slug, topic, entries)
    return stat


async def cmd_pull(args: Any) -> int:
    slug = check_client(args.client)
    ids = parse_ids(args.ids)
    client = await open_client(args)
    try:
        entity = await resolve_group(client, args)
        topic = int(args.topic or 0)
        pairs = await fetch_media(client, entity, topic, args.limit)
        say("=== tg_pull_telethon pull ===")
        say(f"группа: \"{getattr(entity, 'title', '?')}\" | тема: {topic or 'вся история'} | "
            f"файлов в теме: {len(pairs)} -> {rel(raw_dir(slug))}")
        say(f"режим: только чтение, качаю по одному файлу, пауза "
            f"{PAUSE_BETWEEN_FILES:g} с между файлами (мягко к лимитам Telegram)")
        if not pairs:
            say("Нечего качать: в теме нет файлов (или тема указана неверно -- см. `topics`).")
            return 1
        stat = await pull_pairs(client, pairs, slug, topic, ids, args.max_mb,
                                args.include_docs)
    finally:
        await client.disconnect()
    say(f"=== скачано={stat['ok']} ({stat['bytes'] / 1e6:.1f} MB) пропущено={stat['skip']} "
        f"отфильтровано={stat['filtered']} ошибок={stat['fail']} ===")
    say(f"Манифест: {rel(manifest_path(slug))}")
    if stat["fail"]:
        say("Ошибки: незавершённые .part оставлены -- повторный pull догрузит с места обрыва.")
    if stat["ok"]:
        say("Дальше: глазами проверить клипы (кадр/звук), затем filler-cut и сборка.")
    return 1 if stat["fail"] else 0


# --------------------------------------------------------------------------- #
# selftest (без сети: фейковый клиент)
# --------------------------------------------------------------------------- #
_T = {"pass": 0, "fail": 0}


def _check(name: str, cond: bool, detail: str = "") -> None:
    if cond:
        _T["pass"] += 1
        say(f"  PASS  {name}" + (f"  ({detail})" if detail else ""))
    else:
        _T["fail"] += 1
        say(f"  FAIL  {name}: {detail}")


class _FakeFile:
    def __init__(self, name="", mime="", size=None, duration=None, ext=""):
        self.name, self.mime_type, self.size = name, mime, size
        self.duration, self.ext = duration, ext


class _FakeMsg:
    """Утиный двойник telethon.tl.custom.Message (только нужные поля)."""

    def __init__(self, mid, date, file, caption="", kind="video"):
        self.id, self.date, self.file, self.message = mid, date, file, caption
        self.media = f"media-{mid}"
        self.video = object() if kind == "video" else None
        self.video_note = object() if kind == "video_note" else None
        self.gif = object() if kind == "gif" else None
        self.document = object() if kind in ("document", "video", "gif") else None


class _FakeClient:
    """Фейк transport-слоя: iter_messages/iter_download. Сети нет."""

    def __init__(self, msgs, payloads, fail_after=None):
        self.msgs, self.payloads = msgs, payloads
        self.fail_after = fail_after
        self.download_calls: list[tuple[str, int]] = []

    def iter_messages(self, entity, limit=None, **kw):
        data = list(self.msgs)[: limit or len(self.msgs)]

        async def gen():
            for m in data:
                yield m
        return gen()

    def iter_download(self, media, offset=0, request_size=REQUEST_SIZE):
        self.download_calls.append((str(media), offset))
        blob = self.payloads[str(media)][offset:]
        cap = self.fail_after

        async def gen():
            sent = 0
            for i in range(0, len(blob), 7):
                if cap is not None and sent >= cap:
                    raise ConnectionResetError("fake network drop")
                yield blob[i:i + 7]
                sent += 7
        return gen()

    async def disconnect(self):
        return None


class _StubClient:
    """Двойник TelegramClient БЕЗ сети и БЕЗ сессии.

    Публичные имена методов берём у установленного Telethon (dir по классу), а
    не по памяти: значит замок проверяется против реальной поверхности 1.44."""

    def __init__(self, names: Iterable[str]) -> None:
        self.sent: list[str] = []
        self.flood_sleep_threshold = 60
        for n in names:
            setattr(self, n, self._noop(n))

    @staticmethod
    def _noop(name: str) -> Callable[..., Any]:
        def f(*_a: Any, **_kw: Any) -> str:
            return f"called:{name}"
        f.__name__ = name
        return f

    async def _call(self, sender: Any, request: Any, ordered: bool = False,
                    **kw: Any) -> str:
        self.sent.append(req_name(request))
        return "ok"

    async def __call__(self, request: Any, ordered: bool = False) -> str:
        # как у Telethon: __call__ ходит через _call, поэтому досмотр один
        return await self._call(None, request, ordered=ordered)


class _FakeFlood(Exception):
    """Двойник telethon.errors.FloodWaitError (ловим по имени класса)."""
    __name__ = "FloodWaitError"

    def __init__(self, seconds: int) -> None:
        super().__init__(f"A wait of {seconds} seconds is required")
        self.seconds = seconds


_FakeFlood.__name__ = "FloodWaitError"


class _FloodClient(_FakeClient):
    """Клиент, который на первом же чанке отдаёт FloodWait."""

    def iter_download(self, media: Any, offset: int = 0,
                      request_size: int = REQUEST_SIZE) -> Any:
        self.download_calls.append((str(media), offset))

        async def gen():
            raise _FakeFlood(1800)
            yield b""            # pragma: no cover -- делает функцию генератором
        return gen()


def _public_client_names() -> list[str]:
    """Публичные методы установленного TelegramClient (без свойств)."""
    from telethon import TelegramClient
    out = []
    for n in dir(TelegramClient):
        if n.startswith("_"):
            continue
        if isinstance(getattr(TelegramClient, n, None), property):
            continue
        if callable(getattr(TelegramClient, n, None)):
            out.append(n)
    return sorted(out)


def selftest_guard() -> None:
    """ЗАМОК: доказать офлайн, что запись и чужие чаты недостижимы."""
    from telethon.tl import functions as F, types as T

    say("--- замок: read-only + одна группа (сети нет, сессии нет) ---")
    names = _public_client_names()
    pin_id = -1001234567890                      # выдуманный id ДЛЯ ТЕСТА
    pinned = T.InputPeerChannel(channel_id=1234567890, access_hash=0)
    pinned_ch = T.InputChannel(channel_id=1234567890, access_hash=0)
    foreign_raw = 999888777
    foreign = T.InputPeerChannel(channel_id=foreign_raw, access_hash=0)

    def fresh(profile: str = "read"):
        pol = (Policy("read", ALLOWED_READ_REQUESTS, METHODS_READ, pin_id)
               if profile == "read" else Policy("login", REQ_LOGIN, METHODS_LOGIN))
        return install_guard(_StubClient(names), pol), pol

    stub, pol = fresh()

    # --- 1. слой (a): методы записи падают сразу ---------------------------- #
    must_block = ["send_message", "send_file", "delete_messages", "edit_message",
                  "forward_messages", "send_read_acknowledge", "pin_message",
                  "unpin_message", "kick_participant", "edit_permissions",
                  "edit_admin", "delete_dialog", "log_out", "upload_file",
                  "takeout", "end_takeout", "set_receive_updates", "catch_up",
                  "edit_2fa", "edit_folder", "start", "sign_in", "sign_up",
                  "send_code_request", "qr_login", "get_dialogs", "iter_dialogs",
                  "get_participants", "get_admin_log", "get_drafts",
                  "download_profile_photo", "action", "conversation",
                  "inline_query", "get_stats", "get_permissions"]
    alive = []
    for m in must_block:
        if not hasattr(_StubClient(names), m):
            alive.append(f"{m}:НЕТ В 1.44")
            continue
        try:
            getattr(stub, m)()
            alive.append(f"{m}:НЕ ОТКАЗАЛ")
        except Stop:
            pass
        except TypeError:
            alive.append(f"{m}:TypeError (значит не заглушка)")
    _check("guard_write_methods_raise", not alive,
           f"{len(must_block)} методов; проблемы: {alive}")

    # Telethon 1.44 НЕ имеет client.send_reaction / client.add_chat_user --
    # проверено inspect'ом, а не памятью. Их сырые запросы режет слой (b).
    _check("guard_no_send_reaction_method_in_144",
           not hasattr(_StubClient(names), "send_reaction")
           and not hasattr(_StubClient(names), "add_chat_user")
           and hasattr(F.messages, "SendReactionRequest"),
           "методов нет, сырой SendReactionRequest существует и режется ниже")

    # --- 2. ни один публичный метод не остался незакрытым ------------------- #
    leftovers = sorted(set(names) - set(METHODS_READ) - set(pol.blocked_methods))
    _check("guard_no_public_method_survives", not leftovers,
           f"разрешено {len(METHODS_READ)}, закрыто {len(pol.blocked_methods)}, "
           f"вне списков: {leftovers}")
    _check("guard_allowed_methods_are_reads",
           not [m for m in METHODS_READ if is_mutating_name(m.title().replace("_", ""))],
           ", ".join(sorted(METHODS_READ)))

    # --- 3. слой (b): сырые запросы записи --------------------------------- #
    writes = [
        F.messages.SendMessageRequest(peer=pinned, message="x"),
        F.messages.ReadHistoryRequest(peer=pinned, max_id=0),
        F.channels.ReadHistoryRequest(channel=pinned_ch, max_id=0),
        F.channels.DeleteMessagesRequest(channel=pinned_ch, id=[1]),
        F.messages.DeleteMessagesRequest(id=[1]),
        F.messages.EditMessageRequest(peer=pinned, id=1, message="x"),
        F.messages.ForwardMessagesRequest(from_peer=pinned, id=[1], to_peer=pinned),
        F.messages.SendReactionRequest(peer=pinned, msg_id=1),
        F.messages.UpdatePinnedMessageRequest(peer=pinned, id=1),
        F.channels.JoinChannelRequest(channel=pinned_ch),
        F.channels.LeaveChannelRequest(channel=pinned_ch),
        F.messages.SendMediaRequest(peer=pinned, media=T.InputMediaEmpty(), message=""),
        F.auth.LogOutRequest(),
    ]
    bad = []
    for r in writes:
        try:
            asyncio.run(stub._call(None, r))
            bad.append(req_name(r))
        except Stop:
            pass
    _check("guard_raw_write_requests_refused", not bad,
           f"{len(writes)} запросов записи отклонены" if not bad else f"прошли: {bad}")

    # --- 4. чужой чат и «Избранное» ---------------------------------------- #
    def refused(request: Any, client: Any = None) -> tuple[bool, str]:
        try:
            asyncio.run((client or stub)._call(None, request))
            return False, ""
        except Stop as e:
            return True, e.text

    okf, text = refused(F.messages.GetHistoryRequest(
        peer=foreign, offset_id=0, offset_date=None, add_offset=0, limit=1,
        max_id=0, min_id=0, hash=0))
    _check("guard_foreign_peer_refused", okf, "чужая группа отклонена")
    _check("guard_refusal_prints_no_id",
           okf and str(foreign_raw) not in text and str(abs(pin_id)) not in text
           and "1234567890" not in text,
           "в тексте отказа нет ни одного id")

    okself, _ = refused(F.messages.GetHistoryRequest(
        peer=T.InputPeerSelf(), offset_id=0, offset_date=None, add_offset=0,
        limit=1, max_id=0, min_id=0, hash=0))
    _check("guard_saved_messages_refused", okself,
           "история собственного аккаунта («Избранное») недоступна")
    okuser, _ = refused(F.messages.GetHistoryRequest(
        peer=T.InputPeerUser(user_id=555444333, access_hash=0), offset_id=0,
        offset_date=None, add_offset=0, limit=1, max_id=0, min_id=0, hash=0))
    _check("guard_private_chat_refused", okuser, "личный чат с другим человеком")
    okres, _ = refused(F.contacts.ResolveUsernameRequest(username="someone_else"))
    _check("guard_foreign_username_refused", okres,
           "опознание чужого @имени (в .env числовой id -- значит вообще нельзя)")
    # get_messages разрешён (его зовёт сам Telethon при протухшем file_reference),
    # но прочитать им ЧУЖОЙ чат нельзя: peer режется слоем (b).
    okgm, _ = refused(F.channels.GetMessagesRequest(
        channel=T.InputChannel(channel_id=foreign_raw, access_hash=0),
        id=[T.InputMessageID(1)]))
    _check("guard_get_messages_is_peer_pinned", okgm,
           "разрешённое чтение сообщений всё равно только в своей группе")

    # --- 5. разрешённое чтение проходит ------------------------------------ #
    reads = [
        F.messages.GetForumTopicsRequest(peer=pinned, offset_date=None, offset_id=0,
                                         offset_topic=0, limit=10),
        F.messages.GetHistoryRequest(peer=pinned, offset_id=0, offset_date=None,
                                     add_offset=0, limit=5, max_id=0, min_id=0, hash=0),
        F.messages.GetRepliesRequest(peer=pinned, msg_id=78, offset_id=0,
                                     offset_date=None, add_offset=0, limit=5,
                                     max_id=0, min_id=0, hash=0),
        F.channels.GetChannelsRequest(id=[pinned_ch]),
        F.channels.GetMessagesRequest(channel=pinned_ch, id=[T.InputMessageID(78)]),
        F.upload.GetFileRequest(location=T.InputDocumentFileLocation(
            id=1, access_hash=2, file_reference=b"", thumb_size=""), offset=0, limit=4096),
        F.help.GetConfigRequest(),
        F.updates.GetStateRequest(),
        F.users.GetUsersRequest(id=[T.InputUserSelf()]),
        # служебный объект ChannelMessagesFilter* не должен читаться как «peer»
        F.updates.GetChannelDifferenceRequest(
            channel=pinned_ch, filter=T.ChannelMessagesFilterEmpty(), pts=1, limit=10),
    ]
    problems = []
    for r in reads:
        try:
            asyncio.run(stub._call(None, r))
        except Stop as e:
            problems.append(f"{req_name(r)}: {e.text.splitlines()[0]}")
    _check("guard_allowed_reads_pass", not problems,
           f"{len(reads)} чтений прошли" if not problems else str(problems))

    # --- 6. смузгл внутри обёрток ------------------------------------------ #
    def wrapped(inner: Any) -> Any:
        return F.InvokeWithLayerRequest(1, F.InitConnectionRequest(
            api_id=1, device_model="x", system_version="x", app_version="x",
            system_lang_code="en", lang_pack="", lang_code="en", query=inner))

    smug, _ = refused(wrapped(F.messages.SendMessageRequest(peer=pinned, message="x")))
    _check("guard_wrapper_smuggling_refused", smug,
           "SendMessage внутри InitConnection тоже отклонён")
    try:
        asyncio.run(stub._call(None, wrapped(F.help.GetConfigRequest())))
        _check("guard_transport_handshake_passes", True, "InvokeWithLayer(GetConfig)")
    except Stop as e:
        _check("guard_transport_handshake_passes", False, e.text.splitlines()[0])

    # --- 7. списки не спорят друг с другом --------------------------------- #
    contradictions = sorted(n for n in ALLOWED_READ_REQUESTS
                            if is_mutating_name(n.rsplit(".", 1)[-1]))
    _check("guard_allowlist_free_of_writers", not contradictions,
           f"{len(ALLOWED_READ_REQUESTS)} разрешённых запросов; спорные: {contradictions}")
    _check("guard_login_profile_cannot_read_chats",
           not [n for n in REQ_LOGIN if n.startswith(("messages.", "channels.",
                                                      "upload.", "contacts."))],
           "в профиле login нет ни одного запроса к сообщениям")
    _check("guard_auth_handshake_only_in_login",
           AUTH_HANDSHAKE.isdisjoint(ALLOWED_READ_REQUESTS)
           and AUTH_HANDSHAKE <= REQ_LOGIN,
           "исключение для кода входа живёт только в профиле login")
    _check("guard_req_name_matches_telethon",
           req_name(F.messages.SendMessageRequest(peer=pinned, message="x"))
           == "messages.SendMessageRequest"
           and req_name(F.InvokeWithLayerRequest(1, F.help.GetConfigRequest()))
           == "InvokeWithLayerRequest",
           "ключи allowlist совпадают с реальными именами типов")

    # --- 8. профиль login: войти можно, читать/писать нельзя ---------------- #
    lstub, _lpol = fresh("login")
    login_bad = []
    for r in (F.messages.GetHistoryRequest(peer=pinned, offset_id=0, offset_date=None,
                                           add_offset=0, limit=1, max_id=0, min_id=0,
                                           hash=0),
              F.messages.SendMessageRequest(peer=pinned, message="x")):
        try:
            asyncio.run(lstub._call(None, r))
            login_bad.append(req_name(r))
        except Stop:
            pass
    try:
        asyncio.run(lstub._call(None, F.auth.SendCodeRequest(
            phone_number="+000", api_id=1, api_hash="x",
            settings=T.CodeSettings())))
        code_ok = True
    except Stop:
        code_ok = False
    _check("guard_login_profile_is_narrow", not login_bad and code_ok,
           f"чтение/запись закрыты ({login_bad or 'ok'}), код входа проходит: {code_ok}")

    # --- 9. обёртка: сырой клиент не достать «просто так» ------------------- #
    stub2, pol2 = fresh()
    w = ReadOnlyClient(stub2, pol2)
    try:
        w.send_message("x", "y")
        wrote = True
    except Stop:
        wrote = False
    exposed = []
    for attr in ("client", "_client", "raw", "_raw", "session", "conn", "_conn"):
        try:
            if getattr(w, attr, None) is stub2:
                exposed.append(attr)
        except Stop:
            pass
    _check("guard_wrapper_hides_raw_client", not wrote and not exposed,
           f"send_message отказал; атрибутов с сырым клиентом: {exposed or 'нет'}")

    # Честно: замыкание вскрывается интроспекцией -- и это не дыра, потому что
    # сам клиент уже обезврежен. Проверяем ОБА утверждения.
    cells = [c.cell_contents for c in (w._go.__closure__ or ())]
    grabbed = next((c for c in cells if c is stub2), None)
    try:
        grabbed.send_message("x", "y")
        raw_writes = True
    except Stop:
        raw_writes = False
    _check("guard_grabbed_raw_client_still_refuses",
           grabbed is not None and not raw_writes,
           "сырой клиент достаётся через __closure__, но пишет всё равно не может")
    try:
        install_guard(stub2, Policy("wide", frozenset({"anything"}), frozenset(names)))
        _check("guard_cannot_be_reinstalled_wider", False, "второй профиль принят")
    except Stop:
        _check("guard_cannot_be_reinstalled_wider", True,
               "замок нельзя переставить на более широкий профиль поверх старого")

    _check("guard_wrapper_surface_is_five_methods",
           sorted(n for n in dir(ReadOnlyClient) if not n.startswith("_"))
           == ["disconnect", "get_entity", "is_user_authorized", "iter_download",
               "iter_messages", "policy"],
           str(sorted(n for n in dir(ReadOnlyClient) if not n.startswith("_"))))

    # --- 10. чтение не помечает прочитанным -------------------------------- #
    import inspect as _inspect
    from telethon.client.messages import MessageMethods
    sig = set(_inspect.signature(MessageMethods.iter_messages).parameters)
    src_ack = _inspect.getsource(MessageMethods.send_read_acknowledge)
    src_iter = _inspect.getsource(MessageMethods._iter_messages) \
        if hasattr(MessageMethods, "_iter_messages") else ""
    _check("guard_iter_messages_has_no_read_flag",
           not (sig & {"mark_read", "read", "acknowledge", "clear_mentions"})
           and "ReadHistoryRequest" in src_ack and "ReadHistoryRequest" not in src_iter,
           f"параметры iter_messages: {sorted(sig - {'self'})}")

    # --- 11. лимиты частоты: стоп, а не шторм повторов ---------------------- #
    _check("guard_flood_threshold_zero", stub.flood_sleep_threshold == 0,
           "Telethon не будет тихо спать и повторять -- FloodWait долетит до нас")
    d0 = datetime(2026, 7, 25, 10, 33, 12, tzinfo=timezone.utc)
    global INBOX
    real_inbox = INBOX
    try:
        with tempfile.TemporaryDirectory() as td:
            INBOX = Path(td) / "flood"
            mf = _FakeMsg(501, d0, _FakeFile("f.mp4", "video/mp4", 4096, 2.0))
            fl = _FloodClient([mf], {"media-501": b"x" * 4096})
            try:
                asyncio.run(pull_pairs(fl, [(mf, record(mf, 7))], "flood-client", 7,
                                       None, None, include_docs=False, progress=False,
                                       pause=0))
                _check("guard_floodwait_stops_pull", False, "Stop не поднят")
            except Stop as e:
                _check("guard_floodwait_stops_pull",
                       "FloodWait" in e.text and len(fl.download_calls) == 1
                       and "1800" in e.text,
                       f"один вызов, без повторов; exit={e.code}")

            # пауза между файлами реально ждёт
            INBOX = Path(td) / "paced"
            m1 = _FakeMsg(601, d0, _FakeFile("a.mp4", "video/mp4", 64, 1.0))
            m2 = _FakeMsg(602, d0, _FakeFile("b.mp4", "video/mp4", 64, 1.0))
            pc = _FakeClient([m1, m2], {"media-601": b"a" * 64, "media-602": b"b" * 64})
            t0 = time.monotonic()
            asyncio.run(pull_pairs(pc, [(m, record(m, 7)) for m in (m1, m2)],
                                   "paced-client", 7, None, None, include_docs=False,
                                   progress=False, pause=0.25))
            spent = time.monotonic() - t0
            import inspect as _i
            default_pause = _i.signature(pull_pairs).parameters["pause"].default
            # повторный прогон: всё уже на диске -- сети не касаемся, значит и
            # ждать нечего (иначе повтор на 30 файлов стоил бы минуту впустую)
            t1 = time.monotonic()
            asyncio.run(pull_pairs(pc, [(m, record(m, 7)) for m in (m1, m2)],
                                   "paced-client", 7, None, None, include_docs=False,
                                   progress=False, pause=5))
            again = time.monotonic() - t1
            _check("guard_sequential_pause_between_files",
                   spent >= 0.25 and again < 1.0 and default_pause == PAUSE_BETWEEN_FILES
                   and PAUSE_BETWEEN_FILES >= 1.0,
                   f"2 файла заняли {spent:.2f} с при паузе 0.25; повтор без качки "
                   f"{again:.2f} с при паузе 5; боевая пауза {PAUSE_BETWEEN_FILES:g} с")
    finally:
        INBOX = real_inbox

    # --- 12. пришпиливание группы ------------------------------------------ #
    pol3 = Policy("read", ALLOWED_READ_REQUESTS, METHODS_READ, pin_id)
    try:
        pol3.pin_entity(T.PeerChannel(channel_id=777666555))
        _check("guard_pin_entity_rejects_other_group", False, "чужая сущность принята")
    except Stop:
        _check("guard_pin_entity_rejects_other_group", True,
               "Telegram вернул не ту группу -> отказ, а не расширение доступа")
    pol4 = Policy("read", ALLOWED_READ_REQUESTS, METHODS_READ, "@work_group")
    _check("guard_username_pin_before_resolve",
           pol4.allowed_ids == set() and pol4.username == "work_group")
    try:
        asyncio.run(install_guard(_StubClient(names), pol4)._call(
            None, F.contacts.ResolveUsernameRequest(username="@work_group")))
        u_ok = True
    except Stop:
        u_ok = False
    pol4.pin_entity(T.PeerChannel(channel_id=1234567890))
    _check("guard_username_profile", u_ok and pol4.allowed_ids == {pin_id},
           "своё @имя опознаётся, id пришпиливается один раз")

    # --- 13. то же самое на НАСТОЯЩЕМ TelegramClient (офлайн, без сессии) --- #
    from telethon import TelegramClient
    from telethon.sessions import MemorySession
    real = TelegramClient(MemorySession(), 1, "0" * 32, receive_updates=False)
    install_guard(real, Policy("read", ALLOWED_READ_REQUESTS, METHODS_READ, pin_id))
    real_bad = []
    for m in ("send_message", "send_file", "delete_messages", "forward_messages",
              "send_read_acknowledge", "edit_message", "pin_message"):
        try:
            getattr(real, m)()
            real_bad.append(m)
        except Stop:
            pass
    try:
        asyncio.run(real._call(None, F.messages.SendMessageRequest(peer=pinned,
                                                                  message="x")))
        real_bad.append("_call:SendMessage")
    except Stop:
        pass
    _check("guard_works_on_real_telegramclient", not real_bad,
           f"объект TelegramClient обезврежен (проблемы: {real_bad or 'нет'}), "
           f"flood_sleep_threshold={real.flood_sleep_threshold}")
    _check("guard_cdn_client_also_locked",
           getattr(real._get_cdn_client, "__name__", "") == "guarded_cdn",
           "второй клиент для CDN-качки рождается уже с замком")

    # --- 14. замок не сломал саму работу: темы + список + качка сквозь него -- #
    class _TopicsStub(_FakeClient):
        async def _call(self, sender, request, ordered=False, **kw):
            return _Topics()

        async def __call__(self, request, ordered=False):
            return await self._call(None, request)

    class _Topics:
        topics = [type("T", (), {"id": 78, "title": "Эльдор АК", "top_message": 900,
                                 "unread_count": 0, "closed": False, "date": None})()]
        count = 1

    entity = T.PeerChannel(channel_id=1234567890)          # «наша» группа
    payload = b"V" * 512
    msg = _FakeMsg(701, d0, _FakeFile("clip.mp4", "video/mp4", len(payload), 6.0))
    stub3 = _TopicsStub([msg], {"media-701": payload})
    pol5 = Policy("read", ALLOWED_READ_REQUESTS, METHODS_READ, pin_id)
    w2 = ReadOnlyClient(stub3, pol5)
    try:
        with tempfile.TemporaryDirectory() as td:
            INBOX = Path(td) / "clients"
            tl, cnt = asyncio.run(fetch_topics(w2, entity, 100))
            pairs = asyncio.run(fetch_media(w2, entity, 78, None))
            st = asyncio.run(pull_pairs(w2, pairs, "guarded-client", 78, None, None,
                                        include_docs=False, progress=False, pause=0))
            got = (INBOX / "guarded-client" / "raw" / "tg-701.mp4")
            _check("guard_read_path_still_works",
                   tl and tl[0]["id"] == 78 and cnt == 1 and len(pairs) == 1
                   and st["ok"] == 1 and got.read_bytes() == payload,
                   "topics + list + pull проходят СКВОЗЬ обёртку без исключений")
    finally:
        INBOX = real_inbox


def selftest() -> int:
    say("=== tg_pull_telethon --selftest (сети нет, Telegram не трогаем) ===")
    say("Строки вида 'FAIL tg-201.mp4 сеть: ...' ниже -- ЗАПЛАНИРОВАННЫЕ имитации "
        "обрыва.\nИтог теста -- только в PASS=/FAIL= в самом конце.")

    # 0. Telethon реально доступен (требование: пакет уже стоит)
    try:
        import telethon
        from telethon.tl.functions.messages import GetForumTopicsRequest  # noqa: F401
        _check("telethon_import", True, f"v{telethon.__version__}, forum API найден")
    except ImportError as e:
        _check("telethon_import", False, str(e))

    # 1. имена файлов детерминированы и не зависят от caption
    _check("name_from_mime_mov", dest_name(101, pick_ext("IMG_0421.MOV", "video/quicktime"))
           == "tg-101.mov")
    _check("name_no_filename_video", dest_name(102, pick_ext("", "video/mp4")) == "tg-102.mp4")
    _check("name_unknown_video_mime", dest_name(103, pick_ext("", "video/x-weird"))
           == "tg-103.mp4", pick_ext("", "video/x-weird"))
    _check("name_pdf_doc", dest_name(104, pick_ext("brand.pdf", "application/pdf"))
           == "tg-104.pdf")
    _check("name_junk_ext_falls_back",
           dest_name(105, pick_ext("clip.<script>", "")) == "tg-105.bin",
           pick_ext("clip.<script>", ""))
    _check("name_ignores_caption",
           dest_name(106, pick_ext("", "video/mp4")) == "tg-106.mp4",
           "caption не участвует в имени вообще")

    # 2. запись из сообщения: дата ТЕЛЕГРАМА, длительность, mime, kind
    d = datetime(2026, 7, 25, 10, 33, 12, tzinfo=timezone.utc)
    m1 = _FakeMsg(101, d, _FakeFile("IMG_0421.MOV", "video/quicktime", 91_234_567, 41.2),
                  caption="Эльдор АК, дубль 2")
    r1 = record(m1, topic=7)
    _check("record_date_from_telegram", r1["date"] == "2026-07-25T10:33:12Z", str(r1["date"]))
    _check("record_fields", (r1["message_id"] == 101 and r1["size"] == 91_234_567
                             and r1["duration_s"] == 41.2 and r1["kind"] == "video"
                             and r1["videoish"] and r1["topic_id"] == 7
                             and r1["file"] == "tg-101.mov"), json.dumps(r1, ensure_ascii=False))
    _check("record_naive_date_is_utc",
           record(_FakeMsg(1, datetime(2026, 1, 2, 3, 4, 5), _FakeFile("a.mp4", "video/mp4", 10)))
           ["date"] == "2026-01-02T03:04:05Z")
    _check("record_missing_date_not_invented",
           record(_FakeMsg(2, None, _FakeFile("a.mp4", "video/mp4", 10)))["date"] is None)
    _check("record_text_message_is_none",
           record(_FakeMsg(3, d, None)) is None, "нет .file -> нет записи")
    doc = record(_FakeMsg(104, d, _FakeFile("brand.pdf", "application/pdf", 2048), kind="document"))
    _check("record_non_video_flagged", doc["videoish"] is False and doc["kind"] == "document")
    _check("record_without_int_id_dropped",
           record(_FakeMsg(None, d, _FakeFile("a.mp4", "video/mp4", 10))) is None,
           "нет message_id -> нет имени файла и ключа манифеста")

    # 2b. рендер списка не падает на пустых полях (format(None,'<7') -> TypeError)
    try:
        print_list([(m1, r1),
                    (m1, record(_FakeMsg(107, None, _FakeFile("", "", None, None)))),
                    (m1, doc)], 7, "fake-group")
        print_list([], 0, "fake-group")
        _check("list_renders_empty_fields", True, "date=None, size=None, mime='' и пустой список")
    except Exception as e:
        _check("list_renders_empty_fields", False, f"{e.__class__.__name__}: {e}")

    # 3. TOTAL считает и терпит None
    t = totals([r1, doc, {"size": None, "duration_s": None}])
    _check("totals", t == {"count": 3, "mb": 91.2, "minutes": 0.7, "bytes": 91_236_615}, str(t))

    # 4. креды: без TG_API_ID/HASH -- ровно инструкция владельцу и не-нуль
    class _A:
        api_id = api_hash = None
    try:
        creds(_A(), env={})
        _check("missing_creds_stops", False, "Stop не поднят")
    except Stop as e:
        _check("missing_creds_stops",
               e.code != 0 and "my.telegram.org" in e.text and len(e.text.splitlines()) == 3,
               f"exit={e.code}, строк={len(e.text.splitlines())}")
    try:
        creds(_A(), env={"TG_API_ID": "abc", "TG_API_HASH": "x" * 32})
        _check("bad_api_id_stops", False, "Stop не поднят")
    except Stop as e:
        _check("bad_api_id_stops", "числом" in e.text)

    # 5. секреты не протекают в вывод
    remember_secret("hash-deadbeef-secret")
    _check("secret_scrubbed", "deadbeef" not in scrub("ошибка с hash-deadbeef-secret внутри"),
           scrub("ошибка с hash-deadbeef-secret внутри"))

    # 6. .gitignore реально закрывает путь сессии
    ok, why = gitignore_covers(DEFAULT_SESSION)
    _check("session_gitignored", ok, why)
    with tempfile.TemporaryDirectory() as td:
        gi = Path(td) / "gi"
        gi.write_text("# пусто\n", encoding="utf-8")
        ok2, why2 = gitignore_covers(PROJECT / "build" / "tg" / "owner.session", gi)
        _check("gitignore_gap_detected", not ok2, why2)

    # 7. --ids / --client валидация
    _check("parse_ids", parse_ids("101, 102 ,102") == {101, 102} and parse_ids(None) is None)
    for bad in ("Eldor AK", "", "a", "../x"):
        try:
            check_client(bad)
            _check(f"client_reject_{bad!r}", False, "принят плохой слаг")
        except Stop:
            _check(f"client_reject_{bad!r}", True)
    _check("client_ok", check_client("Eldor-AK") == "eldor-ak")

    # 8. resume-смещение выравнивается по MIN_CHUNK
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "x.part"
        p.write_bytes(b"0" * 5000)
        _check("resume_aligned", resume_offset(p, 20000) == 4096, str(resume_offset(p, 20000)))
        _check("resume_restart_if_too_big", resume_offset(p, 4000) == 0)
        _check("resume_zero_if_absent", resume_offset(Path(td) / "nope.part", 10) == 0)

    # 9. полный прогон pull фейковым клиентом: файлы, sha256, манифест, идемпотентность
    global INBOX
    real_inbox = INBOX
    try:
        with tempfile.TemporaryDirectory() as td:
            INBOX = Path(td) / "clients"
            payload_a = bytes(range(256)) * 40      # 10240 B
            payload_b = b"BEE" * 700               # 2100 B (<2048? нет: 2100)
            msgs = [
                _FakeMsg(101, d, _FakeFile("IMG_0421.MOV", "video/quicktime",
                                           len(payload_a), 41.2), caption="дубль 2"),
                _FakeMsg(102, d, _FakeFile("", "video/mp4", len(payload_b), 3.0)),
                _FakeMsg(104, d, _FakeFile("brand.pdf", "application/pdf", 2048),
                         kind="document"),
            ]
            pays = {"media-101": payload_a, "media-102": payload_b, "media-104": b"P" * 2048}
            fc = _FakeClient(msgs, pays)
            pairs = [(m, record(m, 7)) for m in msgs]

            st = asyncio.run(pull_pairs(fc, pairs, "selftest-client", 7, None, None,
                                        include_docs=False, progress=False, pause=0))
            raw = INBOX / "selftest-client" / "raw"
            f101, f102 = raw / "tg-101.mov", raw / "tg-102.mp4"
            _check("pull_stats", st["ok"] == 2 and st["filtered"] == 1 and st["fail"] == 0, str(st))
            _check("pull_bytes_exact", f101.read_bytes() == payload_a
                   and f102.read_bytes() == payload_b)
            _check("pull_skips_pdf_without_flag", not (raw / "tg-104.pdf").exists())
            _check("pull_no_part_left", not any(raw.glob("*.part")))

            man = json.loads((raw / "MANIFEST.json").read_text(encoding="utf-8"))
            e101 = man["files"]["101"]
            _check("manifest_keys", sorted(man["files"]) == ["101", "102"],
                   str(sorted(man["files"])))
            _check("manifest_sha256",
                   e101["sha256"] == hashlib.sha256(payload_a).hexdigest(), e101["sha256"][:12])
            _check("manifest_provenance",
                   (e101["message_id"] == 101 and e101["date"] == "2026-07-25T10:33:12Z"
                    and e101["size"] == len(payload_a) and e101["duration_s"] == 41.2
                    and e101["file"] == "tg-101.mov" and e101["topic_id"] == 7
                    and e101["caption"] == "дубль 2"), json.dumps(e101, ensure_ascii=False))
            _check("manifest_hides_group_id",
                   man["source"]["group_env"] == "TELEGRAM_GROUP_ID"
                   and "group_id" not in json.dumps(man),
                   "в манифесте только имя переменной")

            # 9b. второй прогон: целое НЕ перекачивается
            before = len(fc.download_calls)
            st2 = asyncio.run(pull_pairs(fc, pairs, "selftest-client", 7, None, None,
                                         include_docs=False, progress=False, pause=0))
            _check("second_run_no_redownload",
                   st2["ok"] == 0 and st2["skip"] == 2 and len(fc.download_calls) == before,
                   f"{st2} calls={len(fc.download_calls)}")

            # 9c. --ids фильтрует
            st3 = asyncio.run(pull_pairs(fc, pairs, "selftest-client", 7, {102}, None,
                                         include_docs=False, progress=False, pause=0))
            _check("ids_filter", st3["filtered"] == 2 and st3["skip"] == 1, str(st3))

            # 9d. --max-mb режет крупное
            st4 = asyncio.run(pull_pairs(fc, pairs, "selftest-client2", 7, None, 0.005,
                                         include_docs=False, progress=False, pause=0))
            _check("max_mb_filter", st4["ok"] == 1 and st4["filtered"] == 2, str(st4))

            # 10. обрыв -> .part -> догрузка с выровненного смещения -> целый файл
            INBOX = Path(td) / "clients2"
            big = bytes((i * 7) % 256 for i in range(30000))
            mbig = _FakeMsg(201, d, _FakeFile("big.mp4", "video/mp4", len(big), 12.0))
            broken = _FakeClient([mbig], {"media-201": big}, fail_after=9000)
            pb = [(mbig, record(mbig, 7))]
            stf = asyncio.run(pull_pairs(broken, pb, "resume-client", 7, None, None,
                                         include_docs=False, progress=False, pause=0))
            raw2 = INBOX / "resume-client" / "raw"
            part = raw2 / "tg-201.mp4.part"
            _check("interrupt_reports_fail", stf["fail"] == 1, str(stf))
            _check("interrupt_keeps_part", part.exists() and 0 < part.stat().st_size < len(big),
                   f"{part.stat().st_size if part.exists() else 'нет'} B")
            _check("interrupt_no_fake_result", not (raw2 / "tg-201.mp4").exists())

            # 10b. обрыв связи называется СЕТЬЮ, а не диском (ConnectionError --
            # подкласс OSError: владелец не должен чинить диск вместо интернета)
            st_net, det = asyncio.run(download_one(
                _FakeClient([mbig], {"media-201": big}, fail_after=100), mbig,
                record(mbig, 7), raw2 / "netlabel.mp4", progress=False))
            _check("network_drop_labeled_network",
                   st_net == "fail" and det.startswith("сеть:"), det)
            (raw2 / "netlabel.mp4.part").unlink(missing_ok=True)
            _check("human_bytes_small_is_bytes",
                   human_bytes(8192) == "8192 B" and human_bytes(2_500_000) == "2.5 MB")

            good = _FakeClient([mbig], {"media-201": big})
            st5 = asyncio.run(pull_pairs(good, pb, "resume-client", 7, None, None,
                                         include_docs=False, progress=False, pause=0))
            _check("resume_completes", st5["ok"] == 1
                   and (raw2 / "tg-201.mp4").read_bytes() == big, str(st5))
            _check("resume_started_from_aligned_offset",
                   good.download_calls and good.download_calls[0][1] == 8192,
                   str(good.download_calls))
            man2 = json.loads((raw2 / "MANIFEST.json").read_text(encoding="utf-8"))
            _check("resume_sha_matches_full_file",
                   man2["files"]["201"]["sha256"] == hashlib.sha256(big).hexdigest())

            # 11. чужие записи манифеста не теряются
            mp = raw2 / "MANIFEST.json"
            cur = json.loads(mp.read_text(encoding="utf-8"))
            cur["files"]["999"] = {"message_id": 999, "file": "tg-999.mp4", "size": 1,
                                   "sha256": "x", "date": "2026-01-01T00:00:00Z"}
            mp.write_text(json.dumps(cur, ensure_ascii=False), encoding="utf-8")
            asyncio.run(pull_pairs(_FakeClient([mbig], {"media-201": big}), pb,
                                   "resume-client", 7, None, None, include_docs=False,
                                   progress=False, pause=0))
            man3 = json.loads(mp.read_text(encoding="utf-8"))
            _check("manifest_merge_keeps_others", "999" in man3["files"] and "201" in man3["files"],
                   str(sorted(man3["files"])))

            # 11b. крошечный файл с совпавшим размером -- это УСПЕХ, не брак
            INBOX = Path(td) / "clients_tiny"
            tiny_payload = b"T" * 500
            tiny = _FakeMsg(401, d, _FakeFile("t.mp4", "video/mp4", 500, 1.0))
            st_t = asyncio.run(pull_pairs(_FakeClient([tiny], {"media-401": tiny_payload}),
                                         [(tiny, record(tiny, 7))], "tiny-client", 7, None,
                                         None, include_docs=False, progress=False, pause=0))
            tiny_dest = INBOX / "tiny-client" / "raw" / "tg-401.mp4"
            _check("tiny_file_with_matching_size_ok",
                   st_t["ok"] == 1 and tiny_dest.exists()
                   and tiny_dest.read_bytes() == tiny_payload, str(st_t))

            # 11c. размер неизвестен + пустой поток = брак, а не "успех" (X7)
            INBOX = Path(td) / "clients_empty"
            nosize = _FakeMsg(402, d, _FakeFile("n.mp4", "video/mp4", None, 1.0))
            st_e = asyncio.run(pull_pairs(_FakeClient([nosize], {"media-402": b""}),
                                          [(nosize, record(nosize, 7))], "empty-client", 7,
                                          None, None, include_docs=False, progress=False, pause=0))
            _check("empty_stream_without_size_fails",
                   st_e["fail"] == 1
                   and not (INBOX / "empty-client" / "raw" / "tg-402.mp4").exists(), str(st_e))

            # 12. размер не сошёлся -> fail, готового файла нет
            INBOX = Path(td) / "clients3"
            liar = _FakeMsg(301, d, _FakeFile("l.mp4", "video/mp4", 999_999, 5.0))
            st6 = asyncio.run(pull_pairs(_FakeClient([liar], {"media-301": b"Q" * 4096}),
                                         [(liar, record(liar, 7))], "liar-client", 7, None,
                                         None, include_docs=False, progress=False, pause=0))
            _check("size_mismatch_fails", st6["fail"] == 1
                   and not (INBOX / "liar-client" / "raw" / "tg-301.mp4").exists(), str(st6))
    finally:
        INBOX = real_inbox

    # 13. ЗАМОК: read-only + пришпиленная группа (самая важная часть)
    try:
        selftest_guard()
    except Exception as e:                      # сам замок не должен падать сам
        _check("guard_suite_runs", False, f"{e.__class__.__name__}: {e}")

    say(f"=== selftest PASS={_T['pass']} FAIL={_T['fail']} ===")
    if _T["fail"]:
        say("ЖИВОЙ путь (login/topics/list/pull по сети) здесь НЕ проверяется -- "
            "нужна сессия владельца.")
        return 1
    say("Живой путь (login/topics/list/pull по сети) НЕ проверен: нужна user-сессия "
        "владельца, агент в аккаунт не входит.")
    return 0


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="tg_pull_telethon.py",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = p.add_subparsers(dest="cmd")

    def creds_args(sp):
        sp.add_argument("--api-id", help="api_id с my.telegram.org (иначе .env TG_API_ID)")
        sp.add_argument("--api-hash", help="api_hash (иначе .env TG_API_HASH); не печатается")
        sp.add_argument("--session",
                        help=f"файл сессии (по умолчанию {rel(DEFAULT_SESSION)})")

    def group_args(sp):
        sp.add_argument("--group",
                        help="группа явно (@username/id); иначе .env TELEGRAM_GROUP_ID")

    sp = sub.add_parser("login", help="одноразовый интерактивный вход (делает ВЛАДЕЛЕЦ)")
    creds_args(sp)

    sp = sub.add_parser("topics", help="список тем форума (id + название)")
    creds_args(sp)
    group_args(sp)
    sp.add_argument("--limit", type=int, default=100, help="сколько тем запросить (по умолч. 100)")

    sp = sub.add_parser("list", help="что лежит в теме: id, дата, длительность, MB, caption")
    creds_args(sp)
    group_args(sp)
    sp.add_argument("--topic", required=True, help="id темы (из `topics`); 0 = вся история чата")
    sp.add_argument("--limit", type=int, default=None, help="ограничить число сообщений")

    sp = sub.add_parser("pull", help="скачать файлы темы в inbox/clients/<slug>/raw/")
    creds_args(sp)
    group_args(sp)
    sp.add_argument("--topic", required=True, help="id темы (из `topics`); 0 = вся история чата")
    sp.add_argument("--client", required=True, help="слаг клиента: eldor-ak")
    sp.add_argument("--ids", help="только эти message_id: 101,102")
    sp.add_argument("--max-mb", type=float, default=None, help="пропускать файлы крупнее N MB")
    sp.add_argument("--include-docs", action="store_true",
                    help="брать и не-видео документы (по умолчанию только видео)")
    sp.add_argument("--limit", type=int, default=None, help="ограничить число сообщений")

    sub.add_parser("selftest", help="проверка логики имён/манифеста/догрузки без сети")
    return p


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    parser = build_parser()
    if not argv:
        parser.print_help()
        return 0
    args = parser.parse_args(argv)
    if args.cmd == "selftest":
        return selftest()
    handlers: dict[str, Callable[[Any], Any]] = {
        "login": cmd_login, "topics": cmd_topics, "list": cmd_list, "pull": cmd_pull,
    }
    fn = handlers.get(args.cmd)
    if not fn:
        parser.print_help()
        return 0
    try:
        return asyncio.run(fn(args))
    except Stop as e:
        say(e.text)
        return e.code
    except KeyboardInterrupt:
        say("\nПрервано. Незавершённые .part оставлены -- повторный pull догрузит.")
        return 130
    except (ConnectionError, TimeoutError) as e:
        say(f"Сеть недоступна / Telegram не ответил: {e.__class__.__name__}: "
            f"{scrub(str(e))[:150]}")
        say("Проверь интернет и запусти снова -- скачанное не потеряется (.part).")
        return 1
    except Exception as e:
        # Отказы самого Telegram переводим в одну понятную строку (в тексте
        # ошибки может мелькнуть служебное -- прогоняем через scrub).
        if type(e).__module__.split(".")[0] != "telethon":
            raise
        wait = getattr(e, "seconds", None)
        say(f"Telegram отказал: {type(e).__name__}: {scrub(str(e))[:180]}")
        if wait:
            say(f"Это лимит частоты: подожди {wait} с и повтори (в цикл не бить).")
        else:
            say("Частые причины: нет доступа к теме, тема удалена, сессия отозвана "
                "в Telegram -> Settings -> Devices.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
