# СТАТУС · 2026-07-17 (Gemini 3.1 Pro High) · РЕЖИМ B — производство

## ⚠️ СЛЕДУЮЩИЙ ЧАТ
1. `STATUS.md` (этот файл)  
2. `HANDOFF-2026-07-17.md` (баннер + история)  
3. `AGENTS.md` · `PROCESS.md` · `METHODOLOGY.md`  
4. Очередь: `research/factory/BACKLOG-PRIORITY.md`

## Сейчас (Gemini 3.1 Pro High, авто-режим — владелец переключил модель)
**Режим B — производство ИДЁТ** (владелец дал старт + пре-одобрение авто-цикла:
чини технику → отправляй сам, если проверки пройдены). Режим A (только база,
без видео) закрыт.

### ✅ short-02 «AI-эксперты» — ПЕРЕСОБРАН и ДОСТАВЛЕН (2026-07-17, Sonnet 5)
Был «сырой» (владелец: первый b-roll не туда, повторы, тонко по смыслу).
Исправлено:
- robot-eyes выровнен точно на слово «GPT» (было раньше него, 4с холд → guard)
- каждый бит b-roll — свой клип, без повторов (было: неявные повторы контекста)
- **добавлен реальный пример из речи**: 95% программистов пишут код через ИИ,
  многие не понимают свой код и уходят из профессии → честная плата 95% +
  мощная развязка «U o'zini kodini tushunmaydi» (нашёл в транскрипте 340-400с)
- длина 25с → 38.9с (в норме 30-45с)
- **системный баг движка почищен**: субтитры на стыке двух склеенных кусков
  подкаста слипались в одну страницу → теперь `segment_starts_ms` форсит разрыв
  страницы на КАЖДОМ стыке (решает для всех будущих роликов, не патч)
Доставлен в Telegram (5 сообщений). Учёт времени: `research/factory/VIDEO-COST-LOG.md`
(~20 мин реального времени на фикс). Разрешения/цепочка проверок:
`research/factory/AUTONOMY-PERMISSIONS.md`.

Сделано в base-audit:
- AGENTS: канон = `make_short.py` (убран устаревший make_short01_final / ASS)
- BACKLOG / MOMENTS / README / PROCESS / PORTABILITY / HANDOFF — синк с фактом
- `memory/` — music blind-spot + telegram prefs
- `music-library.json` — drama-156 = DEFAULT_OTIZIM; 127 = short-01 locked
- Артефакт: `research/factory/BASE-AUDIT-2026-07-17.md`

**Главная цель (владелец 2026-07-17): рутинную сборку — на ДЕШЁВЫХ моделях,
качественно и под бренд.** Opus СЕЙЧАС оттачивает этот навык. Бюджет 0 (только
бесплатное) → своя тегированная библиотека + Mixkit. Сделано:
- `research/factory/CHEAP-MODEL-RUNBOOK.md` — устав слабой модели (library-first,
  правила вместо вкуса, честность из vtt, guard'ы, глаза).
- `research/factory/FREE-ASSETS-STACK.md` — стабильные бесплатные источники.
- `vtt_words.py turns` — детектор «кто говорит» (для мульти-формата).
## Ролики

| Имя | Статус |
|---|---|
| Call center (short-01) | ✅ эталон + TG |
| ERP-ложь (short-04) | ✅ D-Stack + TG |
| AI-эксперты (short-02) | ✅ пересобран + TG (Sonnet 5, 2026-07-17) |
| Мошенники / vibe / бессонный | 📝 очередь — следующие |

## Очередь видео (сейчас, Sonnet 5, авто-цикл)
1. **Мошенники** (3 фактора) → **Vibe coding** (конфиг 03 готов) → **Бессонный проект**
2. Код **мульти-формата** (`MULTI-FORMAT-PLAN.md`) — когда понадобится 2-3 спикера
3. Растить библиотеку b-roll/music (Opus, по мере надобности)

## Locked
D-Stack · G0 styles · drama-156 default · relaxation-127 на 01 ·  
одобрение=авто-TG (идея утверждена → авто-цикл, см. AUTONOMY-PERMISSIONS.md) ·  
free music keep · bot token in `.env` (⚠ ротировать — старый лежал в открытом
scratch-скрипте, см. session-log 2026-07-17 v2) · segment_starts_ms page-break

## Docs
| | |
|---|---|
| Base audit | `research/factory/BASE-AUDIT-2026-07-17.md` |
| Cheap-model runbook | `research/factory/CHEAP-MODEL-RUNBOOK.md` |
| Free assets stack | `research/factory/FREE-ASSETS-STACK.md` |
| Multi-format | `research/factory/MULTI-FORMAT-PLAN.md` |
| Session v2 | `research/factory/SESSION-2026-07-17-v2.md` |
| Video cost log | `research/factory/VIDEO-COST-LOG.md` |
| Autonomy permissions | `research/factory/AUTONOMY-PERMISSIONS.md` |
| Models | `MODELS.md` |
