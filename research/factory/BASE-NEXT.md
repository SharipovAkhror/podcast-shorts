# BASE-NEXT — что улучшать в базе (без рендера роликов)

**Дата:** 2026-07-17  
**Источник:** BACKLOG + код + VTT + research (TG / captions)

---

## 0. Уже сделано по базе (не трогать)

| | |
|---|---|
| BASE-1 | Синк AGENTS / STATUS / README / PROCESS / handoff |
| BASE-2 | `memory/` (music + telegram) |
| BASE-3 | music-library tags, drama-156 default |
| MF-1 | MULTI-FORMAT-PLAN (дизайн) |
| SUB/OUT/COV/TG-2 | эталон 01 + delivery 5 msg |

Локальный коммит base-audit: `9e14609` — **ещё не push**.

---

## 1. Очередь улучшения БАЗЫ (приоритет)

### 🟢 Можно сейчас (Opus / docs+thin code, без full render)

| # | ID | Задача | Зачем | DoD |
|---|---|---|---|---|
| 1 | **PUSH** | `git push` base-audit | GitHub = правда для следующего агента | origin = HEAD |
| 2 | **CTX-1** | Slim context pack | Новый чат/субагент не жрёт 50 КБ AGENTS | `context/AGENT-SLIM.md` ≤1 экран: законы + канон-команда + «куда STATUS» |
| 3 | **MF-2a** | Парсер `>>` → draft spans | 318× `&gt;&gt;` в `podcast.uz.vtt`; сейчас **выкидываются** | CLI: `vtt_words.py speakers …` → JSON смен (время), без A/B ID |
| 4 | **MF-2b** | Спека + пример конфига | Sonnet не гадает | `configs/_example-podcast-2.json` + 10 строк в METHODOLOGY |
| 5 | **TG-1a** | Спека progress edit | 5 msg ок; progress map ещё design | 1 status-msg · `editMessageText` · throttle ≥1–2с · stages list |
| 6 | **PORT-1** | Манифест ассетов | Новая машина | `assets/MANIFEST.md` (beds, sfx, broll keys, fonts) — без бинарников |

### 🟡 Нужен владелец (ухо / ключ / «готово»)

| # | ID | Задача | Что от тебя |
|---|---|---|---|
| 7 | **LIB-1** | Слух полки music | В `beds/previews/` 4 трека — теги ok/reject (одной строкой) |
| 8 | **DIA-1** | HF_TOKEN (опц.) | Только если `>>` мало / 3 спикера путаются → pyannote |
| 9 | **VIDEO** | Сигнал «готово» | Переключение на Sonnet → фикс 02 + MF-2 code |

### 🔴 Не сейчас (North Star / после конвейера)

| ID | Задача |
|---|---|
| **TG-3** | URL → фабрика (download+vtt+moments в боте) |
| **TG-1 full** | live % во время make_short (нужен hook в pipeline) |
| **REF-*** | Добить REFERENCE-PLAN (ROI низкий, пока фабрика крутится) |
| **AI-broll / платный сток** | Бюджет 0 |

---

## 2. Что изучили (факты)

### Мульти-формат / спикеры
- В `podcast.uz.vtt` **318** маркеров `&gt;&gt;` (= смена говорящего).
- `parse_words` / `build_cut_words` их **дропают** как junk (`&gt;|&lt;|…`) — сигнал есть, API нет.
- `>>` = только **граница смены**, не имя. A/B — руками по 1–2 кадрам или позже pyannote.
- `make_short.py`: один `face_crop_x` на весь ролик — bottleneck short-02+.
- Дизайн MF-1 достаточен; **дыра базы** = нет dry-run парсера и example config.

### Telegram progress
- Best practice: **одно** status-сообщение + `editMessageText` (не 15 bubble).
- Не спамить edit чаще ~1–2 с; video/photo нельзя «превратить» в progress — progress = text-only msg.
- Наш бот уже delivery; progress map = отдельный слой до send.

### Контекст агентов
- AGENTS раздут историей + snapshot — для субагентов нужен **slim pack** (progressive disclosure уже в STATUS, но нет `context/`).

### Музыка
- Tags в JSON есть; **previews/** = 4 файла (не вся полка) — ear-check владельца остаётся open.

---

## 3. Рекомендуемый порядок (база)

```
PUSH → CTX-1 (slim) → MF-2a (>> parser dry-run) → MF-2b (example config)
     → TG-1a (спека edit) → PORT-1 (manifest)
     → [владелец: LIB-1 ухо] → стоп / «готово» к видео
```

Оценка: ~1 сессия docs+thin code, без Remotion full render.

---

## 4. Связь с видео (не путать)

| База | Видео (Sonnet + «готово») |
|---|---|
| parser `>>`, slim pack, TG design | фикс AI-экспертов |
| example podcast-2 config | `make_short` per-speaker crop |
| music tags | мошенники → vibe → бессонный |
