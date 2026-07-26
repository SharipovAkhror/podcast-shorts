# GOTCHAS — известные грабли (единый каталог)

> Вынесено из `AGENTS.md` (HARNESS-REVIEW 2026-07-18): закон короче = дешевле
> онбординг. **Читать перед сборкой и перед правкой движка.**
> Новая грабля → строка сюда + (если системная) `ENGINE-FIXME.md`.

## Remotion / композит (short-04 black screen, 2026-07-16)

| # | Грабля | Правило |
|---|--------|---------|
| R1 | `fetch("file.json")` в Remotion | Только `staticFile()`; throw если `!res.ok` или 0 captions |
| R2 | Альфа WebM | `-c:v libvpx` **ПЕРЕД** `-i layer.webm` (иначе чёрная стена) |
| R3 | concat-демиксер | Не для монтажа с разным fps; только filter_complex `concat=n=N` |
| R4 | Caption-маппинг | `timestampMs` + leading space в text, иначе каша |
| R5 | Whisper-UZ текст | Мусор в орфографии → в титры только vtt/план; whisper = тайминги |

## Субтитры = `podcast.uz.vtt` (источник правды)

| # | Грабля | Правило |
|---|--------|---------|
| S1 | Whisper-int8 коверкает UZ | `vtt_words.py` + `build_cut_words` |
| S2 | Склейка сегментов | `segment_starts_ms` рвёт страницу на стыке (short-02) |
| S3 | `inline-block` съедает пробел | `marginRight`, не пробел в тексте |
| S4 | Scale-поп активного слова | Highlight цветом, без scale |
| S5 | Центр субтитров | `PAD_L = PAD_R = 144` (центр x=540, safe IG) |
| S6 | Money-платы | `^\d+$` = своя страница; hold до следующего слова |

## Сток / сети

| # | Грабля | Правило |
|---|--------|---------|
| B1 | Pexels/Pixabay Cloudflare | Только Mixkit через `fetch_broll.py` + browser UA |
| B2 | Mixkit search | `/free-stock-video/<query-дефис>/`, не `?q=` |
| B3 | 3dicons CDN | Только 200px preview — не для крупных плашек |
| B4 | Иконки | Iconify API / Fluent 3D raw GitHub |

## Кэш нарезки

| # | Грабля | Правило |
|---|--------|---------|
| C1 | Stale cut | Сайдкар `build/NN-cut.segments.json` + `cut_is_stale()` — иначе короткий файл без ошибки |

## Прочее

| # | Грабля | Правило |
|---|--------|---------|
| X1 | Windows cp1251 | `PYTHONUTF8=1`; в скриптах ASCII `->` |
| X2 | ffmpeg paths | Относительные в фильтрах; `-t` до `-i`; drawtext ломает oʻ/gʻ |
| X3 | ffprobe | Нет в essentials-сборке |
| X4 | ASS karaoke | SecondaryColour → soft gold/white, не default red |
| X5 | Letter-build timing | duration = glyphs × per-glyph (min 3f) + hold |
| X6 | yt-dlp | deno + cookies Chrome (Chrome закрыт) |
| X7 | exit 0 ≠ успех | Проверь размер + длительность файла |
| X8 | Не упрощать letter-build/SFX | Упрощённый вариант отклонён владельцем |
| X9 | TG `send A` | `zfill` только на digit sid (см. ENGINE-FIXME #1) |
| X10 | TG 413 >50MB | reencode CRF23 / Local Bot API (ENGINE-FIXME #2) |
| X11 | money plates stack | cascade in index.tsx + page_schedule.py (ENGINE-FIXME §4) |
| X12 | captions lag after money | MAX_SPEECH_PUSH_MS=400; cfg `subtitle_offset_ms` (ENGINE-FIXME §3) |
| X13 | чужой подкаст = O·TIZIM стиль | `style_profile` в config + `style/profiles/<id>.json`; guard в `style_profile.py` (ENGINE-FIXME §5) |
| X14 | сырьё клиента через бота | `getFile` СКАЧИВАЕТ ≤20 МБ (это не 50 МБ на отправку из X10), историю Bot API не читает вообще, а бот с privacy mode ON почти ничего не видит в группе даже как админ → сырьё берём Telethon-сессией (`CLIENT-INTAKE-PIPELINE.md` G0) или из папки (ENGINE-FIXME §7.4) |
| X15 | Telethon 1.44 (layer 227) | `GetForumTopicsRequest` лежит в `tl.functions.messages`, а НЕ в `tl.functions.channels` (там только `ToggleForumRequest`); поле зовётся `peer`, не `channel`. Счётчика сообщений в теме API не даёт — только `top_message`/`unread` (`tg_pull_telethon.py`) |

## Как добавлять

1. Поймал баг в проде → 1 строка сюда + при системном — ENGINE-FIXME.
2. Починил в коде → пометь ✅ в ENGINE-FIXME, строку в GOTCHAS оставь как память.
3. Не дублируй длинные новеллы в AGENTS — ссылка на этот файл.
