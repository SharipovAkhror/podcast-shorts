# ENGINE-FIXME — баги движка

> Лог находок. Роли: `AGENT-ROLES.md`. Core — по STATUS.

## 1. `telegram_delivery_bot.py send` letter ids — ✅ FIXED 2026-07-18

**Было:** `zfill(2)` на `A` → `0A` → no video.  
**Фикс:** `zfill` только если `isdigit()`; letter ids as-is. (harness night + origin)

## 2. Telegram Bot API 413 на роликах >~50 MB — ✅ FIXED 2026-07-18/19

**Эффект:** longform CRF18 ~57 MB → HTTP 413.  
**Фикс:** `_prep_video` если после faststart size > 48 MB → reencode
CRF23 + aac 128k + faststart в `build/{sid}-tg-sm.mp4` (мастер short-NN.mp4 не трогаем).

## 3. Прочее
См. `GOTCHAS.md` + `scripts/smoke_engine.py`.
