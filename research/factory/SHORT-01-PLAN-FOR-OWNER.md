# SHORT-01 · ПЛАН + ПОЛНЫЙ ТЕКСТ (на проверку ДО видео)

**Дата:** 2026-07-16  
**Статус:** ждёт твоего «ок» по смыслу/тексту. **Рендер не запущен.**  
**Ролик:** «75 million yoki $1 500?» · call center → AI  
**Длина VO:** ~35 с + outro ~2.8 с ≈ **38 с**

---

## 1. Зачем этот ролик (1 предложение)

Владелец компании видит **боль 75 млн сум/мес на операторов** → **облегчение: $1 500/мес на токены** → тихий вывод «энергия = цена» → доверие к тем, кто говорит цифры честно (O·TIZIM).

**Метрика успеха:** сообщение в директ, не просмотры.

---

## 2. Полный текст (узбекская латиница) — ИСТОЧНИК ПРАВДЫ

Это **выверенный** текст для субтитров (не сырой Whisper).  
Апострофы: `oʻ` / `gʻ` / `Toʻrt` — как в речи.

### 2.1 Сплошняком (для чтения)

> Nima joyni biz avtomatizatsiya qilyapmiz? Nima joyga biz ishlatyapmiz u narsani va u qancha tok ishlatadi-da? Masalan, bir call centerga yechim qilib beryapmiz hozir. Oyiga biznes egasi **75 million** xarajat qiladi oyliklarga. **Toʻrtta-beshta** call center operatori ishlaydi. Hozir sunʼiy intellektda yechim qilib beryapmiz. Call center polnostyu javob beradi. Toklarga xarajat bir oyda **1 500 dollargacha** boradi. Endi borib-borib u arzon boʻladimi, qimmat boʻladimi — bu elektr energiyaga bogʻliq-da.

### 2.2 По блокам (план кадров + режим текста)

| # | t (прибл.) | Голос (что слышно) | На экране (текст) | Режим | Кадр |
|---|---|---|---|---|---|
| 1 | 0.0–3.5 | Nima joyni biz avtomatizatsiya qilyapmiz? | `AVTOMATIZATSIYA?` или 2–3 слова body | face + hook display | **FACE** Eldor |
| 2 | 3.5–6.0 | Nima joyga… tok ishlatadi-da? | body 2–3 soʻz | body_flow | FACE |
| 3 | 6.0–10.0 | Masalan, bir call centerga yechim… | `CALL CENTER` | side_stack / key gold | **B-roll multi call center** (22987) |
| 4 | 10.0–14.5 | Oyiga… **75 million**… oyliklarga | **`75M / oy`** gold letter-build | money_build | cash / money b-roll |
| 5 | 14.5–17.5 | **Toʻrtta-beshta** (речь) call center… ishlaydi | **`4–5`** + `OPERATOR` | key | FACE / callcenter 23064 short |
| 6 | 17.5–21.5 | Hozir sunʼiy intellektda yechim… | `SUNʼIY INTELLEKT` | body / 1 gold key | FACE |
| 7 | 21.5–25.0 | Call center polnostyu javob beradi | **`TOʻLIQ JAVOB`** | side_stack | code-screen |
| 8 | 25.0–30.0 | Toklarga… **1 500 dollar**gacha | **`$1500 / oy`** green letter-build | money_build | code/screen |
| 9 | 30.0–35.0 | …arzon/qimmat… elektr energiyaga bogʻliq-da | `ELEKTR` key; body rest | body + 1 key | datacenter |
| 10 | +2.8s | (тишина / bed) | **`TO'LIQ EPIZOD → YouTube`** | outro fade+hop | end card |

### 2.3 Цифры — ЗАМОК (закон владельца: «цифра / oy» + «цифра / oy»)

| Речь | На экране | НЕльзя |
|---|---|---|
| 75 million (oyiga oylik) | **`75M / oy`** gold | без `/ oy`, «примерно» |
| Toʻrttami beshta (VTT) | **`4–5`** | 3–5, только 4, только 5 |
| 1 500 dollargacha | **`$1500 / oy`** green | `$1 500`, без `/ oy` |

