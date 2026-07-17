# FACTORY BLUEPRINT v1 — завод коротких роликов из подкаста

**Дата:** 2026-07-16  
**Цель:** запуск контент-завода O·TIZIM уровня «команда людей с полкой ассетов», не AI-конвейер-slop.  
**Источник примера:** Oscar Hartmann podcast cut `Qejmj5srmk8` 0:00–0:51 (16:9 4K) + web research + собственные глаза (кадры).  
**Закон бренда:** спокойный премиум, soft gold `#E8C84A`, узб. латиница, честность, face-first, **0 AI-видео / 0 AI-музыка / 0 AI-картинки**. Только натуральный сток + foley + композиторские beds.

---

## 0. Одной строкой

Завод = **библиотека ассетов + design tokens + конвейер сборки + QC глазами**.  
Оскар (пример) = доказательство, что **один шрифт + разная подача + глубина слоёв + микро-SFX + дорогой b-roll** бьют «шаблонный karaoke».  
Мы берём **механику**, не крик и не sci-fi-глянец, если тема не про AI.

---

## 1. Разбор эталона 0–51с (глаза + Gemini pass A)

### 1.1 Что реально на экране (проверено кадрами)

| t≈ | Картинка | Текст | Приём |
|---|---|---|---|
| 0–2 | чёрный / интро | — | cold open |
| ~4 | гость OTS, растения, камень | **красные** «это / экзистенциальный» **слева**, 2 строки | side-stack, не bottom karaoke |
| ~4–5 | тот же кадр | красная **вертикальная шторка** справа | wipe-color как переход |
| ~8 | гость с гаджетом в руке | красное «систему / как V…» **mid-right** | текст уходит от лица |
| ~12 | Оскар pure CU | **без текста** | дыхание кадра, DOF |
| ~16 | **лицо-робот / HUD терминал**, код | белый «может у#ить наш…» **по словам** | frame-in-frame, glitch-char |
| ~18 | **пустой офис + окна** | красный «огромное количество…» **за стеклом/рамами** | **text behind mullions** |
| ~24 | Оскар medium | красный блок **слева** 2 строки | side card |
| ~28 | digital globe | белая **целая фраза** по центру | graphic + sentence |
| ~32 | гость down-look | одно слово «сейчас» **у левого края** | orphan-key, но осознанно |
| ~36 | flash yellow | — | hard topic punch |

### 1.2 Главные фишки (для завода)

1. **Один «голос» шрифта, много доставок:** размер / регистр / трекинг / цвет / позиция / слой (перед/за объектом) / glitch vs clean.  
2. **Текст — не субтитры CapCut:** это **графика смысла**. Часто 1–4 слова; иногда полная фраза на graphic-плане.  
3. **Depth layering:** текст живёт *внутри* сцены (за рамами окон, за HUD-рамкой). Зритель читает «сквозь архитектуру».  
4. **Позиции:** left-stack / mid-right / center graphic / edge single-word — **не** всегда центр+низ.  
5. **Цветовой код боли:** у Оскара fire-red `#B22222`-класс для угрозы; white/teal для «системного» факта.  
6. **Переходы как события:** color wipe, flash, hard cut на мысль — не один тип на весь ролик.  
7. **B-roll «дорогой»:** shallow DOF интервью + снятый/купленный CGI/сток премиум (глобус, офис-пано, robot HUD).  
8. **Лицо не 100%:** связка + эмоция; смысл часто на graphic/b-roll.

### 1.3 Что НЕ копируем в O·TIZIM

| Оскар | Мы |
|---|---|
| Fire-red весь pain-текст | Soft gold **1 ключ/страница**; red **редко** (ложь/угроза) |
| Sci-fi robot HUD часто | Только если речь про AI; иначе завод/офис/деньги/хаос |
| 16:9 кинематограф | 9:16 Reels + иногда letterbox-window внутри 9:16 |
| Темп «доку-триллер» | 1.5–2 с план, тише |
| Glitch-чтение | Минимум; премиум-читаемость > эффект |

