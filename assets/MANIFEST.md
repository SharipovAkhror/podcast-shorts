# assets/MANIFEST.md — что должно лежать локально (не всё в git)

> Авто-снимок. Обновлять: `python scripts/_gen_manifest.py`
> Перенос: `PORTABILITY.md`.

## Критично для конвейера

| Путь | В git? | Зачем |
|---|---|---|
| `podcast/podcast-full-1080.mp4` | нет | HD исходник · **OK** |
| `podcast/podcast.uz.vtt` | да | титры-правда · **OK** |
| `tools/ffmpeg-8.1.2-essentials_build/bin/ffmpeg.exe` | нет | рендер · **OK** |
| `tools/deno` | нет | yt-dlp/deno · **OK** |
| `textengine/node_modules` | нет | Remotion · **OK** |
| `.env` | нет | TELEGRAM/GEMINI · **OK** |

## Музыка (beds)

Записей в library: **10**

| id | file | on disk | role/mood |
|---|---|---|---|
| 156 | `assets/music/beds/drama-156.mp3` | yes | DEPRECATED (owner disliked 2026-07-17 v3: flat, overused on 03/04, a bit loud) |
| 127 | `assets/music/beds/relaxation-127.mp3` | yes | short-01-locked |
| 140 | `assets/music/beds/relaxation-140.mp3` | yes | shelf |
| 109 | `assets/music/beds/space-109.mp3` | yes | shelf |
| 135 | `assets/music/beds/city-135.mp3` | yes | shelf |
| 138 | `assets/music/beds/meditation-138.mp3` | yes | shelf |
| 139 | `assets/music/beds/space-139.mp3` | yes | shelf |
| 147 | `assets/music/beds/meditation-147.mp3` | yes | shelf |
| 148 | `assets/music/beds/documentary-148.mp3` | yes | shelf |
| 169 | `assets/music/beds/science-169.mp3` | yes | shelf |

## B-roll

На диске mp4: **79** · в library: **61**

| tag | library count |
|---|---|
| office | 14 |
| stress | 11 |
| ai | 10 |
| promise | 8 |
| multi-person | 8 |
| callcenter | 5 |
| chaos | 4 |
| money | 3 |
| kitchen | 3 |
| phone | 3 |

| folder | mp4 |
|---|---|
| ai | 10 |
| broll | 5 |
| callcenter | 5 |
| candidates | 13 |
| chaos | 4 |
| kitchen | 3 |
| money | 3 |
| office | 14 |
| phone | 3 |
| promise | 8 |
| stress | 11 |

## SFX / fonts / icons

- sfx files: 33
- fonts: 8
- icons files: 55

## Заметки

- drama-156: **не дефолт** (owner rejected); свой трек на ролик.
- Докачка b-roll: `python scripts/fetch_broll.py`
- Лицензии Mixkit — source URL в library json.
