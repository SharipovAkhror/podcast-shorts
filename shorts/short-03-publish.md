# short-03 — карточка публикации

**Файл:** `shorts/short-03.mp4` (~31.6 с, D-Stack субтитры + честная история + YouTube-концовка)
**Обложка:** `shorts/short-03-cover.jpg` (skeleton sample-B: TADBIRKOR ILOVA / BAZASI YO'Q)

---

## Описание (вставить в IG)

**1-я строка (хук):**
```
Tadbirkor: «Men o'zim mobil ilova yasadim!»
```

**Дальше:**
```
Ko'rsatib beringlar deganda — ilova GPTda yozilgan ekan.
Knopkalarni bossa bo'ladi, lekin orqa tarafi yo'q — bazasi yo'q.
Qayerga ulanganini hech kim bilmaydi.

Vibe codingning ham o'zini ilmi, o'zini yo'nalishi bor —
tugma bosilishi ishlashni anglatmaydi.

O·TIZIM — avtomatlashtirish va ERP, tekshirilgan arxitektura bilan. Savol bo'lsa — Direct.
```

**Хэштеги:**
```
#vibecoding #ai #startup #tadbirkor #uzbiznes #dasturlash #avtomatlashtirish #oTizim
```

---

## Музыка

| | |
|---|---|
| В файле | **Да** — Mixkit free `drama-156` (DEFAULT_OTIZIM bed, тот же что на short-04) |
| Громкость bed | 0.14, под голосом |
| Если в IG хочешь тренд | Выключи звук оригинала → трендовый calm bed, громкость 1–5, «Камера» 100 |

**Примечание:** исходный конфиг (пилотная эра, 13.07) держал непроверенный трек
`motivational-2.mp3` — не с полки по слуху. Заменён на locked-дефолт `drama-156`
без ре-рендера вслепую (закон 2026-07-17, [[music-selection-blind-spot]]).

---

## Обложка
Дизайн-карточка (не кадр): `TADBIRKOR ILOVA / BAZASI YO'Q` (золото) +
«men o'zim yasadim...» + рукописное «...ishlaydimi?».
Собрана `scripts/factory_covers.py 03 --final=A` (блок `cover` в `shorts/configs/03.json`).

---

## Время поста
Вт–Чт 12:00–14:00 или 20:00–22:00 (Ташкент).

---

## Технические правки при сборке (2026-07-17)
- `server-dark.mp4` был мёртвой ссылкой (файл не существовал) → заменён на
  `assets/broll/datacenter.mp4` (проверено глазами).
- `smartphone.mp4` (пилотная эра) — не в теме бренда (человек на диване с чипсами)
  → заменён на `assets/broll/phone/typing-smartphone-hands-39774.mp4` (нейтральный
  крупный план рук, Mixkit, задокументирован в broll-library.json).
- Один сток-план держался 4.9 с (закон 2026-07-17: максимум ~3.5 с) → разбит на
  сток + возврат на лицо.
- Сегмент анекдота продлён на 2.8 с (2077.5→2080.3), чтобы не обрывать фразу
  «hech kimni juda ko'p chalanaliklari bor» на середине — целостность смысла.
- Музыка: непроверенный `motivational-2.mp3` → locked-дефолт `drama-156`.
- Итог 28.8 с контента (31.6 с с outro) — чуть короче нормы 30–45 с: сама история
  в этом окне короче остальных, резать воду в ноль было важнее, чем растягивать.

---

## Safe-zone
Низ ≥340px · право ≥144px · проверено кадрами (хук/панч/финал/outro).
