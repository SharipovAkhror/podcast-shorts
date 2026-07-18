# 🚀 HANDOFF → НОВЫЙ ЧАТ (архив short-01)

> **⚠️ НЕ читать первым.** Правда: **`STATUS.md`** → `HANDOFF-2026-07-17.md` → `AGENTS.md`.  
> Этот файл — **история** short-01 (stroke/kinetic/b-roll). P0 закрыты; short-01 = эталон.

**Дата:** 2026-07-16 (конец сессии, контекст переполнен).  
**Проект:** `C:\Users\User\Documents\GitHub\podcast-shorts`  
**Ветка:** master · GitHub private `SharipovAkhror/podcast-shorts`  
**Владелец смотрит только:** `shorts/short-*.mp4` + contact sheets.

---

## 0. Что сделать агенту в НОВОМ чате (порядок)

1. Прочитать **целиком:** этот файл → `AGENTS.md` → `METHODOLOGY.md` → `research/APPROVAL-PACK-v1.md`  
2. Прочитать копилку: `research/INSIGHTS-SHORT-01.md` · `INSIGHTS-SHORT-03.md`  
3. **НЕ** пересобирать 02/03/04, пока short-01 не примут.  
4. **Задача №1:** пересборка **short-01** по блоку §2 ниже (полный редизайн текста + b-roll + music + outro).  
5. Перед render: research (интернет!) + 2–3 кадра-превью текста/outro → утверждение → full render.  
6. Общаться по-русски, **структурно**, один вопрос за раз, STATUS только в `STATUS.md`.

---

## 1. Вердикт текущего short-01.mp4

Файл: `shorts/short-01.mp4` (~37.7 с, v3 с outro) — **НЕ ПРИНЯТ**. Ошибок много.

### 1.1 B-roll call center — провал
- Нужен **call center = много людей**, а не одна женщина.
- Кадр: **не в центре**, пол-лица / один глаз — «очень плохо».
- Сейчас в конфиге: `assets/broll/callcenter.mp4` (одна женщина с ноутбуком).
- **Обязательно:** найти/скачать **team call center** HD (несколько операторов с гарнитурами), кроп по центру группы, без half-face.  
  Канал: Mixkit via `scripts/fetch_broll.py` (Pexels CF). Превью thumbs → глазами → get.  
  Кандидаты локально: `callcenter-team.mp4` (был 360p — **нельзя**), `callcenter-male.mp4` (1080sq, был лаг) — проверить inpoint/fps; лучше **новый** 720p+ multi-person.

### 1.2 Субтитры — «не субтитры, а умные субтитры» (главный провал)
Владелец: *«Я не хочу видеть субтитры, я хочу видеть умные субтитры. Макс, субтитры 10× лучше.»*

| Проблема | Закон на пересборку |
|---|---|
| Жёлтый «бесячий», нет единых границ | **Единый stroke/edge на ВСЕХ шрифтах** (одинаковая толщина/цвет тени). Не «у одного слова чёрная обводка, у другого нет» |
| Каждая буква «разным способом» | Один **design token** тени/stroke на body; active = только цвет, **не** другой edge |
| Появление/стирание кривое | Продумать **кинетику**: вход слова → hold → exit; не «висит одно слово в кадре» |
| Одно слово на кадр скучно | Страницы 2–4 слова, **ритм смены** как у профи (research §4) |
| CAPS / gold хаос | CAPS sparingly; gold **только** на 1 ключевом токене за страницу |
| Нет интонации | Размер/вес = **важность слова** (тон спикера), не random |

### 1.3 Outro DAVOMI → YouTube
- Сейчас: **резкое** появление, «не плавно».
- Нужно: fade/opacity + shadow (CSS-like), **hop/whoosh** SFX (как «кинули блок»), или slow elegant in + SFX + music bed.  
- Сейчас: `make_short.py` `append_outro` — static PNG loop 2.8s — **переделать** (Remotion sequence или ffmpeg fade + audio).

### 1.4 Музыка — «яичная», бесит
- `tension-candidate.mp3` **не подходит** к тону: смысл ролика = «тратят 75 млн, а есть решение за $1500» — **облегчение / ясность / спокойная уверенность**, не cheap tension.  
- Найти **человеческую** composed bed: calm premium, soft, business podcast.  
  Free: YouTube Audio Library, Mixkit ambient soft, Pixabay calm podcast, Incompetech (CC).  
  Слушать глазами владельца / превью 10 с под голос.  
- Music = **часть смысла**, не «какой-то фон».

### 1.5 Что уже ок (не ломать без нужды)
- Структура cut/segments short-01  
- Money letter-build идея ($ + 75M) — **доработать** settle/SFX, не выкидывать  
- Constant feather (не мигающий) — **оставить**  
- Safe-zone IG (низ ≥350, право ≥144)  
- Outro **концепция** «DAVOMI → YouTube» — оставить текст, улучшить motion  
- short-03: монтаж/музыка **нравились** (текст — глобально чинить)  
- short-04: ждать; **обязательно** заменить `smartphone.mp4` (дубль с 03)

---

## 2. Очередь задач short-01 (чеклист нового чата)

### A. Research (ОБЯЗАТЕЛЬНО открыть интернет — владелец злится, что «ни разу не открыл»)
- [ ] Kinetic captions / smart subtitles 2025–26: hierarchy, 1 accent color, unified stroke  
- [ ] 3–5 референс Reels (Oskar-style craft но **тише**) — выписать motion recipe  
- [ ] Music: 3 кандидата calm-premium под «cost → relief» mood, скачать 1–2  
- [ ] B-roll: multi-person call center 720p+, thumbs глазами  

