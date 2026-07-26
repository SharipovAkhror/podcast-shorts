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

## 7. 🔴 Клиентский формат (2026-07-26) — открытые дефекты после adversarial-проверки

Новый код фазы A/B/C сдан и запушен, но **проверяющие агенты запускали его руками
и нашли дефекты**. Ниже — что чинить. Источник: workflow `client-clips-phase-a-b-c`.

### 7.1 `scripts/make_short.py` — режим `client-clip` (works: ДА, но)
Проверено запуском: PASS-план даёт валидный 1080×1920 mp4, smoke 15/15 зелёный,
подкаст-путь **байт-идентичен** прежнему для всех 12 конфигов. Дефекты:
1. **MAJOR** `_mode` сравнивается со строкой `"client-clip"` буквально → ЛЮБАЯ
   опечатка молча падает в подкаст-режим: guard возвращает None, титры берутся из
   `podcast/podcast.uz.vtt` → на клиентском ролике окажется чужая речь и золото
   O·TIZIM, exit 0. Фикс: whitelist известных `_mode` + FAIL на неизвестном.
2. **MAJOR** ассиметрия проверок: путь `words_file` FAIL'ит на пустом списке слов,
   а путь `captions.vtt` — нет → можно выпустить ролик БЕЗ титров молча.
3. MINOR: NaN проходит все проверки (`end<=start`, overlap, `> total`) и попадает
   в words.json; отрицательный `start` принимается; `str(w["word"])` без проверки
   типа; top-level JSON-скаляр в words_file → сырой traceback вместо FAIL;
   `file:"FACE"` в явном broll_map на вертикальном клипе не защищён (ffmpeg упадёт
   «Invalid too big or non positive size for width 1080»), хотя пример конфига его
   рекламирует; `segments_full` проверяется только на наличие — `total < 1.2s`
   даёт отрицательный старт music-fade.
4. Известное ограничение (не дефект кода): `self.total` берётся из руками вписанного
   `segments_full`, а не из реальной длительности файла (в сборке нет ffprobe) →
   ошибка в T расходится по composite `-t`, music fade, outro xfade. Нужен парс
   длительности из stderr `ffmpeg -i` в этом режиме.
5. MINOR: `payload["language"]` жёстко `"uz"`; money-SFX в ffmpeg-миксе жёстко
   `assets/sfx/{click,typing,whoosh}.mp3` независимо от `sfx_set` профиля клиента.

### 7.2 `scripts/timemap.py` + `scripts/filler_cut.py` (works: НЕТ)
Интервальная математика солидная (800 фуз-прогонов: ни одного нарушения
midword/protected/rate/air/монотонности; round-trip байт-в-байт на 8 реальных
words.json). Но:
1. **BLOCKER** `repair_monotonic_words()` (timemap.py:328-346) поднимает **каждое**
   слово до `MIN_WORD_MS=80` — не только затронутые картой — и считает их в
   `report['repaired']`; `verify_cutlist()` (filler_cut.py:709) превращает любой
   ненулевой repair в ложный диагноз «рез задел речь» → `plan` выходит с кодом 1
   на любом транскрипте, где есть слово короче 80 мс (352 из 400 фуз-прогонов,
   воспроизведено на чистой ASR-фикстуре из 5 слов). Инструмент не работает на
   своём же рекомендованном входе.
2. **MAJOR** пустая карта — не identity: слово нулевой длины молча выбрасывается
   (а `transcribe.py` округляет до 2 знаков → такие слова реальны), и
   `verify_cutlist` не смотрит в `report['dropped']`.
3. **MAJOR** вето владельца ломается: `apply_gates(respect_action=True)` понимает
   только `"cut"` и `"proposed"`; `"keep"`, `"veto"`, `"Proposed"` молча
   пересчитываются в РЕЗ. Фикс: whitelist + FAIL на неизвестном action.
4. **MAJOR** узбекский: `HYPHEN_DOUBLE_RE` режет грамматическое удвоение
   (`tez-tez`, `bir-bir`) с confidence 0.8 = авто-рез без ревью. Нужен словарь
   исключений удвоений uz/ru + понижение confidence до `proposed`.
5. MINOR: сырые traceback вместо `FAIL:`; cutlist пишется на диск ДО печати
   проблем и при коде 1; `total_seconds` из words.json не читается; нет нижнего
   порога «сколько материала оставить» (план может удалить 100% клипа); порядок
   overlap-резолюции окончательный (проигравший кандидат не пересматривается);
   per-word confidence недоступен, т.к. `transcribe.py:35` не пишет
   `w.probability` — **починить в transcribe.py**, иначе порог уверенности
   для filler-детектора невозможен.
6. Ни `filler_cut`, ни `timemap` не подключены к `smoke_engine.py` → блокеры выше
   не поймал бы обязательный гейт. Зарегистрировать оба `--selftest`.

### 7.3 `scripts/brand_dna.py` (works: НЕТ — «уверенно неверные» артефакты)
Запускается, 60 своих проверок зелёные, живой fetch + внешние CSS работают. Но:
1. **MAJOR** `rank_colors()`: если фон не объявлен на body/html/:root, берётся
   `neutrals[0]` без фильтра по хроме/светлоте → насыщенный бренд-цвет кнопки
   объявляется фоном страницы и **переворачивает цветотип** (T4 медицина → T2 тех)
   без пометки о низкой уверенности.
2. **MAJOR** `choose_fonts()`: сайт с одним семейством → `heading == body` без
   предупреждения, а отчёт называет это «идеальный подбор». Спека требует 2 роли.
