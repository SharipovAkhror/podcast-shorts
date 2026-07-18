# MF-2a — speaker_turns из vtt (`>>` маркеры)

> Кусок MULTI-FORMAT-PLAN без pyannote / HF_TOKEN.  
> Код уже есть: `scripts/vtt_words.py` → `speaker_turns(vtt, t0, t1)`.

## Что делает

YouTube captions ставят `>>` (в vtt часто `&gt;&gt;`) на смене спикера.
Функция режет окно `[t0, t1)` на turns: `{start, end, turn, spk}` где
`spk` = A/B **по чередованию** (не «кто на экране» — глаз/конфиг потом).

## CLI

```bash
PYTHONUTF8=1 python scripts/vtt_words.py turns podcast/podcast.uz.vtt 504.9 635
```

## Пример выхода (схема)

```
 504.96 -  512.10  turn 0  ~A
 512.10 -  530.40  turn 1  ~B
 ...
```

## Куда в конфиг (черновик, make_short ещё может не читать)

```json
{
  "id": "10",
  "segments_full": [[504.96, 635.0]],
  "speaker_spans": [
    {"start": 0.0, "end": 7.1, "spk": "A", "crop_x": 360},
    {"start": 7.1, "end": 25.4, "spk": "B", "crop_x": 720}
  ]
}
```

`start/end` здесь — **на часах нарезки** (0 = начало cut), не absolute vtt.
Пересчёт: `cut_t = vtt_t - segment_start`.

## DoD MF-2a

- [x] parser `speaker_turns` + CLI `turns`
- [ ] make_short / Remotion читают `speaker_spans` → per-speaker crop
- [ ] глаз: A/B не перепутаны на 1-м longform с 2 спикерами

## Не путать

- Это **не** диаризация pyannote (DIA-1, ждёт HF).
- A/B — hint; владельцу/режиссёру править crop_x в конфиге.
