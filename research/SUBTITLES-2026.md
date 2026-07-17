# SUBTITLES-2026.md — грамматика субтитров short-form (research + наш выбор)

> Сделано 2026-07-17 (Opus). Причина: владелец «субтитры очень-очень плохо».
> Это reference-документ. Правки — сюда + в METHODOLOGY §5.

## 1. Диагноз текущего движка (что чинить)

`textengine/src/CaptionedVideo/Page.tsx` до пересборки красил слова по ролям
**внутри строки**:
- `KEY_WORDS` (call, center, avtomatizatsiya, million, intellekt…) → КАПС + Bebas;
- `densePage` (3+ слов) переключал ключи между Bebas(dense)/Montserrat(sparse);
- активное слово раньше делалось scale-попом → наезд на соседей.

Итог: в одной фразе смешаны капс/строчные, Bebas/Montserrat, разные размеры →
глаз ловит скачки, а не читает. Это запрещённый бренд-«AI-slop».

## 2. Что говорит рынок 2026 (для нашей ниши «премиум/спокойно»)

Сведено из обзоров caption-стилей и стандартов читаемости (источники внизу):

| # | Принцип | Наше применение |
|---|---|---|
| 1 | Один шрифт на речь, без капс/шрифт-скачков | Montserrat ExtraBold везде; Bebas/Anton — только заголовки/money |
| 2 | Активное слово — **только цветом** (не размером) | soft gold #E8C84A на активном, остальное белое; scale убрать |
| 3 | 2–4 слова/экран, держать 700–900 мс | пагинатор: 3–5 слов, `SWITCH_CAPTIONS_EVERY_MS≈1600` (ок) |
| 4 | ≤ 2 строки, центр для Reels/Shorts | центр (вкус владельца совпал с трендом) |
| 5 | 12–18 CPS комфорт, >20 CPS нечитаемо; мин 1.5 с | money-плата ≥0.5 с, речь-страница ~0.7–1.6 с |
| 6 | Единый stroke/edge на всех ролях | READABLE_SHADOW/ACTIVE_SHADOW — один edge |
| 7 | Тренд: рукописные аннотации (стрелки/подчёркивания) поверх чистых титров | наш Caveat-слой + «от руки» золотом (банк идей) |

### Числа: цифрами или словами?

Стандарты вещания (Netflix/Capital/TED): 0–10 словами, 11+ цифрами, не мешать
в одном предложении. **НО** это для длинного контента и доступности.
Для нашего короткого формата + бренда, где **цифра = удар**, правило иное
(и владелец подтвердил):
- **Считаемые числа речи → цифрами**: «to'rtta beshta» → **4–5**, «uch-besh» → 3–5.
- **Крупные суммы → отдельной Anton-платой**: 75M / oy, $1500 / oy.
- Дословность-закон сохраняется: диапазон = диапазон (см. METHODOLOGY §2).
- Слова-артикли («bir» = «один/некий») НЕ превращаем в «1» — только счёт.

## 3. Наши 4 стиля (превью: assets/mocks/substyle-*.png)

Генератор: `scripts/factory_subtitle_styles.py`. Все делят: один шрифт, центр,
цифры, единый edge. Отличие — выделение активного слова:

- **A · Tinch** — всё белое, активное золото, без рамок. Самый тихий/дорогой.
  → рекомендация для нашего бренда.
- **B · Karaoke** — фраза целиком: сказано=бело, актив=золото, дальше=тускло.
- **C · Pill** — активное в золотой плашке (тёмный текст). Бодрее, ближе к TikTok.
- **D · Stack** — тихая строка + крупный Anton-удар снизу. Для money-драмы.

Money-плата (общее): `assets/mocks/substyle-money.png`.

**Выбор владельца (2026-07-17): D — Stack.** Портирован в движок:
`Page.tsx` (splitStack: тихий lead + Anton-punch), `index.tsx` (MAX_WORDS=4).
Умный ритм: строки на служебном слове (u/va/biz/narsani…) — тихие без удара.
Числа цифрами через fixups. short-01 пересобран, ждёт вердикта владельца.
Грамматика закреплена в METHODOLOGY §5.

## 4. Источники

- vexub.com/blog/best-subtitle-styles-social-media
- vfxai.com/blog/trending-caption-styles-for-2026
- fontmirror.com — typography trends short-form AI video
- influencers-time.com — kinetic typography retention TikTok/Reels
- opus.pro/blog/video-captions-for-maximum-readability
- clickyapps.com — caption timing WPM best practices
- subtitling.net/standards/subtitle-reading-speed (17 CPS порог)
- Netflix / Capital Captions / TED / Khan Academy — number style guides
