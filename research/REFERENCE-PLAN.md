# REFERENCE-PLAN.md — план разборов референсов (вернуться обязательно!)

**Решение владельца 2026-07-15: разбираем ВСЕХ, но порциями под лимиты Gemini
(~20 запросов/день free). Этот файл — очередь. Агент: в начале сессии проверь,
что из очереди не сделано — и добери в рамках лимита дня.**

## Школы и цели

| Школа | Зачем нам | Канал |
|---|---|---|
| Оскар Хартманн | энергия, цифры-платы, 3D-иконки, SFX | список: `style/references/oskar-shorts-list.txt` (~55 без deep) |
| Исаев | спокойная русская школа, монтаж | analysis-isaev-* |
| **Diary of a CEO** (Бартлетт) | мировой эталон премиум-подкаст-клипов | `@TheDiaryOfACEO/shorts` |
| **Modern Wisdom** (Williamson) | тихий кинематографичный премиум | `@ChrisWillx/shorts` |
| **Маргулан Сейсембаев** | спокойный бизнес-стиль, аудитория ЦА | shorts-канал `UChU3lfZCyVKtVH2i10T31nw` |

## Сделано промптом v3 (2026-07-15)

| Школа | Видео | Views |
|---|---|---|
| Оскар | c7UAc-STqK0, bp2P7j0NoG8, sUP_ieBzffE, -00EqWnzLlQ, NyuRLze4JWI (270k, пересмотр) | 47–270k |
| Исаев | OZ5sjuN9WGs, vZfHizOFHDg | — |
| DOAC | NhbCBo1KuU8 (1.7M!), QiZnos-JLt8 (409k), -TFM-nSNMxk (427k) | запущено |
| Modern Wisdom | cNzHgXo2cgc (187k), yLcXrmozKcQ (209k) | запущено |
| Маргулан | j8hO2ebanDI (144k), N8bHDPHSGuA (94k) | запущено |

## Очередь (следующие сессии, по 6–10 в день)

0. **ПЕРВЫМ ДЕЛОМ — 2 упавших DOAC (503 сервер, 2 попытки 2026-07-15):**
   NhbCBo1KuU8 (1.7M «Sell your stocks»), QiZnos-JLt8 (409k «Jobs will disappear»).
   Если 503 повторится — попробовать `--model gemini-3.1-flash-lite-preview`.
1. **DOAC ещё 3–4:** maUz94PYgRI (727k), YnLupU8Y7zw (661k), WzGw_GiCLn4 (433k),
   IO1CyhHZtGM (399k) — смотреть именно БИЗНЕС/деньги-темы.
2. **Modern Wisdom ещё 2–3:** 7kdo07ngR5Q (342k), POj2j5tt9OU (165k), umBKM9iGAUs (179k).
3. **Маргулан ещё 2:** ruU6yXcZ9GE (78k), HRrQOcDrjSc (81k).
4. **Хартманн top без deep:** из oskar-shorts-list по убыванию views.
5. Пересмотры v2→v3 хитов: _ZXSJ9FonkY (142k), 1qGu_QYfubE (126k).

## После каждых ~5 новых deep

Синтез агентом (не Gemini): что общего у школы → обновить STYLE-DNA / TEXT-DESIGN /
LAYOUT-DNA. Отдельно вести раздел «почерк команды»: что у них шаблон конвейера,
что ручная работа — это и есть обратная инженерия процесса.

## Лимиты

- gemini-3-flash-preview: ~20/день; запас: gemini-3.1-flash-lite-preview.
- 2026-07-15 израсходовано: ~14. Буфер держать ≥4 на срочное.
