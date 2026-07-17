# FREE-ASSETS-STACK — стабильные бесплатные источники материалов (2026-07-17)

> Владелец: бюджет 0, только бесплатное; нужен СТАБИЛЬНЫЙ набор источников, чтобы
> материалы для новых подкастов всегда были доступны. Решение — **своя библиотека
> ПЕРВЫМ делом**, внешние источники только чтобы её пополнять. Это делает сборку
> надёжной даже для дешёвой модели.

## Закон №1: LIBRARY-FIRST

Перед любой докачкой — искать в НАШЕЙ библиотеке по тегам. Внешний сервис может
лежать; наша полка — нет. Докачивать ТОЛЬКО если в библиотеке нет подходящего.
Каждую докачку — логировать в library.json (source + license + tags).

## Стек по типам материалов

| Тип | Источник (стабильный) | Метод | Лицензия | Библиотека |
|---|---|---|---|---|
| **B-roll видео** | **Mixkit** | `scripts/fetch_broll.py search/thumbs/get` (curl+UA, `/free-stock-video/<query-через-дефис>/`, 720p) | Mixkit Free | `assets/broll-library.json` |
| **Анимации (вектор)** | **LottieFiles** → `@remotion/lottie` | JSON в `textengine/public/lottie/`, staticFile; см. `ASSET-DATAPACK-2026.md` §0 | Lottie Free (бейдж) | `assets/lottie-library.json` |
| **Музыка** | **Mixkit** (+ вручную: YT Audio Library, Pixabay Music, Uppbeat) | mp3 из библиотеки; новую — разовый ухо-чек владельца батчем (агент не слышит) | Mixkit Free | `assets/music-library.json` |
| **Иконки** | **Iconify API** + Fluent 3D | `api.iconify.design/<set>/<name>.svg?color=%23E8C84A&height=512`; Fluent: `raw.githubusercontent.com/microsoft/fluentui-emoji` | CC0/MIT | `assets/icons-library.json` |
| **Шрифты** | **ЗАФИКСИРОВАНЫ (бренд)** | уже в `assets/fonts/` — НЕ подбирать новые per-подкаст | OFL/Google | — |
| **Фото (редко)** | Openverse | `fetch_broll.py photos` | CC commercial | — |

## ⛔ НЕ работают (не тратить время)

- **Pexels, Pixabay (видео)** — Cloudflare 403 даже с UA; python-urllib режется TLS.
  НЕ пытаться через urllib. (Mixkit покрывает потребность.)
- **3dicons.co** — в открытом CDN только 200px-превью, для крупных плашек не годится.

## Правила надёжности (для дешёвой модели)

1. **Никогда не блокировать ролик на живой докачке.** Нет в библиотеке и Mixkit не
   ответил → взять ближайший по смыслу из библиотеки, отметить в заметке, продолжить.
2. **Шрифты и палитра — не трогать** (бренд: Bebas/Anton/Montserrat/Caveat, soft gold
   #E8C84A). «Новый шрифт под подкаст» = нарушение бренда.
3. **Музыка — СВОЙ трек на каждый ролик** (закон 2026-07-17 v3: не повторять бед между
   роликами — заметно как «сыро»). Выбор из размеченной по слуху полки по метке
   `drive`/`mood`; тон «чуть драйва на спокойной базе» (не крик). Нет метки → DEFAULT
   `beds/drama-156.mp3` + пометить «нужен ухо-чек». Разметка полки — разовый батч-чек
   владельца, НЕ per-video. Наугад ре-рендерами — запрещено (blind-spot).
4. **Растить библиотеку:** каждая удачная докачка остаётся с тегами → в след. раз уже
   library-first. Со временем внешние источники почти не нужны.

## Теги b-roll (растущий словарь)

Сейчас: `promise, money, chaos, stress, callcenter, office, kitchen, ai, multi-person`.
Добавлять по мере тем подкастов (`factory, code, meeting, phone, night, city…`).
Правило тега: отвечает на КОНКРЕТНОЕ слово речи, не «вообще офис».

Связано: [[cheap-model-autonomy-goal]], `CHEAP-MODEL-RUNBOOK.md`, METHODOLOGY §6-7.
