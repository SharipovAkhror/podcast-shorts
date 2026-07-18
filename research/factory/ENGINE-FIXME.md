# ENGINE-FIXME — баги движка (чинить ПОСЛЕ параллели)

> Лог находок конвейера (роль Generator / Lead). 2026-07-18. Core scripts — по STATUS;
> при параллели Research+Generator см. `TWO-AGENT-PROTOCOL.md` / `AGENT-ROLES.md`.

## 1. `telegram_delivery_bot.py send` ломает буквенные id

**Где:** `scripts/telegram_delivery_bot.py` ~строка 615  
**Код:** `sid = sys.argv[2].zfill(2)`  
**Эффект:** `send A` → sid=`0A` → ищет `shorts/short-0A.mp4` → `skip short-0A: no video`  
**Обход:** вызов `send_short_clean(..., sid="A")` напрямую (так отправили short-A).  
**Фикс:** `zfill` только если `sid.isdigit()`, иначе оставлять как есть.

## 2. Telegram Bot API 413 на длинных роликах >50 MB

**Где:** `scripts/telegram_delivery_bot.py` `send_short_clean` → `sendDocument`  
**Эффект:** longform ~118с / CRF18 ≈ 57 MB → HTTP 413 Request Entity Too Large.  
**Обход (Grok, short-10):** `ffmpeg -crf 23 -b:a 128k -movflags +faststart` → ~32 MB, затем `send 10`.  
**Фикс:** в `make_short` или bot — auto-reencode если size>48MB (или Local Bot API server).
