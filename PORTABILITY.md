# PORTABILITY.md — перенос проекта на другую машину

**Проблема:** репозиторий в git — это только «мозг» проекта (скрипты, DNA, планы).
«Руки» (инструменты) и «сырьё» (видео, музыка) живут локально и после `git clone`
конвейер НЕ работает. Этот файл — план переноса.

## Что где живёт

| Слой | Что | В git? | Размер | Как получить на новой машине |
|---|---|---|---|---|
| Мозг | скрипты, DNA, планы, deep-*, шрифты, иконки | ✅ | ~15 МБ | `git clone` |
| Руки | ffmpeg 8.x + deno (`tools/`) | ❌ | ~400 МБ | скачать: gyan.dev/ffmpeg, github.com/denoland/deno → `tools/` |
| Руки | pip-пакеты | ❌ | — | `pip install -r requirements.txt` |
| Руки | Node-зависимости (`textengine/node_modules`) | ❌ | ~500 МБ | `cd textengine && npm install` |
| Руки | Whisper large-v3 (кэш HF) | ❌ | ~2.9 ГБ | скачается сам при первом `transcribe.py` |
| Ключи | `.env` (GEMINI_API_KEY, потом HF_TOKEN) | ❌ | 1 КБ | создать по SETUP-GEMINI.md |
| Сырьё | `podcast/*.mp4` (исходники эпизодов) | ❌ | ГБ | перенести с машины владельца / переskачать |
| Сырьё | `assets/music/*.mp3`, `assets/sfx/*.mp3`, `assets/broll/*.mp4` | ❌ (*.mp3 в gitignore) | ~50 МБ | см. «Манифест ассетов» ниже |
| Артефакты | `shorts/*.mp4`, contact sheets | ❌ | — | пересобрать каноном |

## Манифест ассетов (без них канон short-01 не соберётся)

```
assets/music/motivational-1.mp3      (Mixkit)
assets/sfx/click.mp3                 (Mixkit)
assets/sfx/typing.mp3                (Mixkit)
assets/sfx/whoosh.mp3                (Mixkit)
assets/broll/callcenter-male.mp4     (сток)
assets/broll/typing-modern.mp4       (сток)
podcast/pilot01-raw.mp4              (исходник эпизода)
podcast/pilot01-aligned.json         (в git ✅)
```

## План переноса (сейчас, вручную — терпимо)

1. `git clone` + `pip install -r requirements.txt`.
2. Скачать ffmpeg/deno в `tools/` (пути проверит `bash scripts/preflight.sh`).
3. Зазиповать с машины владельца: `assets/music`, `assets/sfx`, `assets/broll`,
   `podcast/` → перенести (флешка / Google Drive).
4. Создать `.env` (ключ Gemini — SETUP-GEMINI.md).
5. `bash scripts/preflight.sh` → всё зелёное → `python scripts/make_short01_final.py`.

## План на будущее (когда перенос станет частым)

- [ ] `setup.ps1`: сам качает ffmpeg/deno по пинованным URL, ставит pip/npm-зависимости.
- [ ] Ассеты — в приватную папку Google Drive «podcast-shorts-assets», в репо —
  `assets/MANIFEST.txt` со ссылкой и списком файлов+источников (лицензии Mixkit требуют
  хранить след, откуда файл).
- [ ] Тяжёлое сырьё (эпизоды) — не переносить: `cloud_decode.py` умеет анализ по URL,
  а нарезку фрагмента можно делать на машине монтажа.
- [ ] ffmpeg в скриптах — один путь в одном месте (сейчас захардкожен в 3+ скриптах;
  вынести в `scripts/_paths.py`).
