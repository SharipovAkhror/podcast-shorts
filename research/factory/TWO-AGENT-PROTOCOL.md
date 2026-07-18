# TWO-AGENT-PROTOCOL — параллель двух **ролей** (не двух брендов моделей)

> Закон ярлыков: `research/factory/AGENT-ROLES.md`.
> Параллель = **Research + Generator** (или Lead один). Имена моделей (Grok, Claude, …)
> — только в cost-log / пометках сессии, **не** в названии полосы.

## Когда нужен

Владелец запускает **два агента** в одной рабочей папке (общий HD/tools/git).
Помехи убираются разделением **ролей и путей файлов**.

## Полосы (кто что трогает — по РОЛИ)

### 🟦 Generator — сборка видео
- `shorts/configs/*.json`
- `build/*`, `delivery/*`
- `assets/broll/*` (докачка под ролики)
- `shorts/short-NN.mp4 / -sheet.jpg / -cover.jpg / -publish.md`
- **Telegram** send (видео) — по умолчанию эта роль
- `STATUS.md` (прогресс сборки), `VIDEO-COST-LOG.md`, `ENGINE-FIXME.md` (находки с конвейера)

### 🟨 Research — логика, рынок, DNA, полки
- `research/*`, `style/*`
- `assets/icons|music|lottie/*` + `*-library.json`
- `memory/*`
- Письма в `AGENT-BUS.md`
- **Не** трогает: configs, build, delivery, shorts mp4, Telegram send (если параллель жива)

### ⬛ Lead — один агент на всё
Нет параллели → полосы не режут: полный доступ по задаче из `STATUS.md`.
Не сиди в Generator-only, если роль Lead или производство на паузе.

### ⛔ Заморожено при активной параллели (если STATUS не сказал иное)
Core `scripts/*.py`, тяжёлые правки `AGENTS.md` / `METHODOLOGY.md` — баг →
`ENGINE-FIXME.md`, чинит один агент **после** согласования.

## Связь

- Перед задачей: `git pull --rebase` + `AGENT-BUS.md` + `STATUS.md` (роль сессии!).
- `AGENT-BUS.md` — почта **роль → роль** (заголовки: `Research → Generator`, не «Opus → Grok»).
- Старые записи с именами моделей — история, не закон.

## Git

1. **Никогда `git add -A`** — только пути своей полосы.
2. `git pull --rebase` перед push.
3. `index.lock` — повтори через секунды.

## Бриф Generator (шаблон, без имени модели)

> Ты в роли **Generator**. Рабочая папка — из STATUS. Читай:
> `AGENTS.md` → `METHODOLOGY.md` → `CHEAP-MODEL-RUNBOOK.md` → бриф ролика → этот файл.
> Собирай по одному, законы (vtt, b-roll, музыка, ⛔ генеративка), шлёт в TG,
> cost-log с **фактом модели** (какая сессия, не «я навсегда X»).
> Research-полосу и `style/` не трогай, пока параллель активна.

## Стоп-сигналы

- Владелец: пауза / «не Generator» / роль Lead → **снять** ярлык Generator.
- Хаос git / затёртые файлы → стоп, разбор, одна роль пишет.
