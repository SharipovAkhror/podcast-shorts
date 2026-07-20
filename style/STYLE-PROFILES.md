# STYLE-PROFILES — закон: каждый подкаст = СВОЙ стиль · 2026-07-19 (Opus)

> Владелец (голосом, увидев Oson Ish 21–23): «один и тот же шрифт, те же цвета,
> те же звуки — это полностью другая сфера, другой человек, другое видение.
> Полностью измени: новые подкасты — для каждого разное». Это ЗАКОН.

## 1. Закон

1. **O·TIZIM-стиль** (Bebas/Anton/Montserrat/Caveat · soft gold `#E8C84A` ·
   SFX click/whoosh/typing · спокойный премиум) — **ТОЛЬКО для контента O·TIZIM.**
2. **Новый подкаст/клиент = новый стиль-профиль**: свои шрифты, свой акцентный
   цвет, свой SFX-набор, своя музыкальная полка, свой тон под СФЕРУ контента.
3. Перед ПЕРВЫМ роликом нового подкаста агент делает **2–3 стиль-пробы**
   (статичные кадры одной фразы: шрифт+цвет+плата) → владелец выбирает →
   профиль фиксируется JSON'ом. Без утверждённого профиля ролики не собирать.
4. Повтор чужого профиля на новом подкасте = брак (как reuse b-roll).

## 2. Что такое профиль (schema v1)

`style/profiles/<podcast_id>.json`:

```json
{
  "id": "osonish",
  "sphere": "работа/вакансии, массовая аудитория",
  "tone": "живой, энергичный, дружелюбный — НЕ премиум-тихий",
  "fonts": { "heading": "Unbounded", "body": "Golos Text", "accent": null },
  "palette": {
    "accent": "#4EC9F5",
    "money_pos": "#50FF50",
    "text": "#FFFFFF"
  },
  "money": { "unit_suffix": "mln / oy", "currency": "so'm" },
  "sfx_set": "sets/pop-ui",
  "music_tags": ["upbeat-light", "drive"],
  "caption_lang": "uz-latn",
  "function_words": "uz"
}
```

Поля с дефолтами: отсутствие поля = значение O·TIZIM (обратная совместимость,
старые конфиги работают без изменений).

## 3. Внедрение в движок (план, паттерн уже обкатан)

Тем же путём, что chapters/key_takeaways (pass-through, D-Stack не ломаем):
1. `shorts/configs/NN.json` → поле `"style_profile": "osonish"`.
2. `make_short.py gen_words()` читает `style/profiles/<id>.json` и вкладывает
   блок `style` в `NN-words.json`.
3. `index.tsx` берёт `data.style` (дефолт = O·TIZIM), передаёт в `Page.tsx`.
4. `Page.tsx`: цвета/шрифты/moneySpec/unit — из props, НЕ из констант.
   (Сейчас захардкожено — ENGINE-FIXME §5: SOFT_GOLD, «1500»→«$1500/oy»,
   «6-7»→«6–7M», FUNCTION_WORDS, Anton/Montserrat.)
5. SFX: `staticFile("sfx/" + style.sfx_set + "/click.mp3")` — наборы в
   `assets/sfx/sets/<name>/` (click/whoosh/typing аналоги, скачать 2–3 набора).
6. Guard в `make_short.py`: `config.vtt` указывает на ЧУЖОЙ подкаст (не
   `podcast/podcast.uz.vtt`), а `style_profile` пуст или `otizim` →
   `FAIL: new podcast requires own style_profile (STYLE-PROFILES.md)`.

## 4. Шрифтовая полка (расширить охват тем)

База для проб (Google Fonts, кириллица + узбекская латиница с oʻ/gʻ — проверять
рендер апострофов PIL/Remotion, не drawtext):
- Заголовочные: Unbounded, Oswald, Russo One, Bebas Neue, Anton, Alfa Slab One.
- Основные: Golos Text, Onest, Manrope, Inter, Montserrat.
- Акцент/характер: Caveat (рукопись), Bitter/PT Serif (серьёз), Comfortaa (мягкость).
Правило: профиль берёт 2 (максимум 3) роли; сочетание проверяется стиль-пробой
глазами владельца. Полку пополнять по мере новых сфер (медицина, спорт, юмор…).

## 5. Первый кандидат — профиль «osonish»

Сфера: работа/вакансии, «сколько платят» — массовый зритель, не B2B-премиум.
Предложение для проб (3 варианта на выбор владельцу, ПОСЛЕ фикса P0-багов):
A) Unbounded + Golos, электрик-синий акцент; B) Oswald + Manrope, тёплый оранж;
C) Russo One + Inter, лаймовый акцент. SFX: лёгкие UI-попы (не typing-клавиатура).

## 6. Связанные фиксы (делать вместе)

- ENGINE-FIXME §3 (лаг субтитров) и §4 (наложение money-плат) — ✅ FIXED 2026-07-20.
- ENGINE-FIXME §5 (вынос хардкода) — ✅ FIXED 2026-07-20: `style/profiles/*.json`,
  `scripts/style_profile.py`, Remotion `styleProfile.ts` + Page/index.
- Whisper **large-v3-turbo** уже скачан владельцем: `python scripts/transcribe.py
  <audio> uz large-v3-turbo` — использовать для калибровки таймингов (offset)
  и как fallback-тайминги, текст — из vtt/плана.

## 7. Статус внедрения (2026-07-20)

| Шаг | Статус |
|---|---|
| Schema + `otizim.json` / `osonish.json` | ✅ |
| `make_short` → `style` в words.json | ✅ |
| Guard: чужой vtt без своего профиля | ✅ |
| Page/index/SFX из props | ✅ |
| SFX sets otizim + pop-ui | ✅ |
| Конфиги 21–23 → `style_profile: osonish` | ✅ |
| Стиль-пробы A/B/C владельцу | ⬜ следующий шаг (не код) |
| Unbounded/Golos на полку | ⬜ по выбору пробы |
