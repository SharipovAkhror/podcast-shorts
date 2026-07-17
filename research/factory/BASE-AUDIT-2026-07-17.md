# BASE-AUDIT — синхронизация базы (без рендера)

**Дата:** 2026-07-17  
**Режим:** A — обработка базы / доки / GitHub. Видео не создавалось.

## Что было сломано в «правде» доков

| Проблема | Фикс |
|---|---|
| AGENTS: канон = `make_short01_final.py` + ASS-конвейер | → `make_short.py NN` + актуальная таблица скриптов |
| AGENTS: SHOWCASE-PLAN.md (файла нет) как приоритет | → эталон = short-01; ссылка убрана |
| AGENTS: снимок 2026-07-16 (short-04 15.7с v2) | → снимок 07-17: 01 эталон, 04 TG, 02 сырой, пауза |
| BACKLOG: P0 SUB/OUT «не сделано» | → done; очередь по именам |
| MOMENTS-FRESH: 04 «пересобрать», 02 «план» | → 04 TG; 02 сырой |
| README: старые чеклисты / tension music | → актуальный статус |
| PROCESS: «вопрос отправить?» | → A = авто-TG |
| PORTABILITY: старый манифест + make_short01 | → beds + make_short.py |
| `memory/*` упомянут, папки нет | → music + telegram prefs |
| music-library: все candidate, drama-156 без роли | → DEFAULT_OTIZIM + tags |
| HANDOFF-2026-07-17: устаревший баннер «субтитры НЕ ок» | → баннер base-audit |

## Что НЕ трогали (намеренно)

- Код рендера / конфиги 01–04  
- short-02.mp4 (сырой — ждёт Sonnet)  
- Deep-разборы референсов (низкий ROI на паузе)  
- TG progress map (P1 product, design only)

## DoD базы (эта сессия)

- [x] Один канон в AGENTS/README/PORTABILITY  
- [x] STATUS + BACKLOG + MOMENTS согласованы  
- [x] memory/ + music tags  
- [x] Handoff не врёт про P0  
- [ ] Push на GitHub (после commit)

## Следующий шаг владельцу

| | |
|---|---|
| **A** | Ещё база (укажи что) |
| **B** | «Готово» → видео (Sonnet 5, фикс AI-экспертов) |
| **C** | Push + стоп |
