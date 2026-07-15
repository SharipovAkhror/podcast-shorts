# TEXT-DESIGN v1.0 — текст как дизайн-формы

**Дата:** 2026-07-15  
**Статус:** ✅ v1.2 + **v1.3 (2026-07-15 owner):**  
- без кислоты → **soft gold** `#E8C84A`  
- текст **собирается**: слова + буквы на ключах/цифрах + SFX  
- эталонный пайплайн: `scripts/make_short01_final.py` (LUX square, crop_x≈360)  
**Источники:** STYLE-DNA · LAYOUT-DNA · research · 28 deep · short-01 итерации

> Правило: если текст можно спутать с «просто субтитрами CapCut» — это **провал дизайна**.  
> **Чёрный низ — не поле для телесуфлёра.** Слова = блоки форм, размеры, сборка по речи.

---

## 0. Диагноз пилотов (почему «туговато»)

| Было в v1–v4 | Проблема | Направление v1 TEXT-DESIGN |
|---|---|---|
| Голый Montserrat CAPS drawtext | Не форма, а «надпись поверх» | **Filled plate** (скруглённый блок) |
| Один стиль на все эмоции | Мотивация = разговор = одинаково | **2 регистра:** LOUD / QUIET |
| Иконка Fluent + жёлтая цифра | Ок как graphic scene, но шаблонно | Цифра **внутри** plate-системы |
| Karaoke-subs 80px на чёрном | Норм technical, слабо premium | Soft gradient shade + pop-overshoot |
| Letterbox всегда | На спокойном разговоре «висит» | Letterbox **выборочно** (деньги/ставки) |

---

## 1. Три столпа визуальной философии

1. **Restraint** — меньше элементов, крупнее каждый. Пустое место = luxury (Dan Koe / Clear).
2. **Shape first** — сначала геометрия блока (скругление, заливка, padding), потом глифы.
3. **Register match** — эмоциональный регистр речи = регистр текста (DOAC grief vs discipline).

### Три запрета

- ✗ Радужный karaoke / emoji-style OS-иконки как «дизайн»
- ✗ SFX на каждый cut; whoosh громче −28 dB под голосом
- ✗ Один и тот же layout 0–59 с без смены регистра

---

## 2. Система из 4 слоёв текста

```
┌─────────────────────────────────────┐
│  L0  HOOK PLATE (title banner)      │  0–4 с, иногда pin до 40% runtime
├─────────────────────────────────────┤
│  L1  KEY PLATE (число / вердикт)    │  1.2–2.0 с, letter-build, F-PLATE
├─────────────────────────────────────┤
│  L2  WORD-BLOCKS (речь)  ⭐          │  НЕ plain subs — блоки в нижней зоне
├─────────────────────────────────────┤
│  L3  ACCENT SCRIPT (опционально)    │  1× за ролик: Caveat вопрос/эмоция
└─────────────────────────────────────┘
```

**L2 = R-WORD (LAYOUT-DNA §2):** каждое слово/группа — отдельный блок  
(size по важности, money крупнее, pop по речи). Plain ASS-строка — только fallback.

Никогда не показывать L0+L1+L3 одновременно. Max 2 «тяжёлых» слоя + word-blocks.

---

## 3. Регистры

### R-LOUD — ставки, деньги, провокация, хук

| Параметр | Спека |
|---|---|
| Когда | short-01 callcenter, number hooks, «ERP — 100 проблем» |
| Форма | Скруглённый прямоугольник R=36–48 px, padding 28–40 |
| Заливка | `#1A1A1A` @ 92% **или** terracotta/orange `#E85D04` для money-hook |
| Текст | Montserrat **Black**, CAPS, white; accent line yellow `#FFD400` |
| Размер | Headline 64–88 px; number plate 96–128 px |
| Motion | Scale 0→1.06→1.00 за 4–5 frames (overshoot); hold 1.2–1.8 с |
| SFX | whoosh **тихо** (−28…−32 dB) только на появлении plate |
| Layout | Letterbox LUX допустим и желателен |

### R-QUIET — размышление, andisha, мораль, аналогия

| Параметр | Спека |
|---|---|
| Когда | short-07 sleepless, аналогия ножа, финальные lessons |
| Форма | Без тяжёлой плашки **или** тонкая soft shadow; key word — **маленький цветной chip** (R=12) |
| Текст | Montserrat ExtraBold или medium; **lowercase / sentence case**; white + soft black shadow |
| Размер | 48–64 px running; chip highlight 1 слово |
| Motion | Fade/opacity 0→1 за 6–8 frames; **без** bounce |
| SFX | **ноль** |
| Layout | Letterbox умеренно или full-face window; больше воздуха |

---

## 4. Компоненты (дизайн-токены)

### 4.1 Hook Banner (L0) — DOAC-inspired, наш вид

```
┌──────────────────────────────────────────┐
│  75 MLN SO'M  →  $1500 / OY             │  ← 1–2 строки, max ~28 glyphs/line
└──────────────────────────────────────────┘
```

- Фон: solid dark или solid accent (не градиент в v1 — проще в PIL)
- Углы: R=40
- Позиция: **верх canvas** (над video window в LUX) или top of square window
- Уход: к 4.0–5.5 с **или** pin (R-MTG-05) если хук = тема всего ролика
- Не дублировать дословно всю running-sub строку

### 4.2 Number / Verdict Plate (L1)

