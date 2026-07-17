# BACKLOG PRIORITY · 2026-07-17 (sync: base-audit)

Источник правды по статусу роликов: **`STATUS.md`**.  
Этот файл — очередь задач (не дублировать историю handoff).

## Сейчас · база (без рендера)

**Детальный план + research:** `research/factory/BASE-NEXT.md`

| ID | Задача | Статус |
|---|---|---|
| BASE-1 | Синк AGENTS / PROCESS / README / backlog / moments | ✅ 2026-07-17 base |
| BASE-2 | `memory/` уроки (music blind-spot, delivery prefs) | ✅ |
| BASE-3 | Music shelf: дефолт drama-156 + теги в library | ✅ tags; **LIB-1 ухо** — open |
| MF-1 | MULTI-FORMAT-PLAN дизайн | ✅ дизайн готов |
| MF-2 | Реализация speaker_spans / per-crop | ⏸ код на Sonnet; **MF-2a parser** можно сейчас |
| PUSH | push на GitHub (commit 54cc229) | ✅ 2026-07-17 v2 |
| CTX-1 | Slim context pack для агентов | 📝 next |
| TG-1a | Спека progress `editMessageText` | 📝 next |
| PORT-1 | `assets/MANIFEST.md` | 📝 next |

## Очередь видео (по ИМЕНАМ, не номерам)

| # | Имя | Файл/id | Статус | DoD |
|---|---|---|---|---|
| 1 | ERP-ложь | short-04 | ✅ доставлен TG | — |
| 2 | AI-эксперты | short-02 | ✅ доставлен TG | пересобран 2026-07-17 (Sonnet 5) |
| 3 | Мошенники | moment 09 | 📝 план — конфига нет | 3 фактора, D-Stack, vtt |
| 4 | Vibe coding | short-03 | ✅ доставлен TG | доведён до канона 2026-07-17 (Sonnet 5) |
| 5 | Бессонный проект | short-07 | 📝 план | эмоция, face-first |

## P1 · продукт (не блокер рендера)

| ID | Задача | Статус |
|---|---|---|
| TG-1 | Telegram progress map (1–3 msg, edit in place) | design: VISION-TELEGRAM-FACTORY |
| TG-2 | POST one-tap copy + 5 msg delivery | ✅ 2026-07-17 |
| COV-1 | Обложки sample-B/C + cover в конфиге | ✅ factory_covers.py |
| OUT-1/2 | Плавный outro + YT-карточка | ✅ outro_card.py + xfade |
| SUB-1/2 | D-Stack + unified stroke | ✅ эталон short-01 |

## P2 · North Star

| ID | Задача |
|---|---|
| TG-3 | URL → pipeline (design first, thin MVP later) |
| CTX-1 | Slim context packs for subagents |
| LIB-1 | Music beds: owner ear-check shelf (previews/) |
| DIA-1 | pyannote / HF_TOKEN when needed |

## Done (не трогать без причины)

- `make_short.py` pipeline · pack_delivery · telegram send  
- G0 styles lock · PROCESS · METHODOLOGY D-Stack  
- short-01 эталон · short-04 ERP delivered  
- Engine: music2/switch (optional), `Nx` plates, cover block, yt_url in LINKS  