### 1.4 Что КОПИРУЕМ как механику (Remotion/ffmpeg)

| ID | Механика | Реализация у нас |
|---|---|---|
| T1 | Side kinetic stack (2 строки, левый/правый край) | Remotion `Page` variants: `pos: left\|right\|center` |
| T2 | Text-behind-mask (окна/карточки) | Слой b-roll + текст + **foreground plate** (png mask / crop window) |
| T3 | Word-build на graphic | уже money letter-build; расширить на key phrases |
| T4 | Color wipe / flash cut | ffmpeg `xfade` / solid overlay 3–6 frames + soft whoosh |
| T5 | Pure face beat без текста | в конфиге `text_off: true` на сегмент |
| T6 | Sentence on graphic (1 строка, wide tracking) | `role: sentence` token |
| T7 | Unified edge | **один** stroke+shadow на body/key/active (active = только fill) |
| S1 | Micro-SFX на graphic in | pack foley, −12…−18 dB vs VO |
| S2 | Music bed mood = смысл | short-01 = relief, не tension |
| V1 | Crop 16:9 → 9:16 **осмысленно** | `crop_x` на группу/лицо/объект; never half-face |

Сырьё: `style/references/deep-Qejmj5srmk8-text.md`, кадры `assets/frames/oscar-Qejmj5srmk8/`, клип `style/references/oscar-Qejmj5srmk8/clip-0-51.mp4`.

---

## 2. Архитектура завода (как у людей, не «скрипт и надежда»)

```
                    ┌─────────────────────────────┐
                    │   BRAND DNA + DESIGN TOKENS │
                    │  (AGENTS, METHODOLOGY, TOK) │
                    └─────────────┬───────────────┘
                                  │
   ┌──────────────┬───────────────┼───────────────┬──────────────┐
   ▼              ▼               ▼               ▼              ▼
 B-ROLL LIB    PHOTO LIB      ICON LIB        SFX LIB        MUSIC LIB
 tagged        Ken Burns      gold recolor    foley+UI       mood beds
   │              │               │               │              │
   └──────────────┴───────┬───────┴───────────────┴──────────────┘
                          ▼
                 SHOT PLAN (per short)
                 word timeline (vtt) + beat grid
                          ▼
              Remotion TEXT LAYER (alpha webm)
                          ▼
              ffmpeg: cut VO + concat plans + duck + SFX
                          ▼
              CONTACT SHEET + KEYFRAMES (human QC)
                          ▼
              shorts/short-NN.mp4 + publish card
```

### 2.1 Слои ассетов (папки + теги)

| Слой | Путь | Теги (обязательные) | Источники free 2026 |
|---|---|---|---|
| Video b-roll | `assets/broll/<topic>/` | topic, mood, faces(0/n), res≥720, license | **Mixkit** (curl), Pexels API (ключ есть), Coverr, Pixabay |
| Stills | `assets/stills/<topic>/` | same + orientation | Openverse, Pexels photos, Unsplash (check license) |
| Icons flat | `assets/icons/flat/` | name, set, color | **Iconify** Lucide/Phosphor/Material → SVG gold |
| Icons 3D | `assets/icons/3d/` | name | Fluent 3D (github), 3dicons только preview ⚠️ |
| Fonts | `assets/fonts/` | role | Bebas, Anton, Montserrat, Caveat (есть) |
| SFX foley | `assets/sfx/foley/` | paper, book, cloth, coin, stamp | Mixkit paper/click, Freesound CC0 |
| SFX UI | `assets/sfx/ui/` | tick, whoosh-soft, pop | Mixkit whoosh/swoosh/click |
| SFX trans | `assets/sfx/trans/` | wipe, hop, flash | Mixkit transition |
| Music | `assets/music/beds/` | mood: relief\|tension\|focus\|warm | YT Audio Library, Mixkit music, Pixabay, Uppbeat free |
| Masks/plates | `assets/plates/` | window, card, hud | сами режем из b-roll / рисуем |
| Design tokens | `style/tokens.json` | — | этот blueprint §3 |

