# ENGINE-FIXME — баги движка

> Лог находок. Роли: `AGENT-ROLES.md`. Core — по STATUS.

## 1. `telegram_delivery_bot.py send` letter ids — ✅ FIXED 2026-07-18

**Было:** `zfill(2)` на `A` → `0A` → no video.  
**Фикс:** `zfill` только если `isdigit()`; letter ids as-is. (harness night + origin)

## 2. Telegram Bot API 413 на роликах >~50 MB

**Эффект:** longform CRF18 ~57 MB → HTTP 413.  
**Обход:** reencode `CRF23` + aac 128k + faststart → ~32 MB.  
**Фикс (todo):** auto-reencode в `_prep_video` если size > 48 MB.

## 3. Прочее
См. `GOTCHAS.md` + `scripts/smoke_engine.py`.
