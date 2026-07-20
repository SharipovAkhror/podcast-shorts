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

## 5. ✅ FIXED 2026-07-20 · Стиль подкаста ЗАШИТ в ядро → style profiles

**Было:** Page.tsx SOFT_GOLD/moneySpec/FUNCTION_WORDS/шрифты; index moneyHoldMs;
SFX одни на все → новый подкаст = «как O·TIZIM» (жалоба на Oson Ish 21–23).

**Фикс (ENGINE-FIXME §5 / STYLE-PROFILES.md):**
1. `style/profiles/<id>.json` — `otizim` (дефолт) + `osonish` (Oswald + #4EC9F5 + pop-ui).
2. `scripts/style_profile.py` — resolve + guard: чужой vtt без своего профиля → FAIL.
3. `make_short.gen_words` → блок `style` в `NN-words.json`.
4. Remotion: `styleProfile.ts` + Page/index/SubtitlePage/ChapterBar/KeyTakeaway
   читают accent/fonts/money.map/function_words/SFX из props (не констант).
5. SFX-наборы: `assets/sfx/sets/{otizim,pop-ui}/` (+ зеркало в `textengine/public/sfx/sets/`).
6. Конфиги 21–23: `"style_profile": "osonish"`.
7. Smoke: `style_profiles_resolve_guard`.

**Ещё не сделано (не блокер движка):**
- стиль-пробы владельцу на выбор (A/B/C) перед финальным osonish;
- шрифты Unbounded/Golos на полку (сейчас Oswald уже в textengine);
- letter-build порт + полный visual re-render 21–23 по команде `/build`.

## 6. Прочее
См. `GOTCHAS.md` + `scripts/smoke_engine.py`.
