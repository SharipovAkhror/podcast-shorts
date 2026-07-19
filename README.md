# Podcast Shorts — ReelArchitect (агентная фабрика видео O·TIZIM)

Подкаст (узбекский/русский) → вертикальные ролики премиум-качества
(Instagram Reels / YouTube Shorts; монтаж-первый, «тише и дороже»).
На рынке наша категория называется **agentic video editing** — см.
`research/MARKET-AGENTIC-EDITORS-2026.md`.

> ⚡ **Команды-загрузчики (одно слово от владельца):**
> - **`/build`** → сборка роликов: прочитай [`BUILD.md`](BUILD.md), режим Generator.
> - **`/engine`** → инженерия: движок, шрифты, баги, стиль — прочитай [`ENGINE.md`](ENGINE.md).
>   (старые имена `ZAVOD.md` / `/zakon` / `/fix` сняты.)
> 
## 🤖 РОУТЕР ДЛЯ АГЕНТА — первое, что читаешь

1. **Само-проверка:** `MODELS.md` §0 (зрение + tool-use). Не годишься → честно скажи владельцу, не начинай.
2. **Роль сессии ≠ бренд модели.** Читай [`research/factory/AGENT-ROLES.md`](research/factory/AGENT-ROLES.md)
   и строку **«Сессия»** в `STATUS.md`. Имя модели (Grok/Claude/…) **не** назначает роль.
3. **Кто ты в этой сессии?** (по STATUS / слову владельца)
   - **Generator** (сборка видео, и STATUS не на паузе) → [`START-HERE-GENERATOR.md`](START-HERE-GENERATOR.md).
   - **Research / Architect** (проект, харнесс, спеки) → [`START-HERE-ARCHITECT.md`](START-HERE-ARCHITECT.md).
   - **Lead** / полный агент / «не знаешь» → [`AGENTS.md`](AGENTS.md) + [`STATUS.md`](STATUS.md); при сомнении — один вопрос владельцу.
   - **Ночная смена / новый чат** → [`HANDOFF-NIGHT.md`](HANDOFF-NIGHT.md) + [`research/factory/NIGHT-HANDOFF-PROTOCOL.md`](research/factory/NIGHT-HANDOFF-PROTOCOL.md).
4. **Грабли:** [`GOTCHAS.md`](GOTCHAS.md) · **2-я личность (ошибки):** [`research/factory/CRITIC-PROTOCOL.md`](research/factory/CRITIC-PROTOCOL.md).
5. **Правда о текущем моменте — ТОЛЬКО `STATUS.md`** (одна страница).
6. **Владелец кинул идею на ходу** → [`IDEAS-INBOX.md`](IDEAS-INBOX.md) с честным вердиктом.
7. **Новое устройство** → протокол «Запуск с нуля» ниже.
8. ⚠️ **История, НЕ ToDo:** `archive/` — контекст, не вечный ярлык «ты = сборщик».

## Ветки проекта (владелец выбирает, агент рекомендует)

| # | Ветка | Вход |
|---|---|---|
| 1 | **Производство роликов** (роль Generator; сейчас пауза — см. STATUS) | `STATUS.md` → только если роль Generator: `START-HERE-GENERATOR.md` |
| 2 | **Движок и качество** (letter-build, whisperX, style-pass, мульти-формат) | `research/factory/HARNESS-REVIEW-2026-07-18.md` §4 |
| 3 | **Сервер/облако** (North Star: всё через Telegram с любой точки) | HARNESS-REVIEW §6 · `research/factory/VISION-TELEGRAM-FACTORY.md` |
| 4 | **Рынок и деньги** (конкуренты, лестница к инвестициям, продукт для UZ/CIS) | `research/COMPETITOR-CARDS-2026.md` · `research/MARKET-AGENTIC-EDITORS-2026.md` |
| 5 | **Школа владельца + стратегия моделей** | `research/AI-STACK-SCHOOL.md` · `MODELS.md` |

## Запуск с нуля (новое устройство, «ленивый» сценарий)

Агент делает САМ, владельца дёргает один раз:
1. Проверь железо (свободный диск ≥10 ГБ, ОЗУ, ОС); не можешь проверить — спроси.
2. Назови владельцу, что и сколько скачаешь (из `PORTABILITY.md`: tools ~400 МБ,
   node_modules ~500 МБ, whisper-кэш ~2.9 ГБ опционально, + сырьё с его машины)
   и спроси разрешение **одним сообщением**.
3. После «да» — ставь по `PORTABILITY.md`, проверь `bash scripts/preflight.sh`.
4. Скажи: «Пространство готово» + покажи 5 веток из таблицы выше с ОДНОЙ
   рекомендацией, что сейчас важнее (по `STATUS.md`).

## Материалы

- **Подкаст-источник:** https://youtu.be/PIPnRIrjKBM (`podcast/podcast.uz.vtt` — источник правды для титров)
- **Референсы стиля:** youtube.com/@OskarHartmannShorts (монтаж), Alisher Isaev (монтаж + речь)

## Ассеты и лицензии

| Ассет | Источник | Лицензия |
|---|---|---|
| Шрифты Montserrat EB / Bebas / Anton / Caveat | Google Fonts | OFL |
| Музыка `beds/*.mp3` | Mixkit | Mixkit Free |
| B-roll | Mixkit (`fetch_broll.py`) | free stock |

## Правила проекта (коротко; полностью — AGENTS.md)

1. ⛔ Генеративные ассеты запрещены (AI-видео/фото/иконки/шрифты) — только живой сток и человеческий дизайн.
2. Субтитры **D-Stack**, узбекская латиница, тайминги из `podcast.uz.vtt`; цифры — дословно из речи.
3. Хук в первые ~3 с · Q→A-карта · b-roll без повторов · свой трек на ролик.
4. Канон сборки: `python scripts/make_short.py NN`. Проверка кадров — глазами.
5. Одобрение mp4 владельцем = авто-доставка в Telegram.

## Структура

| Папка | Что |
|---|---|
| `style/` | DNA, font-samples, references |
| `podcast/` | HD + vtt + transcript |
| `shorts/` | mp4 + configs + publish |
| `scripts/` | make_short, delivery, bot… |
| `textengine/` | Remotion (титры, chapter-bar) |
| `research/` + `research/factory/` | рынок, конкуренты, планы, артефакты |
| `memory/` | короткие уроки/blind-spots |
| `delivery/` | пакеты для TG |

## Инструменты

`TOOLS.md`. Перед работой: `bash scripts/preflight.sh`.
Разбор URL: `python scripts/analyze_url.py <url>`.
