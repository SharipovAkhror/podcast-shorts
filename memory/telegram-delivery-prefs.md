# Telegram delivery prefs

**Дата:** 2026-07-17  
**Бот:** `@podcast_to_reel_bot` (token в `.env`, не в git)

## Законы
1. **Одобрение mp4 (вердикт A) = авто-отправка.** Не спрашивать «отправить?».
2. **≤5 сообщений** на пакет (не 8+). Не сырые логи ffmpeg.
3. Цель UX (позже): 1–3 msg + progress map — `research/factory/VISION-TELEGRAM-FACTORY.md`.

## Текущий формат `send NN`
1. Video (playable)  
2. Cover photo  
3. POST — one-tap copy (MarkdownV2 code block)  
4. Music + how-to + links (объединено)  
5. ZIP backup (облако; локаль можно чистить)

## Команда
```bash
python scripts/telegram_delivery_bot.py send NN
```
Перед send: `python scripts/pack_delivery.py NN`.
