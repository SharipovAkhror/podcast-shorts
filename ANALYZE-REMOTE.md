# Анализ референсов на другом устройстве (без монтажа)

**Цель:** обогащать `style/references/deep-*.md` (Оскар, Исаев, DOAC, Modern Wisdom…)  
по YouTube-ссылкам. Монтаж и ffmpeg — только на основной машине.

## Что нужно на «лёгком» устройстве

| Нужно | Не нужно |
|---|---|
| git + Python 3.11+ | ffmpeg, deno, whisper |
| `pip install httpx` | yt-dlp, b-roll, музыка |
| `.env` с `GEMINI_API_KEY` | полное видео подкаста |

```bash
git clone https://github.com/SharipovAkhror/podcast-shorts.git
cd podcast-shorts
python -m pip install httpx
copy .env.example .env   # или cp на Mac/Linux
# вписать GEMINI_API_KEY с https://aistudio.google.com/apikey
```

## Одна команда: ссылка → разбор

```bash
python scripts/analyze_url.py "https://www.youtube.com/shorts/XXXX"
```

Файл появится: `style/references/deep-XXXX.md`

Если free-лимит flash (≈20/день) кончился:

```bash
python scripts/analyze_url.py "URL" --model gemini-3.1-flash-lite-preview
```

Промпт по умолчанию: `style/references/analysis-prompt-v2.txt` (жёсткий покадровый).

## Как «привязать» к базе

1. На лёгком устройстве: анализ → `git add style/references/deep-*.md` → commit → **push**
2. На машине монтажа: `git pull` — разборы уже в репо, монтаж читает их из `style/references/`

Имена файлов = id ролика → не пересекаются, удобно мержить.

### Шаблон коммита с лёгкого устройства

```bash
git add style/references/deep-*.md
git commit -m "deep: +Oskar/Isaev/… short analyses"
git push
```

## Instagram

Gemini **не** открывает `instagram.com/...` как видео по URL.

| Способ | Как |
|---|---|
| A (лучше) | Тот же контент / похожий на YouTube Shorts → `analyze_url.py` |
| B | Скриншоты 4–8 ключевых кадров → `python scripts/ask_gemini.py --prompt-file style/references/analysis-prompt-v2.txt --out style/references/deep-ig-<slug>.md` и в промпт/чат опиши что на экране (или допиши поддержку картинок позже) |
| C | Скачать IG-ролик вручную на телефоне → на машине монтажа разобрать (там ffmpeg) |

## Что анализировать (приоритет)

См. `style/research/calm-reelsmakers.md` и `AGENTS.md` §research:

1. Оскар Хартманн — свежие shorts (ещё нет `deep-<id>.md`)
2. Alisher Isaev — shorts / куски
3. DOAC / Modern Wisdom — спокойный premium
4. Любой ролик «текст как design» по твоим скринам

Список уже разобранных: файлы `style/references/deep-*.md` (не дублируй id).

## Лимиты

- Free Gemini flash ≈ **20 запросов/день** (модель `gemini-3-flash-preview`)
- Запасная: `gemini-3.1-flash-lite-preview`
- GCP $300 — только с согласия владельца, массово

## Не коммить

- `.env` (секреты)
- `*.mp4` / `*.mp3` / `tools/` — и так в `.gitignore`
- Только markdown-разборы и правки планов

## Связь с AGENTS.md

Полный системный промпт: `AGENTS.md`.  
На лёгком устройстве достаточно: **ANALYZE-REMOTE.md** + `analyze_url.py` + ключ.