**Закон библиотеки:** клип/звук без тега = **мусор**. Лог: `assets/broll-library.json` + новый `assets/sfx-library.json`.

**Закон «красивой картинки» (selector rules):**
1. Свет кинематографичный (soft key / rim), не flat office phone-cam.  
2. Композиция с **негативом** под текст (пустое поле 20–40% кадра).  
3. Лица: если есть — оба глаза, центр группы; half-face = reject.  
4. ≥720p; 360p запрещён.  
5. Цвет: тёплый под подкаст / холодный teal только для tech-угрозы.  
6. Один клип = одна идея; не «какой-то офис».  
7. Не дублировать один файл между short-NN (smartphone.mp4 закон).  
8. Prefer multi-person для call-center/team; solo laptop woman = reject для CC.  
9. Stock faces: осторожно с model release в ads.  
10. Prefer real business: hands, dashboards, factory floor, warehouse, meeting.

---

## 3. Design tokens субтитров (закон «умные субтитры»)

Файл-цель: `style/tokens.json` (внедрить в Remotion).

```yaml
caption_tokens:
  body_font: "Montserrat ExtraBold"   # Oskar-like body
  display_font: "Bebas Neue"          # hooks / titles
  impact_font: "Anton"                # money / huge digits
  accent_hand: "Caveat"               # ≤1x per short
  colors:
    body: "#F5F5F0"
    active: "#FFFFFF"
    key: "#E8C84A"                    # soft gold — 1 key/page
    pain: "#C45C4A"                   # rare — lie/threat only
    money_good: "#3DDC97"             # $1500 class (approved)
  edge:                                # UNIFIED — all faces
    stroke_px: 2.5
    stroke_color: "rgba(0,0,0,0.85)"
    shadow: "0 2px 8px rgba(0,0,0,0.55), 0 0 1px rgba(0,0,0,0.9)"
  layout:
    max_words_per_page: 3             # 2–4 ok; orphan 1s freeze = fail
    safe_bottom_px: 350
    safe_top_px: 220
    safe_right_px: 144
  motion:
    enter_ms: 120
    hold_sync: "word_end"
    exit_ms: 100
    active_fx: "color_only"           # NO scale pop that kills gaps
  roles:
    body: { font: body, size: 64 }
    key: { font: body, size: 72, color: key }
    display: { font: display, size: 96 }
    money: { font: impact, size: 140, letter_build: true }
    sentence: { font: body, size: 48, tracking: 0.04 }
    side_stack: { pos: left|right, lines: 2 }
```

**Правило рынка 2025–26 (Taption / creator consensus + наш handoff):**  
high contrast · **единый stroke** · hierarchy (1 accent) · moderate kinetic · word groups · too many typefaces = chaos.

**Порт из Оскара без slop:**  
side_stack + sentence_on_graphic + text_behind_plate — как **режиссёрские режимы**, не как «ещё 12 шрифтов».

---

## 4. Микро-SFX pack (натуральные, human)

Уже есть: `assets/sfx/{click,typing,whoosh}.mp3`.

### Must-download (Mixkit / Freesound CC0) — search queries

