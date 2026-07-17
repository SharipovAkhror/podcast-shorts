# Caption modes — «умные субтитры» (завод)

Источник: handoff short-01 fail + Oscar `Qejmj5srmk8` 0–51 + market 2025–26.

## Закон

Субтитры = **дизайн-система**, не karaoke-лента.  
Один edge-стандарт. Active = только цвет. Gold sparingly. 2–4 слова/страница.

## Режимы (Remotion)

| Mode | Когда | Layout | Motion | Color |
|---|---|---|---|---|
| `body_flow` | обычная речь | center safe, 2–3 words | cascade in 100–140ms | body→active fill |
| `side_stack` | punch phrase, face free | left or right 2 lines | stagger lines | pain rare / gold key |
| `sentence_graphic` | b-roll/graphic plan | center, tracking+ | type or fade | white on dark |
| `money_build` | digits | huge Anton | letter-build + ticks | gold / green good |
| `text_off` | pure face beat | — | — | — |
| `text_behind` | office windows / plates | text mid + fg mask | slow scale 1→1.03 | red/gold behind glass |
| `edge_word` | single power word | far left/right | pop color | gold or pain |

## Единый edge (обязателен)

```
WebkitTextStroke: 2.5px rgba(0,0,0,0.85)
textShadow: 0 2px 8px rgba(0,0,0,0.55), 0 0 1px #000
```
Одинаково для Montserrat / Bebas / Anton. **Не** разный stroke на active.

## Из Оскара → нам

| Oscar | Port? | How |
|---|---|---|
| Red side stack | yes (calm) | side_stack + soft gold key, not full red |
| Text behind window mullions | yes | text_behind + plate mask |
| Glitch # in word | rare | only AI-threat short |
| Full sentence on globe | yes | sentence_graphic |
| Pure face no text | yes | text_off 1.5–3s |
| Fire red all pain | partial | pain color ≤1 phrase / short |
| Yellow flash cut | soft | 2–4 frame soft gold flash max |

## Anti-slop

- Нет «каждая буква другим способом»  
- Нет orphan freeze 1s  
- Нет 5 typefaces в одном кадре  
- Нет liquid glass  
- Caveat ≤1× / short  
