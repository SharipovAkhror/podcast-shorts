# STYLE-PASS — спецификация (проект-фаза, 2026-07-18)

> Идея владельца (IDEAS-INBOX): «кину готовый короткий клип → наши титры +
> мини-монтаж + иконки». Ниша Submagic, но DNA O·TIZIM + UZ.  
> **Статус:** SPECA (код — после утверждения / smoke зелёный).  
> **Не** полный подкаст-конвейер: нет выбора моментов, нет HD-нарезки из эпизода.

## 1. Цель продукта

| | Подкаст-short (сейчас) | Style-pass (цель) |
|--|------------------------|-------------------|
| Вход | эпизод + segments + vtt | **готовый** mp4/клип (9:16 или кроп) |
| Моменты | агент предлагает | уже выбраны владельцем |
| Титры | vtt_words срез | ASR/vtt клипа **или** ручной transcript |
| B-roll | обязателен (montage-first) | **опционален** (режим face-caption / light) |
| Outro | YT-card | опционально flag |
| Выход | `shorts/short-NN.mp4` | `shorts/style-NN.mp4` или тот же канон |

## 2. User story
1. Владелец кладёт клип: `inbox/style/foo.mp4` (или URL → yt-dlp).  
2. Агент (Generator): слова + тайминги (vtt клипа / whisper **только timing** + ручной текст).  
3. Конфиг `shorts/configs/style-01.json` (схема ниже).  
4. `python scripts/make_short.py style-01 --mode style-pass`  
5. Лист глазами → TG send.

## 3. Схема конфига (additive, не ломает NN)

```json
{
  "_mode": "style-pass",
  "source": "inbox/style/foo.mp4",
  "segments_full": [[0, 28.5]],
  "music": "beds/....mp3",
  "music_vol": 0.11,
  "face_crop_x": 360,
  "captions": {
    "source": "sidecar-vtt | manual-words | whisper-timing+manual-text",
    "vtt": "inbox/style/foo.vtt",
    "words_file": null
  },
  "broll_map": [
    {"start": 0, "end": 28.5, "file": "FACE", "label": "full-face"}
  ],
  "icons": [
    {"at": 4.2, "file": "assets/icons/iconify/check-gold.svg", "dur": 1.2}
  ],
  "outro_style": "none",
  "money": [],
  "fixups": {}
}
```

Правила:
- `segments_full` для style-pass почти всегда `[[0, duration]]`.  
- `broll_map` может быть одним FACE-планом (закон montage-first **смягчён** для style-pass; face-first ок).  
- Иконки — **только** human-made (Iconify/Fluent/Lottie), ⛔ generative.  
- Outro default `none` (клип уже «готовый контент»).

## 4. Инженерный план (фазы)

### Phase A — thin path (1–2 дня кода, когда production unpause)
1. `make_short.py`: если `cfg.get("_mode")=="style-pass"`:  
   - source = клип; cut = trim 0..T (или copy).  
   - words: из sidecar vtt **или** готового `words_file` (не требовать podcast.uz.vtt).  
2. Remotion path без изменений (тот же D-Stack).  
3. composite: разрешить broll_map = only FACE.  
4. Smoke: `scripts/smoke_engine.py` кейс `style-pass-schema`.

### Phase B — polish
- Авто-detect duration (ffprobe или container; essentials без ffprobe → parse via ffmpeg -i).  
- Optional light b-roll inserts (1–2 клипа из полки).  
- Icon overlay layer (Remotion или ffmpeg overlay png sequence).  
- Batch: папка inbox → N конфигов.

### Phase C — product
- TG: «кинь видео» → bot скачивает → очередь style-pass.  
- Прайсинг: `BUSINESS-MODEL` (отложено владельцем #4).

## 5. Честность / риски

| Риск | Митигация |
|------|-----------|
| Whisper UZ орфография | Текст только manual/vtt; whisper = timing |
| Клип не 9:16 | crop center + blur bg (как FACE path) |
| Нет vtt | Owner transcript + force-align **или** skip until whisperX |
| AI-slop | Иконки дозировано; не «каждый кадр эффект» |
| Путаница с short-NN | prefix `style-` в id и файлах |

## 6. Acceptance (Definition of Done)
- [ ] 1 клип 15–40с → mp4 с D-Stack, soft gold, safe-zone  
- [ ] Без podcast-full HD  
- [ ] Guard: нет generative assets  
- [ ] Документ + smoke schema green  
- [ ] Владелец: вердикт A на 1 демо

## 7. Вне scope (сейчас)
- Выбор «лучших моментов»  
- Multi-speaker diarization UI  
- 16:9 YouTube long  
- Платный сток  

## 8. Связь
- Inbox: `IDEAS-INBOX.md` · HARNESS §5 п.3  
- DNA титров: `style/TEXT-DESIGN.md`, METHODOLOGY  
- Код канона: `scripts/make_short.py`  
