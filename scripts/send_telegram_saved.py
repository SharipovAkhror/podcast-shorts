"""send_telegram_saved.py -- отправить готовые шортсы в Telegram ЧЕРЕЗ БОТА.

ПОЧЕМУ ЭТОТ ФАЙЛ ПЕРЕПИСАН (блокер B7 из research/factory/TG-LOCKDOWN-FINDINGS.md)
  Раньше здесь жил второй путь в Telegram: скрипт открывал USER-сессию
  (клиент Telethon + интерактивный вход `client.start`) и слал файлы в
  «Избранное». Пока он существовал, замок в scripts/tg_pull_telethon.py не
  стоил ничего: рядом лежал закоммиченный, никем не проверяемый способ войти в
  тот же аккаунт и ОТПРАВИТЬ что угодно куда угодно. Владелец просил ровно
  обратного: проект не должен уметь в Telegram НИЧЕГО, кроме чтения одной
  рабочей группы.

  Решение принято такое: доставка идёт ТОЛЬКО токеном бота. Бот -- это
  отдельная личность с отдельными правами: он не читает историю чата, не имеет
  доступа к аккаунту владельца и пишет лишь туда, где его добавили. User-сессия
  здесь не открывается ни при каких флагах -- ни строки Telethon в файле нет, и
  это проверяется гейтом (selftest `escape_b7_repo_has_one_telethon_entry`
  ходит по всему репозиторию и падает, если Telethon появится где-то ещё).

  Если в .env лежат TELEGRAM_API_ID/TELEGRAM_API_HASH (ключи user-сессии) --
  скрипт их НЕ использует и говорит об этом вслух.

ЧТО УМЕЕТ БОТ, А ЧТО НЕТ (честно)
  - лимит Bot API на отправку видео -- 50 МБ. Больше -- Telegram откажет;
    для крупных файлов есть ручной путь (Telegram Desktop) или обычная
    доставка через scripts/telegram_delivery_bot.py;
  - «Избранное» (Saved Messages) боту недоступно в принципе -- это чат самого
    владельца с самим собой. Бот шлёт в TELEGRAM_CHAT_ID (личка с ботом).

Основной путь доставки в проекте -- scripts/telegram_delivery_bot.py
(рабочие пространства по подкастам). Этот файл оставлен как простой
«отправь вот эти файлы и всё».

CLI:
  PYTHONUTF8=1 python scripts/send_telegram_saved.py shorts/short-01.mp4 ...
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent

# Bot API режет sendVideo на 50 МБ (документация Telegram). Проверяем сами,
# чтобы не гонять сотни мегабайт впустую и не получать невнятный 413.
BOT_MAX_BYTES = 50 * 1024 * 1024

USER_SESSION_KEYS = ("TELEGRAM_API_ID", "TELEGRAM_API_HASH", "TG_API_ID", "TG_API_HASH")


def load_dotenv() -> None:
    env = PROJECT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def refuse_user_session() -> None:
    """REFUSE: user-сессию этот скрипт не открывает никогда."""
    print(
        "ОТКАЗ: отправка из-под USER-сессии здесь запрещена.\n"
        "В .env есть ключи user-сессии, но этот скрипт ими не пользуется: сессия =\n"
        "полный доступ к аккаунту владельца, а проекту разрешено в Telegram только\n"
        "ЧИТАТЬ одну рабочую группу (scripts/tg_pull_telethon.py, секция «ЗАМОК»).\n"
        "Доставка идёт токеном бота:\n"
        "  1) @BotFather -> /newbot -> токен;\n"
        "  2) в .env:  TELEGRAM_BOT_TOKEN=...   TELEGRAM_CHAT_ID=...\n"
        "  3) написать боту /start один раз, чтобы он мог тебе отвечать.\n"
        "Файлы крупнее 50 МБ бот не отправит -- это ограничение Bot API, не наше."
    )


def send_bot_api(paths: list[Path], token: str, chat: str) -> None:
    for p in paths:
        size = p.stat().st_size
        if size > BOT_MAX_BYTES:
            raise SystemExit(
                f"{p.name}: {size / 1e6:.0f} МБ -- Bot API отправляет максимум 50 МБ.\n"
                "Что делать: либо сожми (scripts/make_proxy.py), либо отправь файл\n"
                "руками из Telegram Desktop. User-сессию для обхода лимита проект\n"
                "не открывает -- это запрещено (см. шапку файла)."
            )
        print(f"bot -> chat: {p.name} ({size / 1e6:.1f} МБ)...")
        boundary = "----ReelArchitectBoundary"
        body = bytearray()
        fields = {"chat_id": chat, "caption": p.stem}
        for k, v in fields.items():
            body += (f"--{boundary}\r\nContent-Disposition: form-data; "
                     f"name=\"{k}\"\r\n\r\n{v}\r\n").encode()
        body += (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"video\"; "
            f"filename=\"{p.name}\"\r\nContent-Type: video/mp4\r\n\r\n"
        ).encode()
        body += p.read_bytes()
        body += f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{token}/sendVideo",
            data=bytes(body),
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=600) as resp:
                out = json.loads(resp.read().decode())
        except urllib.error.URLError as e:
            raise SystemExit(f"Сеть/Telegram недоступны: {e.__class__.__name__}: {e}")
        if not out.get("ok"):
            # Токен в ответе не печатаем: в описании ошибки его нет, но url с
            # токеном мог бы попасть в текст -- поэтому печатаем только description.
            raise SystemExit(f"Bot API отказал: {out.get('description') or out}")
        print(f"  OK {p.name}")
    print(f"Отправлено файлов: {len(paths)}.")


def main() -> None:
    load_dotenv()
    paths = [Path(a).resolve() for a in sys.argv[1:]]
    if not paths:
        paths = [PROJECT / "shorts" / f"short-{n}.mp4" for n in ("01", "03", "04")]
    for p in paths:
        if not p.exists() or p.stat().st_size < 100_000:
            raise SystemExit(f"Нет файла или он подозрительно мал: {p}")

    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    if token and chat:
        send_bot_api(paths, token, chat)
        return
    if any(os.environ.get(k) for k in USER_SESSION_KEYS):
        refuse_user_session()
        raise SystemExit(2)
    print(
        "Нет доступа к доставке: нужны TELEGRAM_BOT_TOKEN и TELEGRAM_CHAT_ID в .env.\n"
        "  1) @BotFather -> /newbot -> токен;\n"
        "  2) написать боту /start, затем узнать chat_id:\n"
        "     PYTHONUTF8=1 python scripts/telegram_delivery_bot.py whoami\n"
        "User-сессия (TELEGRAM_API_ID/HASH) для отправки НЕ используется -- проекту\n"
        "разрешено в Telegram только чтение одной группы."
    )
    raise SystemExit(2)


if __name__ == "__main__":
    main()
