# Пакет на утверждение · перед пересборкой short-01

**Дата:** 2026-07-16. Render **не** стартует, пока не подтвердишь.

---

## 1. Новые инсайты (только что)

| # | Инсайт | Закон |
|---|---|---|
| 1 | **CAPS** почти на всех словах — слишком | CAPS **≤ 25–35%** слов; только ключи/хук/money |
| 2 | **Вспышка dim:** фон темнеет когда есть субтитр, светлеет когда нет | **УБРАТЬ** dim, привязанный к появлению текста. Либо dim **постоянный** лёгкий в нижней зоне на весь ролик, либо **только** text-shadow без смены яркости картинки |
| 3 | **smartphone.mp4** в 03 и 04 (и «телефон»-тема) | **Не повторять** один и тот же b-roll между роликами. 04: заменить phone-scroll на другой клип |

---

## 2. Что ПОДХОДИТ (наш стиль)

| ✅ Берём | Почему |
|---|---|
| Спокойный премиум, face-first | Твой тон: не крик Оскара |
| Soft gold `#E8C84A` + белый | Уже утверждал |
| Letter-build **только** на money/цифрах | Фирменный приём, не на каждое слово |
| $ и валютные знаки на деньгах | Деталь, которую ты хочешь |
| SFX тихо: click / tick / whoosh / hi-hat | Под голос, −24…−32 dB |
| Safe-zone IG: низ ≥350, право ≥144 | Платформа |
| Единый outro «полный выпуск → YouTube» 2–3.5 с | Логичное закрытие всех шортов |
| Montserrat body + Bebas/Anton key + Caveat **0–1×** | Как sample **B + элементы C** |
| Музыка: mood разный; calm можно повторить | Твой закон |
| B-roll HD, без лага, **уникальный** на ролик | Повтор стока = «дешево» |

---

## 3. Что НЕ ПОДХОДИТ

| ❌ Не берём | Почему |
|---|---|
| Liquid glass / зеркало на subs | Ты запретил |
| Dim, **мигающий** с каждым словом | Режет глаза |
| CAPS на 60–70% слов | Шум, не акцент |
| Рукопись «через слово» | Вульгарно; пример ≠ шаблон |
| Квадратные glass-блоки под текст | «AI-slop» |
| Один и тот же b-roll в 2+ роликах | Уже поймали phone |
| Крик / acid green везде | Только money-плата $1500 — ок зелёный |
| «Кликни ссылку в описании IG» | Ссылок нет |
| Пересборка без утверждения пакета | Твой процесс |

---

## 4. Фреймворки / стек (мой выбор)

| Слой | Выбор | Альтернатива (не сейчас) |
|---|---|---|
| Текст + money + outro | **Remotion** (`textengine/`) | Motion Canvas — слабее captions |
| Нарезка / b-roll / mix | **ffmpeg** + `make_short.py` | всё в Remotion — позже |
| Слова | **podcast.uz.vtt** | Whisper — только если нет vtt |
| Шрифты | локальные TTF (Bebas, Anton, Montserrat, Caveat) | Google Fonts runtime — не нужно |
| SFX | Mixkit + **Pixabay** (hi-hat, tick) | Envato $ |
| B-roll | Mixkit / локальная библиотека, глазами | Pexels CF-блок |
| Outro | один Remotion-компонент / ffmpeg tail | Canva static — хуже |

**Не тянем:** CapCut packs в прод (только ref), AE templates в runtime, AI-video b-roll (бюджет 0).

---

## 5. Интересное с рынка (под наш контент)

1. **Single-CTA outro 2–3 с** — у podcast-clippers стандарт; у нас «To'liq epizod → YouTube».  
2. **Readability без box:** постоянная мягкая нижняя виньетка *на весь ролик* (не вкл/выкл с текстом) — как Netflix subtitles logic.  
3. **Money settle:** last glyph без повторного pop (AE kinetic packs) — чинит «глючный ноль».  
4. **3dicons.co CC0** — одна иконка $ / phone / factory на money-кадр (опционально, не обязательно в v1).  
5. **CAPS sparingly** — Oskar и DOAC: caps на punch, sentence case на речь.

---

## 6. Обложки Claude (font-samples) — где смотреть

Путь: **`style/font-samples/`**

| Файл | Стиль | Было |
|---|---|---|
| `sample-A.png` | Anton + Caveat | A |
| `sample-B.png` | **Bebas + Caveat** | **твой выбор B** |
| `sample-C.png` | Anton строгий, без рукописи | элементы C |

Доп. моки short-01 (не font-samples, а `assets/mocks/`):
- `v2-05-hook-title.png` — «75 MLN → $1500»
- `short01-mock-01-hook.png` — pill + word blocks
- `v3-lb-*.png` — letter-build storyboard
- `v5-wordblocks-cinema.png` — word-blocks

Если в проводнике «не видно» — открой:
`C:\Users\User\Documents\GitHub\podcast-shorts\style\font-samples\sample-B.png`

---

## 7. План short-01 после «ДА»

1. Убрать **мигающий** dim; постоянный лёгкий bottom feather **или** только shadow  
2. CAPS sparingly; Caveat ≤1×  
3. Money letter-build: settle last zero + hi-hat ticks  
4. Call center b-roll: без лага (другой inpoint/клип)  
5. Outro YouTube 2.5–3 с  
6. Music: tension/mood для 01 (не копировать blindly на все)  
7. Contact sheet + money keyframes глазами  

Параллельно в конфиге 04: **заменить** `smartphone.mp4` (когда дойдём до 04).

---

## 8. Ответы владельца (2026-07-16) — ЗАФИКСИРОВАНО

| # | Вопрос | Ответ |
|---|---|---|
| 1 | Шрифты | **Не ограничены A/B/C.** Грамотный подбор: body «как у Оскара» (спокойный гротеск); **редкие громкие** слова — другой шрифт. Sample B/C = референс обложки, не тюрьма. |
| 2 | Dim | **Постоянный** лёгкий feather снизу (не мигает) |
| 3 | Outro | **`DAVOMI → YouTube`** (коротко смешанно) |
| 4 | Money | **Зелёный $1500** + **золото 75M** |
| 5 | Render | Сначала **кадры-превью**, потом full short-01 |

### Превью-кадры
- `assets/mocks/preview-01-speech.png`
- `assets/mocks/preview-01-money.png`
- `assets/mocks/preview-01-outro.png`

## 9. Открытые (если нужно уточнить)