- Триггер: любое число ≥ 1000, % , «4–5 operator», «50 → 100»
- Одна идея на plate: либо число, либо короткий вердикт (не оба параграфом)
- Цвет:
  - деньги/рост → yellow `#FFD400` на dark **или** orange `#FF8C00`
  - warning → red-flag `#E63946` + иконка sparingly
  - neutral insight → white on dark plate

### 4.3 Running subs (L2)

- Uzbek Latin, 2–3 слова (R-UZ-03)
- Montserrat ExtraBold 72–80 px (LUX bottom zone) **или** 56–64 full-face
- Primary white; **одно** accent-слово yellow на burst
- Pop overshoot только в R-LOUD; в R-QUIET — soft fade
- Karaoke `\k` — backlog
- **Letter-build (ОБЯЗАТЕЛЬНО на key plates):** слово/число собирается по глифам ~0.06–0.10 с + tick SFX (`assets/sfx/typing.mp3`). Не статичный pop-only. См. mocks `v2-03`, `v2-04`.

### 4.4 Script accent (L3)

- Caveat Bold, 1 раз за ролик max
- Эмоциональный вопрос / «почему это важно»
- Цвет: red или yellow, не white
- Пример: CAPS «NOMER BIR» + script «nima uchun?»

### 4.5 Framework card (Sahil-mode) — для list-моментов

Использовать редко (short-06 checklist, short-08 sabotage list):

```
┌─────────────────────┐
│  01  NDA            │
│  02  Dostap         │
│  03  TZ             │
└─────────────────────┘
```

- Нумерованные строки, mono-leading, dark plate, R=32
- Hold 1.5 с max, потом back to face

---

## 5. Шрифты (фирменный набор — 3 роли)

| Роль | Файл | Где |
|---|---|---|
| Display / plates | `Montserrat-Black.ttf` | L0, L1 |
| Body / subs | `Montserrat-ExtraBold.ttf` | L2 |
| Emotion script | `Caveat-Bold.ttf` | L3 only |

**Не добавлять** 4-й шрифт без утверждения. Variable-файлы — для нарезки весов, не для «ещё стилей».

---

## 6. Цветовая палитра (locked v1)

| Token | Hex | Роль |
|---|---|---|
| `ink` | `#0B0B0B` | canvas / plate fill |
| `paper` | `#FFFFFF` | primary type |
| `gold` | `#FFD400` | money / karaoke accent |
| `ember` | `#FF8C00` | alt money / salary |
| `alert` | `#E63946` | red flags / sabotage |
| `grow` | `#7CFC00` | positive growth (sparingly) |
| `clay` | `#E85D04` | hook banner fill (loud) |

Один accent на кадр (кроме white+one).

---

## 7. Ритм текста (тайминги)

| Событие | Длительность |
|---|---|
| Hook plate visible | 2.5–5.5 с (pin optional) |
| Key plate | **1.2–1.5 с** (закон владельца: коротко) |
| Framework card | ≤1.5 с |
| Running burst | по речи, 2–3 слова |
| Тишина без motion event | ≤2 с (R-MTG-07) |
| Insert B-roll / graphic | 1.2–1.5 с |

---

## 8. Layout modes (когда что)

| Mode | Когда | Text zones |
|---|---|---|
| **LUX letterbox** | money, stakes, short-01, graphic numbers | top banner + bottom subs + window |
| **Full face** | emotional monologue, short-07 | L2 lower-third; L1 sparingly |
| **Graphic full-window** | boring stretch → dim + plate + icon | L1 center, no L2 overlap mouth |

---

## 9. Техническая реализация (следующий шаг после утверждения)

1. **PIL plate generator** (новый `scripts/make_plates.py`):  
   input JSON → PNG с R=40, padding, Montserrat Black, transparent edges.
2. `render_lux.py`: overlay PNG plates вместо/вместе drawtext.
3. ASS только для L2 running (fontsdir= обязателен).
4. Contact sheet gate перед сдачей.

Пока **не кодим** plates — ждём «да» на эту систему.

---

## 10. Mock-сценарий эталона short-01 (как будет выглядеть)

| t | Слой | Содержание |
|---|---|---|
| 0.0–3.5 | L0 clay banner | `75 MLN SO'M → $1500` |
| 0.0–… | L2 quiet→loud | речь хука, 2–3 so'z |
| ~8–10 | L1 dark plate | `4–5 OPERATOR` |
| ~15 | LUX graphic | telephone icon + `$1500` gold |
| ~25 | L1 | `75 000 000` gold |
| финал | L2 quiet | lesson line, без bounce |

---

## 11. Чеклист утверждения владельцем

Ответь по пунктам (да/нет/правка):

1. Два регистра LOUD/QUIET — ок?
2. Hook = filled banner (не голый текст) — ок?
3. Палитра gold/ember/clay — ок или другие цвета?
4. Caveat только 1× — ок?
5. Key plates 1.2–1.5 с — ок?
6. Letterbox выборочно — ок?

После «да» → этап 3–5 плана (deep + video + эталон).

---

## 12. Самооценка

**Черновик: 8/10.** Сильнее пилотов концептуально; слабость — нет PIL-мока на диске (следующий шаг после твоего «да»).  
💡 Сверх: один PNG-mock «до/после» (старый drawtext vs plate) ускорит утверждение в 2 раза — сделаю сразу после approve или по запросу «mock сейчас».
