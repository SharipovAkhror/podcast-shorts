# LAYOUT-DNA v1.0 — форматы кадра + нижняя зона

**Дата:** 2026-07-15  
**Статус:** черновик → к утверждению вместе с TEXT-DESIGN v1.2  
**Источники:** 24 deep + owner feedback short-01 («низ = не скучный текст», «разные форматы»)

> Правило: **один ролик может сменить 2–3 формата.**  
> Не залипать на одном letterbox-квадрате на 40 секунд.

---

## 0. Почему short-01 «ещё не то» (низ)

| Было | Проблема |
|---|---|
| ASS running subs: одна строка, pop, yellow на числе | Выглядит как **субтитры**, не как дизайн |
| Чёрное поле снизу огромное | Заполняется «текстом из телесуфлёра» → пустота кричит о дешёвке |
| Размер/формат слов почти одинаковый | Нет иерархии, нет «блоков» |

**Закон владельца (2026-07-15):**  
Раз место снизу выделено — его **строят** из слов: блоки, размеры, интерактивная сборка.  
Не «подписать речь», а **сделать графику из речи**.

---

## 1. Каталог форматов `F-*` (что оставляем себе)

Исходник подкаста = **16:9** (1920×1080). Выход всегда **9:16 1080×1920**.

### F-CINEMA — «кино-полоса» ⭐ для амбиций / money

```
████████████  top black (~400–480px)
████ VIDEO ████  16:9 scaled to width 1080, height ~607
████████████  bottom black (~830–900px)  ← ГЛАВНАЯ design-зона
```

- Видео: полная ширина, letterbox **сверху и снизу огромный**
- Лицо: центр кропа 16:9 (не квадрат)
- Низ: word-blocks + plates (см. §2)
- Когда: short-01 money, хуки с цифрами, «ставки»
- Реф: тренд IG/YT «podcast clip cinema bars»

### F-SQUARE — квадратное окно (бывший LUX)

```
top black + headline
[  1080×1080 window y≈420  ]
bottom black + word-blocks
```

- Когда: mid-roll, B-roll inserts, graphic numbers
- Не на весь ролик без смены

### F-FACE — full-bleed лицо

```
crop tight face 9:16, лёгкая виньетка
word-blocks в lower-third (поверх видео, не на чёрном поле)
```

- Когда: punchline, эмоция, финал, andisha
- Subs **не** огромная чёрная дыра — полупрозрачные chips

### F-DUAL — два окна (диалог)

```
top: headline
mid: [ face A ] [ face B ]  или A full / B reaction 0.5s
bottom: word-blocks
```

- Когда: реплика ↔ реакция (у нас два спикера за столом)
- Режет «пустой стол» (боль short-01 ending)

### F-STACK — два видео вертикально (редко)

```
[ B-roll / screen ]
[ speaker face   ]
```

- Когда: «смотри экран» + комментарий (AI chat, ERP screen)
- Max 1× за ролик, 2–3 с

### F-PLATE — почти без видео

```
dim/black + huge letter-build number/verdict
```

- Когда: 75 000 000 / $1500 / вердикт
- 1.2–1.5 с

### Что **не** берём как default

| Формат | Почему |
|---|---|
| Rounded card always | Owner: убрать; только если явно |
| Один F-SQUARE 0–40с | Скучно, «висит» |
| Full 9:16 + tiny CapCut karaoke | Анти-DNA |

### Матрица «когда какой» (наш подкаст)

| Момент | Формат |
|---|---|
| 0–3с hook + число | F-CINEMA или F-PLATE → F-CINEMA |
| Объяснение / операторы | F-SQUARE + short B-roll **или** F-FACE |
| Реакция гостя | F-DUAL / cut to face B |
| Money plate | F-PLATE |
| Lesson / финал | F-FACE |
| «Экран ИИ» | F-STACK 2с max |

Смена формата = **event** (как cut). Цель: 3–6 смен layout за 30–40 с.

---

## 2. Нижняя зона = WORD-BLOCKS (`R-WORD`)

Заменяет «бегущие субтитры» как primary design.

### Идея

Каждое слово/группа = **отдельный блок-форма**:

```
  ┌────────┐  ┌───────────┐  ┌─────┐
  │ oyiga  │  │ 75 million│  │so'm │
  └────────┘  └───────────┘  └─────┘
     quiet         LOUD         unit
```

- Размер блока ∝ важности (число > глагол > служебное)
- Числа / money: gold/green, **крупнее ×1.4–2.0**, letter-build
- Служебные: smaller, white, soft
- Сборка: блоки **появляются по речи** (pop per block), не одна строка целиком
- Max 2–4 блока на экране; старые уходят (fade/slide)

### Роли блока

| Role | Вид | Пример |
|---|---|---|
| `body` | white ExtraBold, medium | «oyiga», «beradi» |
| `key` | yellow/orange Black, large | «75 million», «operator» |
| `money` | gold/green, huge, letter-build | `75 000 000`, `$1500` |
| `unit` | small caps chip | `SO'M`, `/ OY` |
| `verdict` | full-width bar 1.2с | `4–5 OPERATOR → $1500` |

### Зоны размещения (F-CINEMA / F-SQUARE)

| Зона | y (approx) | Что |
|---|---|---|
| Top | 80–280 | Hook headline (pinned, optional) |
| Video | mid | face / b-roll |
| **Build** | 1480–1780 | word-blocks stack/row |
| IG-safe | ниже ~1640 осторожно | не лезть в description UI (Margin safe ~300px from bottom for sticky UI, но blocks могут быть выше) |

Практика: **ряд блоков по центру y≈1580–1680**, IG description не перекрывать критичным.

### Анти-паттерны низа

- ✗ Одна строка Montserrat на всё предложение  
- ✗ Karaoke rainbow  
- ✗ Одинаковый size на «и» и на «75 million»  
- ✗ Пустой чёрный низ >1.5с без блока/motion  

### Техника (после freeze DNA)

1. `scripts/build_word_blocks.py` — aligned words → JSON timeline of blocks  
2. PIL → PNG sequence **или** ASS multi-layer with per-word styles  
3. Render: overlay blocks on F-CINEMA / F-SQUARE canvas  
4. ASS «субтитры» больше не primary — только fallback

---

## 3. Связь с TEXT-DESIGN

| TEXT-DESIGN | LAYOUT |
|---|---|
| L0 Hook plate | Top of F-CINEMA / F-SQUARE |
| L1 Key / letter-build | F-PLATE or center window |
| L2 Running → **R-WORD blocks** | Bottom build zone |
| L3 Caveat 1× | Over F-FACE or under L0 |

---

## 4. Чеклист формата перед рендером short

- [ ] Выбран **primary** format + 1–2 switch  
- [ ] Низ = word-blocks, не plain subs  
- [ ] Хотя бы одно letter-build money  
- [ ] Dual/face на диалог, не «пустой стол»  
- [ ] B-roll ≤0.9–1.2с, в тему  
- [ ] IG-safe: критичный текст не в нижних ~280px  

---

## 5. Что добиваем в DNA (остаток)

| Gap | Действие |
|---|---|
| Мало deep «cinema bars» | +2–3 Oskar/DOAC где 16:9 в 9:16 |
| Isaev short v2 | +1–2 deep |
| Синтез word-blocks с реальных рефов | mocks v5 bottom zone |
| Код render | после approve LAYOUT+TEXT v1.2 |

Самооценка coverage для freeze DNA: **после mocks word-blocks + 4 deep → 9/10**.
