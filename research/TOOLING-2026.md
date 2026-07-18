# Инструменты 2026: апгрейд конвейера (исследование)

**Дата: 2026-07-15.** Что есть в мире под наши задачи: текст-как-дизайн,
«кто говорит» для стилей субтитров, иконки/SFX/сток/AI-b-roll. Ссылки внизу.

## 1. Текст как элемент дизайна → Remotion (главная рекомендация)

**Проблема:** ffmpeg/ASS упирается в потолок — нельзя нормально делать пружинные
анимации, блоки «из разных мест», смену шрифта в одном слове, тени/глоу,
пословные стили по спикеру. Всё, что владелец описал, — это территория **Remotion**.

- **Что это:** видео программируется на React/TypeScript; рендер локальный
  (headless Chrome), бесплатно для команд ≤3 человек.
- **Готовый старт:** официальный шаблон `remotion-dev/template-tiktok` —
  пословные субтитры с Whisper.cpp из коробки (`createTikTokStyleCaptions()`),
  режимы: word-highlight / typewriter (по буквам!) / fade.
- **Что даёт против ASS:** каждый токен — React-компонент: свой шрифт, вес,
  цвет, тень, spring-поп, вылет с любой стороны, letter-build с физикой;
  можно рендерить **прозрачный оверлей** (ProRes/WebM alpha) и компоузить нашим
  же ffmpeg — т.е. канон не ломается, меняется только текстовый слой.
- **План миграции (не ломая канон):**
  1. Фаза 1: Remotion рендерит ТОЛЬКО текст-слой с alpha → ffmpeg overlay (канон цел);
  2. Фаза 2: цифры-платы и CTA-анимации в Remotion (вместо PIL-скрипта);
  3. Фаза 3 (опц.): вся сборка в Remotion, ffmpeg остаётся для нарезки/аудио.
- Node v24 на машине уже есть. Установка: `git clone` шаблона + `npm i` (~5 мин).

Альтернативы (хуже для нас): Motion Canvas (нет caption-экосистемы),
revideo (моложе, меньше комьюнити), MoviePy (медленно, Python, нет анимаций уровня).

## 2. «Кто говорит» и интонация → whisperX + pyannote

Идея владельца: вопрос интервьюера оформлен иначе, чем ответ героя; интонация
влияет на стиль. Это решается **диаризацией**:

- **whisperX** = faster-whisper (уже стоит) + форс-выравнивание (тайминги слов
  точнее нашего текущего) + **pyannote 3.1** — каждому слову присваивается спикер.
- Для подкаста «двое»: `min_speakers=2, max_speakers=2` — стабильно работает.
- ⚠️ **Блокер:** pyannote-модель гейтована на HuggingFace — нужен бесплатный
  аккаунт владельца + принять условия модели + токен в `.env` (HF_TOKEN).
  Установка тяжёлая (torch, ~2–3 ГБ) — ставить после «да» владельца.
- **Интонация (громкость/пауза):** оценивается без нейросетей — RMS-энергия
  слова из аудио (librosa/numpy) → маппинг: тихо = кегль −20%, громко/пик = капс
  + встряска. Дешёво, делаем сами.
- JSON становится: `{word, start, end, speaker, energy}` → стили в Remotion.

## 3. Иконки и графика («нейтральные, поднимающие»)

| Источник | Лицензия | Что брать |
|---|---|---|
| **3dicons.co** | **CC0, без атрибуции** | 1440+ 3D-иконок в стиле Хартманна (деньги, ракета, график) — рендерить PNG 512+ |
| animatedicons.co | free-тариф | анимированные (Lottie/MP4/GIF) |
| LottieFiles / IconScout | free с атрибуцией / платно | анимированные 3D, Lottie в Remotion вставляется нативно (@remotion/lottie) |
| Lordicon | free-набор | микро-анимации UI (сердечко для CTA «лайк»!) |
| Fluent 3D (уже в assets/icons) | MIT | уже есть 6 шт |

## 4. SFX («успешные», клики, вуши)

- Уже: Mixkit (click/typing/whoosh).
- Добавить: **Pixabay SFX** (без атрибуции), **Zapsplat** (free с аккаунтом) —
  искать: "pop", "ding", "success chime", "soft whoosh", "typewriter key".
- Правило громкости из канона держим: SFX −10…−12 dB относительно голоса.

## 5. Сток и b-roll (замена «стыдного» стока)

| Источник | Тип | Заметки |
|---|---|---|
| **Pexels** | free 4K | основной; кинематографичный поиск по EN-запросам |
| **Mixkit** | free, кураторский | ровный свет, готово без обработки |
| **Coverr** | free | + AI Studio: описал сцену — получил клип |
| Pixabay | free | большой, но фильтровать мусор |
| Artgrid / Storyblocks / Envato | $ | если бюджет — качество выше на голову |

**⛔ AI-b-roll — ЗАПРЕЩЁН (закон владельца 2026-07-17 v3).** Раздел оставлен как
история/факт рынка, но в НАШЕМ проекте генеративное видео (Veo/Sora/Kling/Runway)
использовать НЕЛЬЗЯ — только реальный живой сток (Mixkit) + своя тегированная полка.
Причина: бренд-доверие через ЧЕСТНОСТЬ; «плывущая» AI-картинка = anti-slop. См.
AGENTS.md «Генеративные ассеты запрещены».

## 6. Шрифты

- Montserrat (есть) покрывает узбекскую латиницу и кириллицу — база остаётся.
- Для «рукописных» акцентов (микс шрифтов в одной фразе, как у Хартманна):
  Caveat (есть) + candidates: Kalam, Marck Script (Google Fonts, free, есть кириллица).
- ⚠️ Апострофы узбекской латиницы (oʻ gʻ): drawtext их теряет — в Remotion
  проблемы нет (ещё один довод за миграцию текст-слоя).

## 7. Что ставим / что ждёт решения владельца

| Действие | Статус |
|---|---|
| Remotion template-tiktok (клон + npm i) | можно сразу, бесплатно |
| Пословная энергия (RMS) в align_words | можно сразу, без новых зависимостей |
| whisperX + pyannote (диаризация) | ждёт: HF-аккаунт владельца + 2–3 ГБ |
| ~~AI-b-roll (Veo Lite)~~ | ⛔ ЗАПРЕЩЕНО (закон v3) — не использовать |
| Платный сток (Artlist/Artgrid) | ждёт: бюджет |
| 3dicons PNG-набор под money-темы | можно сразу |

## Источники

- [Remotion TikTok template](https://github.com/remotion-dev/template-tiktok) ·
  [createTikTokStyleCaptions()](https://www.remotion.dev/docs/captions/create-tiktok-style-captions)
- [WhisperX guide 2026](https://localaimaster.com/blog/whisperx-guide) ·
  [pyannote.audio 2026](https://vexascribe.com/pyannote-audio)
- [3dicons.co](https://3dicons.co/) · [Lordicon](https://lordicon.com/) · [animatedicons.co](https://animatedicons.co/)
- [Veo/Kling/Runway цены 2026](https://www.buildmvpfast.com/api-costs/ai-video) ·
  [Veo 3.1 Light $0.05/sec](https://www.mindstudio.ai/blog/what-is-google-veo-3-1-light-5-cent-video-model)
- [Free b-roll sites 2026](https://swarmify.com/blog/best-free-b-roll-websites/) ·
  [Coverr](https://coverr.co/) · [Mixkit](https://mixkit.co/)
