Ниже представлен технический план (Blueprint) контент-фабрики «O·TIZIM». Это система для потокового производства премиальных вертикальных видео в стиле «Тихого эксперта» (Calm Premium Expert) с использованием существующего стека (Remotion, ffmpeg, Mixkit) и бесплатного инструментария 2025–2026 гг.

---

## 1. СЛОИ АКТИВОВ (ASSET LAYERS)

Для обеспечения премиального вида без бюджета, мы создаем локальную библиотеку, разбитую по папкам. Тегирование производится в названии файла (напр. `money_factory_dark_001.mp4`).

| Layer | Purpose | Free Sources (2025-26) | Folder Path | Tagging Scheme |
| :--- | :--- | :--- | :--- | :--- |
| **B-Roll Video** | Визуализация метафор | Pexels, Pixabay, Mixkit | `/assets/video/` | `[topic]_[mood]_[id]` |
| **Ken Burns Stills** | Статичные фото с зумом | Unsplash (Business/Industrial) | `/assets/stills/` | `[keyword]_[color_tone]` |
| **UI/ERP Assets** | Скриншоты интерфейса Odoo | Собственные (O·TIZIM) | `/assets/ui/` | `[module]_[action]` |
| **Icons (3D/Flat)** | Акценты на понятиях | Remix Icon, Lucide, Flaticon | `/assets/icons/` | `[name]_[style]` |
| **SFX Foley** | Микро-отклики (клики, шум) | Zapsplat, Freesound, Pixabay | `/assets/sfx/` | `[action]_[intensity]` |
| **Ambient Music** | Фоновый ритм (без вокала) | YouTube Audio Lib, Mixkit | `/assets/music/` | `[bpm]_[mood]` |
| **Luts/Overlays** | Единый цветокор (Grading) | FreshLuts (Free section) | `/assets/presets/` | `[tone]_[contrast]` |

---

## 2. ТОКЕНЫ ДИЗАЙНА ТИТРОВ (Design Tokens)

Для Remotion-движка используем строгую конфигурацию, чтобы текст выглядел «дорого» и читабельно на любом фоне.

```yaml
# Caption System v1.0 (O·TIZIM)
typography:
  body_font: "Manrope" # Чистый, премиальный, поддерживает узбекский/латиницу
  display_font: "Manrope ExtraBold"
  font_weight: 800
  line_height: 1.1

visuals:
  stroke_px: 4
  stroke_color: "#000000" # Закон единой обводки: всегда черный контур для контраста
  shadow_stack: "0px 4px 10px rgba(0,0,0,0.5)"
  accent_color: "#E2B808" # Приглушенное золото (Premium Gold)
  active_color: "#FFFFFF" # Основной цвет слова в моменте
  passive_color: "rgba(255,255,255,0.4)" # Цвет неактивных слов

timing:
  max_words_per_page: 3
  enter_ms: 100 # Мгновенное появление без дешевых анимаций
  exit_ms: 50
  safe_bottom_px: 300 # Зона выше интерфейса Reels/TikTok
```

---

## 3. MICRO-SFX СПЕЦИФИКАЦИЯ (15 обязательных звуков)

Использовать только естественные звуки. Избегать «мультяшных» эффектов.

1.  **Deep Whoosh Soft** (переход камеры) — Поиск: "Cinematic low whoosh".
2.  **Paper Slide** (появление плашки) — Поиск: "Paper friction fast".
3.  **UI Click (Mechanical)** (акцент на иконке) — Поиск: "Keyboard click blue switch".
4.  **Analog Camera Shutter** (стоп-кадр) — Поиск: "Vintage shutter".
5.  **Sub Bass Hit** (важный тезис) — Поиск: "Deep boom cinematic".
6.  **Page Turn** (смена темы) — Поиск: "Book page flip".
7.  **Data Processing Hum** (фоном при UI) — Поиск: "Server room ambience".
8.  **Marker Scribble** (выделение слова) — Поиск: "Sharpie draw".
9.  **Metallic Clang (Damped)** (ERP/Завод) — Поиск: "Steel hit muffled".
10. **Typing Fast** (появление кода/текста) — Поиск: "Laptop typing fast".
11. **Glitch (Short/High)** (помеха) — Поиск: "Digital glitch click".
12. **Cash Register (Simple)** (деньги/прибыль) — Поиск: "Register bell".
13. **Fabric Rustle** (движение в кадре) — Поиск: "Cloth movement".
14. **Glass Tap** (ясность/аналитика) — Поиск: "Wine glass finger tap".
15. **Nature Wind Low** (для тихих пауз) — Поиск: "Soft wind breeze".

---

## 4. СИСТЕМА ГРАФИКИ И ИКОНОК

*   **Набор:** `Lucide Icons` или `Remix Icon` (линейные, тонкие).
*   **Правило ERP-бренда:** Никаких 3D-человечков или ярких эмодзи.
*   **Recoloring:** Все иконки прогоняются через фильтр Remotion или CSS `filter: drop-shadow(...)` с цветом `#E2B808` для золотого свечения.
*   **Темы:** "Factory", "Chart-line", "Shield-check", "Zap", "Layers".

---

## 5. КОНВЕЙЕР СБОРКИ (Assembly Line)

1.  **Selection:** Аналитик отсматривает подкаст, выбирает "золотой" фрагмент (45-60 сек).
2.  **VO Cut:** Обрезка аудио, удаление «э-э-э» (ffmpeg).
3.  **Alignment:** Генерация `uz_latn.vtt` через Whisper (или podcast.uz).
4.  **Shot Plan:** В Google Таблице размечаются ключевые слова и метафоры (напр. "завод" -> видео 042).
5.  **Asset Pull:** Автоматический или ручной подбор видео из папки `/assets/`.
6.  **Remotion Engine:** Сборка `Text Layer` (синхронизация по VTT).
7.  **Composite:** ffmpeg накладывает B-roll поверх говорящего в моменты метафор.
8.  **Audio Ducking:** Авто-понижение музыки на -18dB под голосом.
9.  **QC Render:** Генерация превью-сетки (9 кадров) для быстрой проверки.

---

## 6. QC CHECKLIST (Контроль качества)

*   [ ] **Текст:** Нет ли наползания на лицо? (Safe zones).
*   [ ] **Орфография:** Проверка узбекской латиницы (особенно буквы O‘, G‘, Sh, Ch).
*   [ ] **Синхрон:** Текст появляется в момент начала звука слова, а не после.
*   [ ] **Цвет:** B-roll не ярче основного видео (использовать Overlay-затемнение 20%).
*   [ ] **Звук:** Музыка не перебивает голос (пики голоса на -3dB, музыка на -21dB).

---

## 7. ПРАВИЛА ANTI-AI-SLOP (Запреты)

Чтобы сохранить статус "Premium Expert", системе ЗАПРЕЩЕНО:
1.  Использовать сгенерированные AI видео (Sora/Luma), где плывет анатомия или физика.
2.  Использовать стоковые фото с "пластиковыми" улыбающимися людьми.
3.  Применять автоматические субтитры с прыгающими эмодзи вместо слов.
4.  Использовать AI-голоса (только оригинальный голос эксперта).
5.  Использовать слишком насыщенные (кислотные) градиенты.

**Результат:** Чистое, информативное видео, которое продает экспертизу O·TIZIM как серьезного ERP-интегратора, а не инфобизнес-проект.