### B. Текст-движок (`textengine/src/CaptionedVideo/Page.tsx` + index)
- [ ] **Unified stroke:** один `WebkitTextStroke` / одинаковый multi-shadow на body+key+active (active = color only)  
- [ ] Убрать «разные края» между Montserrat/Bebas  
- [ ] Kinetic: page enter + word cascade; exit soft; не orphan single word 1s freeze  
- [ ] 2–3 слова/страница, maxWidth safe  
- [ ] Gold sparingly; CAPS only true keys  
- [ ] Tone map (опц. v2): RMS/energy → size (research TOOLING)  

### C. Money
- [ ] Settle last glyph без глюка  
- [ ] Hi-hat/tick SFX layers  
- [ ] Единый edge как у текста  

### D. B-roll 01
- [ ] Multi-person call center, center framed  
- [ ] Проверка: 0.5s contact sheet, нет half-face  

### E. Music
- [ ] Новый трек (не tension-candidate)  
- [ ] music_vol ~0.12–0.16, duck под голос  

### F. Outro
- [ ] Smooth fade/scale 12–20 frames  
- [ ] Hop/whoosh SFX  
- [ ] Music continue soft under outro  

### G. Сдача
- [ ] `python scripts/make_short.py 01 --force-cut`  
- [ ] Contact sheet + keyframes: start b-roll, money, $1500, outro  
- [ ] STATUS.md + вопрос 1/2/3  

---

## 3. Глобальные законы (накопленные, не терять)

1. **Честность цифр** (vtt дословно)  
2. **Face-first**, меньше стока в начале  
3. **No liquid glass / mirror** на subs  
4. **Constant feather**, не мигающий dim  
5. **CAPS ≤ ~30%**, только ключи  
6. **Caveat ≤ 1×** за ролик (не карнавал)  
7. **Шрифты:** body «как Оскар»; громкие редкие — другой face; **единый edge-стандарт**  
8. **Умные субтитры** = иерархия + motion + интонация, не karaoke-лента  
9. **B-roll не дублировать** между роликами  
10. **Outro** все ролики: `DAVOMI → YouTube` (плавно)  
11. **Музыка** = mood смысла; не один трек на всех  
12. **Telegram:** позже отдельный **бот** (не user API)  
13. **Пересборка** только по команде / после превью когда просил  
14. **Research в интернете** — часть работы, не опция  

---

## 4. Research notes (эта сессия, кратко)

### Smart captions (рынок)
- High contrast + **единый stroke** = читаемость (Taption 2025 tips).  
- Hierarchy: body clean; one accent word; **не** 5 font styles в одном кадре.  
- Kinetic: moderate animation; timing with speech; word groups not orphan words.  
- «Too many typefaces = chaos» (creator consensus).

### Music
- Calm podcast beds: Pixabay calm/ambient, YT Audio Library, Mixkit soft, Incompetech.  
- Mood short-01: **relief / clarity / quiet confidence** after «75 mln pain».  
- Avoid generic «tension stinger» under expert calm speech.

### Tone specialist role
Агент = режиссёр **интонации**: каждое слово — вес (тихое / удар / цифра / punch).  
Визуал следует уху, не наоборот.

---

## 5. Карта файлов

| Путь | Зачем |
|---|---|
| `HANDOFF-NEXT-CHAT.md` | **этот файл** — старт нового чата |
| `STATUS.md` | одна страница статуса |
| `AGENTS.md` | системный закон |
| `METHODOLOGY.md` | закон производства |
| `research/INSIGHTS-SHORT-01.md` | копилка 01 |
| `research/INSIGHTS-SHORT-03.md` | копилка 03 + outro + caps/dim |
| `research/APPROVAL-PACK-v1.md` | утверждённые решения (feather, green $, DAVOMI) |
| `shorts/configs/01.json` | конфиг 01 |
| `scripts/make_short.py` | конвейер + outro append |
| `textengine/src/CaptionedVideo/Page.tsx` | текст/money |
| `style/font-samples/sample-A|B|C.png` | обложки Claude (B+C ref) |
| `assets/mocks/preview-01-*.png` | старые превью |
| `shorts/short-01.mp4` | текущий (отклонён) |
| `shorts/short-03.mp4` | монтаж ок, текст глобально |
| `shorts/short-04.mp4` | ждать + сменить phone b-roll |

---

## 6. Утверждённые решения (не переспрашивать без нужды)

| Тема | Решение владельца |
|---|---|
| Dim | Постоянный feather снизу |
| Outro текст | `DAVOMI → YouTube` |
| Money colors | Зелёный $1500 + золото 75M |
| Шрифты | Не тюрьма A/B/C; body Oskar-like; loud rare = other face |
| Telegram | Позже бот |
| short-03 montage | Нравится |
| Process | Инсайты → превью → render |

---

## 7. Первое сообщение агента в новом чате (шаблон)

> Прочитал HANDOFF-NEXT-CHAT.md. short-01 отклонён.  
> Старт: research (b-roll multi call center + music relief-mood + kinetic stroke) →  
> превью 3 кадра → твоё ок → full rebuild 01.  
> Подтверди или уточни приоритет.

---

## 8. Запреты

- Не «упрощать» letter-build/SFX «чтобы быстрее»  
- Не glass/liquid  
- Не 360p b-roll  
- Не tension-candidate снова без прослушки  
- Не дублировать smartphone.mp4 в 04  
- Не render без превью, если владелец просил превью  
- Не сыпать отчётами — STATUS + 1 вопрос  

**Конец handoff. Новый чат начинает отсюда.**
