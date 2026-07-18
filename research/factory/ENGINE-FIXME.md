# ENGINE-FIXME — баги движка (чинить ПОСЛЕ параллели)

> Записано Grok 2026-07-18. Core scripts заморожены на время Opus+Grok.

## 1. `telegram_delivery_bot.py send` ломает буквенные id

**Где:** `scripts/telegram_delivery_bot.py` ~строка 615  
**Код:** `sid = sys.argv[2].zfill(2)`  
**Эффект:** `send A` → sid=`0A` → ищет `shorts/short-0A.mp4` → `skip short-0A: no video`  
**Обход:** вызов `send_short_clean(..., sid="A")` напрямую (так отправили short-A).  
**Фикс:** `zfill` только если `sid.isdigit()`, иначе оставлять как есть.

## 2. (пусто — добавлять ниже)
