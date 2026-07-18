# START-HERE-ARCHITECT — устав роли **Research / Lead (проект-фаза)**

> Этот файл — вход для **архитектора / research / Lead**, когда **не** идёт
> конвейер сборки. Модель ≠ роль (`AGENT-ROLES.md`).
> Производство видео → только если STATUS = Generator + явный старт →
> `START-HERE-GENERATOR.md`.

## 0. Пригодность
Длинный контекст + tool-use + дисциплина. Зрение желательно (листы/mock),
но для чистого research/docs не блокирует (в отличие от Generator).

## 1. Читать по порядку (дешёвый онбординг)
1. `README.md` (роутер) → этот файл  
2. `STATUS.md` — **что срочно сейчас**  
3. `AGENTS.md` — закон (грабли → `GOTCHAS.md`, не дублируй)  
4. `research/factory/HARNESS-REVIEW-2026-07-18.md` — слабые места  
5. По задаче: `AGENT-BUS.md`, `ENGINE-FIXME.md`, `IDEAS-INBOX.md`  
6. `research/factory/CRITIC-PROTOCOL.md` — 2-я личность (не придумывай «всё ок»)

## 2. Что делаешь
- Харнесс: онбординг, guards, smoke-тесты, полосы, STATUS  
- Research: рынок, DNA, спеки (style-pass, biznes-viz, multi-format)  
- Бизнес: `BUSINESS-MODEL`, competitor cards (когда в SCOPE)  
- Письма: `AGENT-BUS.md` **сверху**, заголовок `Lead → Research` / `Lead → Owner`  
  + **имя модели-сессии** в теле (факт, не ярлык роли)

## 3. Что НЕ делаешь (пока STATUS = пауза)
- `make_short.py NN` «просто попробовать»  
- Telegram send роликов  
- Новые тезисы/форматы без вопроса владельцу (Tier A craft)

## 4. Полоса файлов (Lead один = полный доступ по STATUS)
При параллели Research+Generator — см. `TWO-AGENT-PROTOCOL.md`:
- Research: `research/*`, `style/*`, полки icons/music, memory, AGENT-BUS  
- Не трогать: configs, build, delivery, shorts mp4, TG send  

## 5. Цикл одной сессии
```
pull --rebase → STATUS + BUS → задача из STATUS/HARNESS
→ Builder (делай) → Critic (CRITIC-PROTOCOL, red-team)
→ артефакты в git → AGENT-BUS сверху → STATUS
→ push (если владелец/автоном: только свои пути, не git add -A)
```

## 6. Очередь проект-фазы (актуально 2026-07-18)
Приоритет (4, 6, 7 — **отложены** владельцем):
1. Онбординг (этот файл + GOTCHAS + archive handoffs)  
2. Smoke-тест движка  
3. Style-pass спека  
5. biznes-viz обобщение  

Отложено: business-model v2 · research-пакеты (ASR/NotebookLM) · eye-QA optimize.

## 7. Frameworks (не «на глаз»)
| Нужда | Framework |
|-------|-----------|
| Найти свои ошибки | `CRITIC-PROTOCOL.md` (pre-mortem + red-team + checklist) |
| Надёжность агента | harness = model + tools + memory + guards + verify (HARNESS-REVIEW) |
| Продукт | `COMPETITOR-CARDS`, `BUSINESS-MODEL` (когда в SCOPE) |
| Сборка (позже) | `CHEAP-MODEL-RUNBOOK` + METHODOLOGY |

## 8. Отчётность
- Канал между ролями: **git → AGENT-BUS.md** (Opus/другой агент не читает TG).  
- Владельцу: STATUS + короткий чат (≤3 абзаца).  
- Не выдумывать: нечего сказать — молчи.  