Валюта вторична — формат **всегда** `ЧИСЛО / oy`.

Титры **только** из §2.1 этого файла. Файл `short-01-vtt-words.txt` = сырьё таймингов, **не** орфография (там Whisper-мусор вроде «15 yaring»).

---

## 3. Монтаж-план (b-roll полка)

| t | Файл (предложение) | Почему | Кроп |
|---|---|---|---|
| 0–6 | FACE | face-first, хук | crop_x≈440 |
| 6–10.3 | `assets/broll/callcenter/group-of-people-working-on-a-call-center-23064.mp4` | **LOCKED 23064** multi team | центр группы, не half-face |
| 10.3–14.8 | `assets/broll/money/counting-bills-18296.mp4` | 75M pain | center bills |
| 14.8–21.5 | FACE | операторы + AI setup | face |
| 21.5–25.1 | `assets/broll/ai/robot-eyes-20961.mp4` или code | «javob beradi» | center |
| 25.1–30 | `assets/broll/ai/code-screen-10325.mp4` | $1500 tokens | screen |
| 30–end | `assets/broll/datacenter.mp4` | elektr | racks |

**Запас call center (если 22987 не зайдёт):** `23064` group call center (тоже multi).  
**Не использовать:** старый `callcenter.mp4` (одна женщина / half-face).

---

## 4. Музыка + SFX (полка)

| Слой | Выбор для 01 | Почему |
|---|---|---|
| Music bed | **LOCKED:** `assets/music/beds/relaxation-127.mp3` | на пробу; полку расширим позже |
| vol | 0.12–0.14 + duck | голос главный |
| SFX letter-build tick | `assets/sfx/ui/click-1124.mp3` (0.20s) / `click-1125` / `click-1120` | самые короткие клики |
| SFX settle | `assets/sfx/ui/click-1133.mp3` (0.35s) | last glyph hold |
| SFX cut | `assets/sfx/trans/whoosh-1489.mp3` (или legacy `whoosh.mp3`) | FACE↔b-roll |
| SFX paper (опц.) | `assets/sfx/foley/paper-1104.mp3` (0.45s) | смена «листа» темы |
| Outro hop | короткий click 1124–1120 (отдельный hop-pack ещё тонкий — QA) | DAVOMI in |

Полный список по длительности: `research/factory/qa/SFX-PICKS-SHORT-01.md`

---

## 5. Правила текста (чтобы не «как в прошлый раз»)

1. Единый stroke на всех словах.  
2. Gold **1 ключ** на страницу.  
3. CAPS ≤ ~30% (только hook/key/money).  
4. 2–3 слова на страницу; не orphan 1s.  
5. Caveat **0×** в этом ролике (или 1 слово max — скажи).  
6. Constant feather снизу, не мигающий dim.  
7. Outro: плавный fade 12–20 frames, не резкий PNG.

---

## 6. Что проверить тебе (цифры ответа)

Ответь коротко, например: `ок` или `1 поправить: …`

- [ ] **Текст** §2.1 — совпадает с тем, что должен сказать ролик?  
- [ ] **Цифры** 75M / 4–5 / $1500 — ок?  
- [ ] **B-roll call center 22987** (много людей) — ок как главный?  
- [ ] **Музыка relaxation** (не tension) — ок?  
- [ ] **Outro** `DAVOMI → YouTube` — ок формулировка?  
- [ ] Есть ли **мягкий CTA** в конце голосом или только outro? (сейчас в VO нет «yozing» — только YouTube)

---

## 7. После твоего «ок» (ещё не сейчас)

1. Tokens + stroke в Remotion  
2. 3 кадра-превью (money / callcenter / outro)  
3. Full `make_short.py 01` только после превью-ок  

---

**Файлы рядом:**  
- сырой VTT dump: `research/factory/qa/short-01-vtt-words.txt` (орфография сырее — **не** для титров)  
- полка: `research/factory/FACTORY-SHELF-v1.md`
