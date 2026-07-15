# TOOLS.md — все инструменты проекта

**Правило для агента: перед началом работы запусти `bash scripts/preflight.sh` —
он проверит всё из этого списка и скажет, чего не хватает. Сначала проверка — потом работа.**

## Локальные (скачиваются, живут в проекте или в системе)

| Инструмент | Зачем | Откуда | Проверка |
|---|---|---|---|
| Python 3.14+ | запуск всех скриптов | python.org / MS Store | `python --version` |
| ffmpeg 8.x | нарезка, рендер, субтитры, кадры | gyan.dev/ffmpeg/builds → `tools/` | `tools/ffmpeg-*/bin/ffmpeg.exe -version` |
| yt-dlp (pip) | скачивание видео/субтитров с YouTube | `pip install yt-dlp` | `python -m yt_dlp --version` |
| deno | JS-движок: без него YouTube блокирует yt-dlp | github.com/denoland/deno/releases → `tools/deno/` | `tools/deno/deno.exe --version` |
| faster-whisper (pip) | пословные тайминги узбекской речи (CPU) | `pip install faster-whisper` | `python -c "import faster_whisper"` |
| fonttools (pip) | нарезка вариативных шрифтов | `pip install fonttools` | `python -c "import fontTools"` |
| Шрифты Montserrat EB/Black, Caveat Bold | типографика видео | в репозитории `assets/fonts/` | preflight |
| Иконки Fluent 3D (6 шт) | графические сцены (пока не используются) | в репозитории `assets/icons/` | preflight |
| Музыка/SFX Mixkit | подложка, вуши, тики | mixkit.co (без регистрации) → `assets/music`, `assets/sfx` | preflight |

## Облачные (ключи/аккаунты)

| Сервис | Зачем | Лимиты | Где ключ |
|---|---|---|---|
| Gemini API | «глаза»: смотрит YouTube по ссылке (кадры+звук), покадровые разборы | free: ~20/день (gemini-3-flash-preview), запасная 3.1-flash-lite; GCP $300 в резерве у владельца | `.env` → GEMINI_API_KEY (не в git!) |
| GitHub (gh CLI) | репозиторий SharipovAkhror/podcast-shorts | — | уже залогинен на машине владельца |
| Mixkit / Google Fonts / Fluent emoji | бесплатные ассеты | без ключей | — |

## Сток и графика без ключей (проверено 2026-07-16)

| Источник | Что даёт | Как | Статус |
|---|---|---|---|
| **Mixkit** | видео-b-roll 720p, free license | `python scripts/fetch_broll.py search/thumbs/get` (curl + браузерный UA; поиск = `/free-stock-video/<query-через-дефис>/`) | ✅ рабочий, основной |
| **Iconify API** | 200k+ SVG-иконок, сразу в нашем золоте | `api.iconify.design/<set>/<name>.svg?color=%23E8C84A&height=512`, поиск `/search?query=` | ✅ рабочий |
| **Fluent Emoji 3D** | полноразмерные 3D-иконки PNG (MIT) | `raw.githubusercontent.com/microsoft/fluentui-emoji/main/assets/<Name>/3D/<name>_3d.png` | ✅ рабочий, 16 шт скачано |
| **Openverse API** | CC-фото | `api.openverse.org/v1/images/?q=...` (без ключа) | ✅ отвечает, для Ken Burns-статики |
| Pexels / Pixabay | видео 4K | API-ключ так и не получен; сайт закрыт Cloudflare (403) | ❌ отложено |
| Coverr | видео | поиск подсовывает платные iStock-превью | ❌ отбраковано |
| 3dicons.co | 3D-иконки CC0 | в открытом CDN только 200px превью | ⚠️ только мелкие акценты |

Каждый скачанный клип логируется в `assets/broll-library.json` (источник, лицензия,
теги, длительность) — библиотека копится, повторно не качаем.

## Готовые команды-обёртки

- **«Кинул ссылку — получил покадровый разбор»:** `bash scripts/analyze-url.sh <youtube-url>`
  → Gemini смотрит ролик целиком и пишет разбор в `style/references/deep-<id>.md`. Скачивание не нужно.
- **Проверка окружения:** `bash scripts/preflight.sh`
- **Эталонная сборка шортса (история параметров):** `scripts/make-pilot01-lux.sh`

## Где физически лежат скачанные инструменты (могут пригодиться другим проектам)

| Что | Путь | Размер |
|---|---|---|
| ffmpeg 8.1.2 + deno | `<проект>/tools/` | ~400 МБ |
| pip-пакеты (yt-dlp, faster-whisper, fonttools) | `C:\Users\User\AppData\Roaming\Python\Python314\site-packages` | общесистемно |
| Модель Whisper large-v3 (кэш, качается 1 раз) | `C:\Users\User\.cache\huggingface\` | ~2.9 ГБ |
| Шрифты/иконки/звуки/музыка | `<проект>/assets/` | ~10 МБ, в git |
| Видео/аудио подкаста | `<проект>/podcast/` | не в git |
