# Облачный анализ / расшифровка (YouTube + Instagram)

**Инструмент:** `scripts/cloud_decode.py`  
**Облако:** Google Gemini API (`GEMINI_API_KEY` в `.env`)  
**Монтаж (ffmpeg) на этом устройстве не нужен.**

## Что умеет (честно)

| Источник | Расшифровка речи | Разбор монтажа (deep) | Как |
|---|---|---|---|
| **YouTube** (watch / shorts) | ✅ | ✅ | Gemini смотрит **по ссылке**, скачивать не обязательно |
| **Instagram** (reel / post) | ✅ | ✅ | Скачивание **yt-dlp** → загрузка в Gemini Files → разбор |
| **Локальный файл** `.mp4` | ✅ | ✅ | Сразу upload в Gemini Files |

Instagram **не** открывается «по ссылке внутри Gemini» — нужен шаг скачивания (облако всё равно делает расшифровку/разбор).

## Установка на лёгком устройстве

```bash
git pull   # или clone
python -m pip install httpx yt-dlp
# .env с GEMINI_API_KEY (aistudio.google.com/apikey)
```

Опционально для упрямого IG/YouTube: Chrome + deno (как на машине монтажа), cookies.

## Команды

```bash
# YouTube: расшифровка + deep-разбор
python scripts/cloud_decode.py --url "https://www.youtube.com/shorts/XXXX" --mode both

# Только текст речи
python scripts/cloud_decode.py --url "https://youtu.be/XXXX" --mode transcript

# Только монтажный разбор (промпт v2)
python scripts/cloud_decode.py --url "https://youtu.be/XXXX" --mode analyze

# Instagram Reel
python scripts/cloud_decode.py --url "https://www.instagram.com/reel/XXXX/" --mode both

# Уже скачанный файл (если IG не качается)
python scripts/cloud_decode.py --file path/to/reel.mp4 --mode both

# Лимит free flash кончился
python scripts/cloud_decode.py --url "URL" --mode both --model gemini-3.1-flash-lite-preview
```

### Куда пишутся файлы

| Режим | Файл |
|---|---|
| transcript | `style/references/transcript-<id>.md` |
| analyze | `style/references/deep-<id>.md` |

## Синхронизация с машиной монтажа

```bash
git add style/references/transcript-*.md style/references/deep-*.md
git commit -m "cloud: transcript+deep <id>"
git push
```

На ПК монтажа: `git pull`.

## Если Instagram не скачивается

1. В приложении IG: «Сохранить» / шаринг в файлы (или сторонний saver).
2. Скопировать `.mp4` на устройство.
3. `python scripts/cloud_decode.py --file твой.mp4 --mode both --tag ig-slug`

Или закрыть Chrome и:

```bash
python -m yt_dlp --cookies-from-browser chrome "https://www.instagram.com/reel/XXXX/"
```

## Лимиты

- Free Gemini ≈ 20 req/день на flash-preview → `both` = 2 запроса на ролик.
- Запасная модель: `gemini-3.1-flash-lite-preview`.
- Файл для upload: старайся < 100 MB (флаг yt-dlp уже режет).

## Старые команды (ещё работают)

```bash
python scripts/analyze_url.py "https://youtube.com/shorts/XXXX"   # только deep, только YT
python scripts/ask_gemini.py --url URL --prompt-file … --out …
```

**Рекомендуется новый:** `cloud_decode.py` — один вход для YT + IG + файла, transcript + analyze.
