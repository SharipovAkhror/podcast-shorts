# FACTORY SHELF v1 — что лежит на полках (2026-07-16)

Глубокий pull. Natural only (Mixkit + Iconify). Pexels key в `.env` **пустой** — API не использовали.

---

## 1. B-roll (новые multi call center)

| ID | Файл | Оценка глазами | Вердикт |
|---|---|---|---|
| **22987** | `assets/broll/callcenter/people-working-in-a-call-center-22987.mp4` | Open space, **много** операторов, гарнитуры, ночь/стекло | **PRIMARY short-01** |
| **23064** | `assets/broll/callcenter/group-of-people-working-on-a-call-center-23064.mp4` | Команда, мужчина foreground + фон | **ALT** |
| 4658 | man-and-woman… | 2 человека, студия | backup only |
| 4603 | pair employees… | 2 человека | backup only |
| 4610 | woman-and-man… | 2 человека | backup only |
| 34690 / 33429 / 13231 | office team | для других роликов | shelf |

Review contact sheets: `assets/broll/candidates/review-*.jpg`

**Reject for 01:** old `assets/broll/callcenter.mp4` (solo / half-face complaint).

---

## 2. Music beds (`assets/music/beds/`)

| File | Mood label | For short-01? |
|---|---|---|
| **relaxation-127.mp3** | relief-clarity | **YES candidate A** |
| **relaxation-140.mp3** | relief-clarity | **YES candidate B** |
| meditation-138 / 147 | soft | maybe |
| documentary-148 | neutral | maybe |
| space-109 / 139 | ambient | listen |
| science-169 | tech soft | maybe |
| drama-156 | denser | **no for 01** |
| city-135 | urban | no for 01 |

12s previews: `assets/music/beds/previews/`  
**Banned for 01:** `tension-candidate.mp3`

Library log: `assets/music-library.json`

---

## 3. SFX (`assets/sfx/`)

| Path | Count | Notes |
|---|---|---|
| `click.mp3` `typing.mp3` `whoosh.mp3` | 3 legacy | keep |
| `ui/sfx-*.mp3` or renamed | **30 new** Mixkit previews | paper/whoosh/click pages scraped |
| Log | `assets/sfx-library.json` | id + bytes |

Use: short ticks for letter-build; soft whoosh for cuts; hop for outro.  
Levels: −12…−18 dB vs VO.

---

## 4. Icons gold (`assets/icons/flat/`) — 27 SVG

factory, warehouse, handshake, chart-line, money, warning, check, clock, users, phone, shield, file-text, gear, building, bot, headset, server, sparkles + Phosphor variants + ms-ai/payments/bank.

Log: `assets/icons-library.json`  
Color: `#E8C84A`

---

## 5. Gaps (честно)

| Gap | Impact | Next |
|---|---|---|
| PEXELS_API_KEY empty | no Pexels 4K | fill key or stay Mixkit |
| SFX titles sometimes id-only | hard to pick by ear name | name script + listen pack |
| No paper-flip explicitly labeled yet | need ear pass on paper-page SFX | open Mixkit paper ids |
| No YT Audio Library beds | owner Studio later | optional |
| Music not ear-approved by owner | pick A/B after listen previews | your ears |

---

## 6. Scripts added this session

- `scripts/factory_stock_pull.py` — first pass  
- `scripts/factory_pull2.py` — Mixkit CDN + videos + vtt dump  
- `scripts/factory_name_sfx.py` — human titles  
- `scripts/factory_label_assets.py` — music mood tags  