| ID | Файл-цель | Search | Trigger |
|---|---|---|---|
| s01 | `paper-page-turn.mp3` | Mixkit paper / page turn | смена «листа» темы, outro card |
| s02 | `paper-shuffle-soft.mp3` | paper shuffle | список проблем |
| s03 | `book-close.mp3` | book close | финальный тезис |
| s04 | `whoosh-soft-air.mp3` | soft whoosh / airy whoosh | plan change |
| s05 | `whoosh-fast-short.mp3` | fast whoosh transition | punch cut |
| s06 | `ui-tick-soft.mp3` | soft button click / typewriter soft | letter-build glyph |
| s07 | `ui-click-mechanical.mp3` | mechanical click | money settle |
| s08 | `coin-soft.mp3` | bag of coins / coin | money plate |
| s09 | `stamp-hit.mp3` | stamp / impact soft | «решение/смета» |
| s10 | `keyboard-clack.mp3` | keyboard typing soft | code/dashboard b-roll |
| s11 | `notification-soft.mp3` | positive tech alert (тихий) | CTA soft |
| s12 | `swish-cloth.mp3` | cloth swish | whip pan |
| s13 | `riser-short-2s.mp3` | short riser subtle | pre-drop |
| s14 | `impact-low-thud.mp3` | low thud / soft impact | big number land |
| s15 | `hop-ui.mp3` | UI pop / hop | **outro DAVOMI** in |

**Громкость:** SFX −12…−18 dB к VO; музыка bed 0.12–0.16, duck −12…−15 dB под речью.

**Источники:**
- Mixkit SFX: `/free-sound-effects/{whoosh,paper,click,transition,swoosh}/`  
- Freesound: page turn (davidbain/Kodack), UI clicks (Breviceps pack), soft whoosh — **только CC0/CC-BY с логом**.  
- YT Audio Library SFX (Studio) — copyright-safe.

**Запрет:** AI-generated SFX packs, «epic trailer braam» на calm B2B, tension-candidate как default.

---

## 5. Иконки и графика

| Набор | Лицензия | Роль | Как в золото |
|---|---|---|---|
| **Iconify → Lucide / Phosphor / Material Symbols** | open | flat business icons | `api.iconify.design/<set>/<name>.svg?color=%23E8C84A&height=512` |
| Fluent Emoji 3D | MIT | 3D accent (редко) | raw github (уже есть pipeline) |
| 3dicons.co | CC0 | только small | CDN 200px — не для huge plates |
| Hand-drawn layer | свой | стрелки/подчёркивания soft gold | Remotion SVG path / Caveat stroke |

**ERP/O·TIZIM icon shopping list:** factory, warehouse, handshake, chart-line, money, warning, checklist, clock, users, phone, shield, file-text, gear, building.

**Правило:** 3D-мультяшность ≤ 1 раз/ролик; чаще clean flat gold на тёмном.

---

## 6. Музыка (mood = смысл)

| Mood | Когда | Где искать |
|---|---|---|
| **relief / clarity** | short-01 (75M pain → $1500) | YT Audio Library calm, Mixkit ambient soft, Pixabay calm podcast |
| focus / premium pulse | erp-lie honesty | soft cinematic 80–95 BPM, sparse |
| warm trust | outro / CTA | light piano/pads, no vocal |
| tension **редко** | только «ложь/саботаж» peak 2–3 с | не весь ролик |

Правило производства (уже в AGENTS): черновик можно с ref-sound; мастер без чужой трендовой музыки если льём в IG на тренд — карточка `PUBLISH-GUIDE.md`.

---

## 7. B-roll / фото — free stack 2026 (проверено research)

| Source | Res | Attr | Наш статус |
|---|---|---|---|
| **Mixkit** | up to 4K | no | ✅ primary (`fetch_broll.py`) |
| **Pexels** | 4K | no | ключ есть; web CF — API предпочтительнее |
| **Coverr** | 4K | no | loops / clean negative space for text |
| Pixabay | 4K | no | CAPTCHA/CF risk |
| Dareful | 4K cine | CC BY | credit if used |
| Videezy | 4K | varies | check per clip |
| Openverse | photos | CC | Ken Burns stills |

**AI b-roll:** в blueprint **отключён** по закону владельца (natural only). Держать в TOOLING как future budget.

---

## 8. Конвейер (сборочная линия) — время на 1 short