3. **MAJOR** пустая/SPA-страница не считается провалом добычи: guard срабатывает
   только на файл нулевого размера → выдаётся ПОЛНЫЙ черновик профиля, который
   при нулевых очках цветотипов оказывается клоном O·TIZIM и проходит наш же
   guard. Фикс: минимальные пороги (число цветов/шрифтов/текста) → иначе
   `FAIL: добыча не удалась, нужны артефакты от владельца`.
4. MINOR: парсер CSS ломается на одиночной `}`; `<link>` берётся по расширению
   `.css` без учёта rel/media (preload/print засоряют палитру и жгут лимит);
   ключевые слова цветотипов написаны только с ASCII-апострофом (`o'quv`) →
   реальные узбекские страницы с `ʻ`/`’` не матчатся (а oʻ/gʻ у нас закон);
   один из 60 self-check вакуумный (нет `abs()`); traceback на
   Windows-reserved client_id и на `--html <папка>`.

### 7.4 `scripts/tg_ingest.py` (works: НЕТ, и путь всё равно тупиковый)
Ядро аккуратное (13 враждебных имён включая `../../etc/passwd` и `oʻ/gʻ`,
идемпотентность, `.part` + проверка байт, токен вычищен из ошибок, offset не
трогается → `telegram_delivery_bot listen` не обкрадывается). Но:
1. **MAJOR** чат-гейт **fail-open**: `allowed_chats()` пуст при отсутствии
   `TELEGRAM_GROUP_ID`/`CHAT_ID`, а `collect()` фильтрует `if chats and ...` →
   фильтра нет вообще, и `pull` даже не предупреждает.
2. MINOR: valid-JSON-но-не-объект state → traceback; отсутствующий
   `file_unique_id` → TypeError; payload без `file_size` и ≥10 000 байт
   принимается как клип (HTML страница ошибки станет `.mp4`); Windows-имена
   (`con`, `nul`) проходят `CLIENT_RE` → NotADirectoryError; молчаливое обрезание
   на 100 обновлениях без пагинации и без предупреждения.
3. **Главное:** живой путь скачивания НЕ проверен — буфер `getUpdates` пуст;
   Bot API историю не читает; `getFile` = **20 МБ** (отдельный лимит от 50 МБ на
   отправку) → для iPhone-клипов путь непригоден. Реальный путь — Telethon
   (`CLIENT-INTAKE-PIPELINE.md` §G0). В `GOTCHAS.md` добавить строку про 20 МБ.

### 7.5 Сделано попутно (безопасность)
`.gitignore`: `*.session*` — Telethon-сессия = полный доступ к аккаунту владельца,
а `scripts/send_telegram_saved.py` пишет сессию в КОРЕНЬ репозитория. Плюс
игнор сырья клиентов (`inbox/clients/*/raw/`) и расширений `.m4v/.avi/.mpg/.heic`.

## 8. 🟠 Апостроф `oʻ/gʻ` и подключение шрифтов клиента (2026-07-26)

**Найдено при заведении korbor** (проверено чтением cmap скачанных .ttf):

| Шрифт | `U+02BB ʻ` | `U+02BC ʼ` | Кириллица |
|---|---|---|---|
| Manrope (бренд korbor) | ❌ | ❌ | ✅ (без ғ/ҳ) |
| Cal Sans (бренд korbor) | ❌ | ❌ | ❌ вообще нет |
| **Bebas Neue** (наш, утверждён владельцем) | ❌ | ✅ | — |
| **Caveat** (наш) | ❌ | ✅ | — |
| Montserrat / Oswald / Anton | ✅ | ✅ | ✅ |

В `podcast/podcast.uz.vtt` символ `U+02BB` встречается **279 раз**, `U+02BC` — 33.

**Дефект 8.1 (тихий, уже действующий).** Слова с `oʻ/gʻ`, набранные Bebas Neue
или Caveat, рендерятся системным подменным шрифтом — без ошибки и без падения.
В кадре это «одна буква другим шрифтом». Проверить глазами кадры старых роликов.

**Дефект 8.2 (заблокирует korbor).** Брендовые шрифты клиента не содержат
`U+02BB` вообще. Нужен **слой нормализации апострофа на отрисовке**:
`U+02BB → U+2018 ‘` (совпадает по форме: обе — перевёрнутая запятая),
`U+02BC → U+2019 ’`. Правила:
1. Нормализация ТОЛЬКО на слое рендера. Исходный текст (vtt, words.json,
   планы) не трогаем — там остаётся правильный узбекский.
2. Применять только если у выбранного шрифта глифа нет (таблица покрытия
   в профиле или проверка cmap на этапе `gen_words`).
3. Факт подмены печатать в лог сборки: «WARN шрифт X не имеет U+02BB → ‘».

**Задача 8.3.** Загрузка шрифтов клиента в движок: `.ttf` в `textengine/public/`
+ строки в `textengine/src/load-font.ts`. Сейчас там 6 семейств; любой другой
шрифт из профиля даёт **тихий системный фоллбэк** (уже отмечено в
`style/CLIENTS.md`). Нужен guard: профиль называет шрифт, которого нет в
загрузчике → `FAIL` на сборке, а не тихая подмена.

**Задача 8.4.** Проверку покрытия глифов сделать частью заведения клиента:
`brand_dna.py` (или отдельная утилита) читает cmap выбранных шрифтов и пишет в
`DNA-FOUND.md` таблицу «что шрифт умеет», как сделано вручную для korbor.
