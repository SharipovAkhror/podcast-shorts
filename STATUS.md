# СТАТУС · 2026-07-19 · Lead · Oson Ish топ-3 СДАНЫ

## Сессия
- **роль: Lead** (явная команда: только топ-3)
- O·TIZIM производство: пауза; эксперимент Oson Ish — выполнен

## Сейчас
**Топ-3 Oson Ish в TG Roliklar**, ждут вердикта.

| # | Тема | Окно | Длит | Файл |
|---|---|---|---|---|
| 21 | Agent oyligi 6–7 mln | 06:46–07:08 | ~25с | shorts/short-21.mp4 |
| 22 | Load control | 09:04–10:04 | ~63с | shorts/short-22.mp4 |
| 23 | Aviamexanik 9–10 mln | 28:20–29:27 | ~70с | shorts/short-23.mp4 |

### Тех
- source: build/osonish-6uZuij/source-hd.mp4 (720p)
- vtt: build/osonish-6uZuij/podcast.uz.vtt
- configs: shorts/configs/21.json … 23.json
- engine: landscape FACE crop fix; money ranges 6-7 / 9-10

### Один вопрос
**A** все ок · **B** правки (номер) · **C** стоп

## Проект-фаза (Opus, утро 2026-07-19) — улучшение без генерации
- **Вердикт владельца на 21–23 получен: БРАК по стилю** — тот же шрифт/цвет/звук,
  что O·TIZIM → новый ЗАКОН стиль-профилей: `style/STYLE-PROFILES.md`.
- **P0 баги субтитров** (отставание + наложение плат): диагноз по коду и план —
  `ENGINE-FIXME` §3–4. НЕ рендерить массово до фикса.
- Секьюрити-скан чист (.env вне git, токенов в файлах нет) · smoke 9/9 PASS.
- Gemini-квота запряжена: `research/GEMINI-PASS-2026-07-19.md` (Mohir.ai —
  проверить как узбекский ASR). Whisper large-v3-turbo готов к тестам таймингов.

### Рабочая папка
`C:\Users\User\Documents\GitHub\podcast-shorts`