| Stage | Tool | Out | ~time |
|---|---|---|---|
| 1. Moment pick | MOMENTS + vtt | plan md | 15–30m human |
| 2. VO cut | ffmpeg segments | build/NN-cut | 5m |
| 3. Words | `vtt_words.py` | build/NN-words.json | 2m |
| 4. Music pick | library listen 10s under VO | config music | 10m |
| 5. Beat grid | BPM + cut snaps | config | 10m |
| 6. Shot plan | table: t → asset → crop → text role | sheet | 20–40m |
| 7. Asset pull | thumbs→eyes→get | broll/ | 15–30m |
| 8. Remotion text | textengine | layer.webm alpha | 5–15m render |
| 9. Composite | `make_short.py` | short-NN.mp4 | 5–10m |
| 10. QC | contact sheet + 5 keyframes | sheet.jpg | 15m eyes |
| 11. Publish card | md | short-NN-publish.md | 10m |

**Цель factory cadence:** 3–4 поста/нед → ~1 short/день с прогретой библиотекой.

---

## 9. QC gates (до показа владельцу)

### Machine
- [ ] duration matches VO+outro  
- [ ] no black full-frame except intentional  
- [ ] layer alpha not black wall (`-c:v libvpx` before webm)  
- [ ] words from vtt orthography (not whisper text)  
- [ ] digits literal («3–5» not «3»)  
- [ ] safe zones  
- [ ] file size > 0, ffprobe length ok  

### Human eyes (обязательно)
- [ ] half-face? → reject crop  
- [ ] stroke unified all words?  
- [ ] gold only 1 key/page?  
- [ ] CAPS ≤ ~30%?  
- [ ] Caveat ≤ 1×?  
- [ ] orphan word freeze >0.8s without reason?  
- [ ] b-roll answers the **word**?  
- [ ] music mood matches meaning?  
- [ ] SFX human not plastic AI?  
- [ ] outro fade smooth + hop?  
- [ ] anti-slop: every element has «зачем»  

Self-score /10; **<8 → не сдавать**.

---

## 10. Инженерный backlog завода (порядок)

1. **`style/tokens.json` + Page.tsx unified stroke** (handoff short-01 blocker)  
2. Remotion modes: `side_stack`, `sentence`, `text_off`, letter-build settle fix  
3. **SFX pack download** + `assets/sfx-library.json` + hooks in make_short  
4. **Music beds** 3× relief/clarity for short-01  
5. **Call-center multi-person** b-roll replace  
6. Outro Remotion/ffmpeg fade+hop  
7. Optional: plate masks from office windows for text-behind (1 template)  
8. Pexels API fetch path (ключ уже в .env)  
9. Contact sheet auto denser on transitions  
10. Factory runbook script: `python scripts/factory_qc.py NN`

---

## 11. 💡 Сверх задачи — «полка цеха» за 1 день

Если дать 4–6 часов без render short-01:
1. Скачать 15 SFX из §4  
2. 20 b-roll клипов по тегам: office-team, callcenter-multi, factory, money-count, stress-paper, dashboard, handshake, warehouse  
3. 30 flat icons gold Iconify  
4. 3 music beds relief  
5. 1 plate-mask «window mullion» png  
→ следующий short собирается **из полки**, а не «ищут в интернете каждый раз».

---

## 12. Файлы этой research-сессии

| Path | What |
|---|---|
| `research/factory/FACTORY-BLUEPRINT-v1.md` | **этот документ** |
| `style/references/oscar-Qejmj5srmk8/clip-0-51.mp4` | эталон 51с |
| `style/references/oscar-Qejmj5srmk8/audio-0-51.wav` | звук |
| `assets/frames/oscar-Qejmj5srmk8/` | 102×0.5s + keys |
| `style/references/deep-Qejmj5srmk8-text.md` | Gemini pass A |
| `style/references/pass-factory-oscar-*.md` | жёсткие промпты |
| `style/references/deep-Qejmj5srmk8-sound.md` | pass B (если готов) |
| `style/references/deep-Qejmj5srmk8-visual.md` | pass C (если готов) |

---

**Конец blueprint v1.** Дальше: дописать sound/visual passes → STATUS → ждать команду на download pack / rebuild 01.
