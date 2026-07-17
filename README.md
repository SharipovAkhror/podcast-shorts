# Podcast Shorts — ReelArchitect

> 🤖 **Агентам: порядок чтения ДО первого действия:**
> **0) [STATUS.md](STATUS.md)** — где мы сейчас  
> **1) [HANDOFF-2026-07-17.md](HANDOFF-2026-07-17.md)** · **2) [AGENTS.md](AGENTS.md)** · **3) [PROCESS.md](PROCESS.md)** · **4) [METHODOLOGY.md](METHODOLOGY.md)**  
> `HANDOFF-NEXT-CHAT.md` — история short-01 (баги stroke/kinetic), не актуальная очередь.

Превращаем узбекский подкаст (~45 мин) в Instagram Reels / YouTube Shorts
премиум-качества (монтаж-первый: голос = саундтрек, «тише и дороже»).

**Сейчас:** short-01 = эталон · short-04 «ERP-ложь» доставлен · short-02 сырой ·  
**видео на паузе** (база/доки/мульти-формат). Рендер — по «готово» + Sonnet 5.

## Материалы

- **Подкаст:** https://youtu.be/PIPnRIrjKBM
- **Референсы стиля:** youtube.com/@OskarHartmannShorts (монтаж), Alisher Isaev (монтаж + речь)

## Ассеты и лицензии

| Ассет | Источник | Лицензия |
|---|---|---|
| Шрифт Montserrat ExtraBold / Bebas / Anton / Caveat | Google Fonts | OFL |
| Музыка дефолт: `beds/drama-156.mp3` | Mixkit | Mixkit Free |
| short-01 music: `beds/relaxation-127.mp3` | Mixkit | Mixkit Free |
| B-roll | Mixkit (через `fetch_broll.py`; Pexels CF) | free stock |

## Правила проекта (коротко)

1. Только реальный B-roll (Mixkit/Pexels…) — **никакого AI-видео**.
2. Субтитры — **D-Stack**, узбекская латиница, из `podcast.uz.vtt`.
3. Хук 2–3 с · face-first · честность цифр · outro YT-карточка.
4. Канон: `python scripts/make_short.py NN`.
5. Одобрение mp4 = авто-Telegram. Музыку не подбирать вслепую.

## Структура

| Папка | Что |
|---|---|
| `style/` | DNA, font-samples, references |
| `podcast/` | HD + vtt + transcript |
| `shorts/` | mp4 + configs + publish |
| `scripts/` | make_short, delivery, bot… |
| `textengine/` | Remotion D-Stack |
| `research/factory/` | PROCESS-артефакты, moments, multi-format |
| `memory/` | короткие уроки |
| `delivery/` | пакеты для TG |

## Статус (детали → STATUS.md)

- [x] Конвейер `make_short.py` + D-Stack + YT outro
- [x] short-01 эталон + delivery TG
- [x] short-04 ERP-ложь + delivery TG
- [ ] short-02 AI-эксперты — фикс (не слать)
- [ ] Мульти-формат: код speaker_spans (дизайн готов)
- [ ] Очередь: мошенники → vibe coding → бессонный

## Инструменты

**TOOLS.md**. Перед работой: `bash scripts/preflight.sh`.  
Разбор URL: `bash scripts/analyze-url.sh <url>` / `python scripts/analyze_url.py`.
