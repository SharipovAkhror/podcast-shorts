# VISION · Telegram = пульт фабрики (North Star)

**Статус:** design only (2026-07-17). Код — после P0 субтитров/outro.

## Job-to-be-done

Владелец кидает **ссылку на подкаст** → получает **чистый delivery** (video playable + cover + post) → заливает Reels.  
Агент ведёт стадии **без спама**, с **картой прогресса**.

## Принципы UX (перфекционизм)

1. **Signal > noise** — 1–3 сообщения на результат; прогресс = edit одного status.  
2. **Playable first** — video как video, cover как photo.  
3. **Copy blocks** — POST одним блоком.  
4. **Hygiene** — старые status удалять/редактировать.  
5. **Pretty map** — % · цвета · stages (done/work/wait).  
6. **ZIP** — опциональный archive, не вместо playable video.  
7. **Artifacts inside TG** — мини-карточки этапов, не 15 bubble логов.

## Flow (целевой)

```
/start
  ↓
user: https://youtu.be/...
  ↓
[STATUS msg] download → vtt → moments
  ↓ G2 artifact (inline buttons later)
moments approved
  ↓
[STATUS] plan short-01 → preview frames (photos)
  ↓ G4b
  ↓
[STATUS] render % 
  ↓
[DELIVERY] video + cover + post + zip
  ↓ G4d
```

## Status map (example text)

```
O·TIZIM · short-01
████████░░ 78%

✅ podcast
✅ words
🔄 captions   ← now
⬜ composite
⬜ delivery

⏱ 09:12 elapsed · ~04 min left
```

## Не делать в v1 бота

- 24/7 cloud host (можно позже)  
- Полный UI с 20 кнопками  
- Логи ffmpeg в чат  
