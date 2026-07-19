# ENGINE-FIXME — баги движка

> Лог находок. Роли: `AGENT-ROLES.md`. Core — по STATUS.
> Режим инженера: **`/engine`** (`ENGINE.md`). Старое имя `/fix` снято.

## 1. `telegram_delivery_bot.py send` letter ids — ✅ FIXED 2026-07-18

**Было:** `zfill(2)` на `A` → `0A` → no video.  
**Фикс:** `zfill` только если `isdigit()`; letter ids as-is. (harness night + origin)

## 2. Telegram Bot API 413 на роликах >~50 MB — ✅ FIXED 2026-07-18/19

**Эффект:** longform CRF18 ~57 MB → HTTP 413.  
**Фикс:** `_prep_video` если после faststart size > 48 MB → reencode
CRF23 + aac 128k + faststart в `build/{sid}-tg-sm.mp4` (мастер short-NN.mp4 не трогаем).

## 3. ✅ FIXED 2026-07-20 · Субтитры ОТСТАЮТ от речи (владелец, Oson Ish 21–23)

**Эффект:** слово на экране появляется ПОЗЖЕ, чем произнесено.

**Сделано в движке:**
1. **`subtitle_offset_ms`** в конфиге short → вычитается в `make_short.gen_words`
   (слова раньше на N мс). По умолчанию 0. Калибровка: whisper large-v3-turbo
   vs words.json → медианный сдвиг → записать в конфиг нового источника vtt.
2. **Cap speech push ≤400 ms** после money-платы (`MAX_SPEECH_PUSH_MS` в
   `textengine/.../index.tsx`): речь больше не уезжает на весь hold платы (1.7с+).
3. Hold платы укорачивается, если следом плотная речь; в стеке плат (50→100)
   промежуточные hold = min-readable, не full.

**Ещё не сделано (стратегия, не P0-блокер):** forced-align whisper-turbo + текст
из vtt (merge). Offset-ручка закрывает типичный YouTube-лаг 100–400 мс.

**Проверка:** `smoke_engine` → `page_schedule_speech_push_cap`,
`subtitle_offset_clamp`. Полный visual — точечный рендер по команде владельца.

## 4. ✅ FIXED 2026-07-20 · Money-платы НАКЛАДЫВАЮТСЯ друг на друга

**Было:** money-окна задерживали только РЕЧЬ; две цифры близко → два
`MoneyLetterBuild` AbsoluteFill одновременно.

**Фикс:** каскад в `index.tsx` — money-страница внутри чужого окна ждёт `w.end`,
окно пересчитывается; стек плат с коротким hold. Зеркало логики + smoke:
`scripts/page_schedule.py` (`page_schedule_money_cascade`).

## 5. 🟡 Стиль подкаста ЗАШИТ в ядро (жалоба владельца: «всё как O·TIZIM»)

`Page.tsx`: SOFT_GOLD/MONEY_GREEN, moneySpec-хардкоды («1500»→«$1500/oy»,
«75»→«75M», теперь «6-7»/«9-10»), FUNCTION_WORDS (узбекский), шрифты Anton/
Montserrat; `index.tsx`: moneyHoldMs знает «1500»/«75»; SFX click/whoosh/typing
одни на все подкасты. → Новый подкаст автоматически выглядит/звучит как O·TIZIM.
**Фикс:** стиль-профили — спека `style/STYLE-PROFILES.md` (закон 2026-07-19).
**Статус:** спека есть; вынос хардкода из Page/index — следующая задача `/engine`.

## 6. Прочее
См. `GOTCHAS.md` + `scripts/smoke_engine.py`.
