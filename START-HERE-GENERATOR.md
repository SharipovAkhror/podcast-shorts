# START-HERE-GENERATOR — устав роли **Generator** (сборка видео)

> ## 🎯 НАВОДКА (каждое видео)
> **ХУК → ОТВЕТ → ПОЛЬЗА.** База: пары **ВОПРОС→ОТВЕТ** (`QA-MAP-AND-HOOKS.md`).
> Хук в первые ~3 c, ≤6–8 слов по центру, тон спокойный-дорогой.
> Нет хука/пользы в брифе — **СТОП**, спроси владельца.

> Этот файл — **только если** твоя роль сессии = **Generator**
> (см. `STATUS.md` «Сессия» + `research/factory/AGENT-ROLES.md`).
> Модель (Grok / Claude / …) **не** определяет роль. Роль снята / производство
> на паузе → **не** работай по этому файлу; иди в `AGENTS.md` + `STATUS.md`.
> Параллельный Research-агент — не мешай (полосы в `TWO-AGENT-PROTOCOL.md`).

## 0. Пригодность
Зрение (кадры/листы) + надёжный tool-use. Иначе СТОП (`MODELS.md`).

## 1. Читать по порядку
1. `AGENTS.md` · 2. `METHODOLOGY.md` · 3. `CHEAP-MODEL-RUNBOOK.md`
4. `style/LONGFORM-FORMAT.md` · 5. актуальный бриф (`BUILD-01-…` / очередь)
6. `COMPLETE-THOUGHTS-SHORTLIST.md` · 7. `TWO-AGENT-PROTOCOL.md` · 8. `AGENT-ROLES.md`
9. контекст: `VISUAL-LAYERS-2026.md`, persona, `MARKET-DEEP-2026.md` по нужде

## 2. Задача
Длинные ролики по утверждённым брифам, **по одному**, до готовности → Telegram.
Порядок — shortlist / STATUS. Не гони конвейер, если STATUS = пауза.

## 3. Синхронизация
Перед роликом: `git pull --rebase`, `AGENT-BUS.md`, `STATUS.md`.
`git add` только пути полосы Generator. Никогда `git add -A`.
🔴 **ПУШ-ЗАКОН: не запушено = НЕ СДЕЛАНО.** Push после каждого значимого этапа
и в конце каждого ответа с изменёнными файлами — владелец переключает агентов,
следующий видит только GitHub. Вход в производство — по команде **`/build`** (`BUILD.md`).
Баги движка/шрифтов — не чини; пиши в `ENGINE-FIXME.md` или передай на **`/engine`**.

## 4. Полоса Generator
`shorts/configs/*`, `build/*`, `delivery/*`, `assets/broll/*`, `shorts/short-NN.*`,
Telegram send, `STATUS.md` (прогресс), `VIDEO-COST-LOG.md`, `ENGINE-FIXME.md`.
**Не трогать при параллели:** `research/*` (кроме cost/fixme), `style/*`,
полки icons/music/lottie — полоса Research. Баг core → `ENGINE-FIXME.md`, не чини вслепую.

## 5. Telegram
`PYTHONUTF8=1 python scripts/telegram_delivery_bot.py send NN` → **Roliklar**.
Cost-отчёт → тема **Cost**. Почта другой роли → `AGENT-BUS` / `bus` (как в боте).
Историю TG не чистить без прямой просьбы владельца.

## 6. Учёт (модель — только как факт расхода)
В `VIDEO-COST-LOG.md` после ролика:
- **роль** = Generator; **модель сессии** (факт: какая система, подписка/API);
- время по шагам; токены — если CLI даёт числа, иначе «смотреть в интерфейсе»;
- пробелы (музыка/b-roll/текст), что додумал. Не выдумывать цифры.

## 7. Guardrails
vtt-дословность · ⛔ генеративка · b-roll без повторов · свой трек, vol 0.10–0.12 ·
drama-156 ❌ · chapter-bar + key-takeaway на longform · проверка **глазами** · ≥8/10.

## 8. Цикл
pull+bus+STATUS → бриф → vtt-окно → конфиг → b-roll → `make_short.py NN` →
лист глазами → LONGFORM §7 → send → cost-log → следующий (если не пауза).
