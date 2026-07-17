# SFX + MUSIC shopping list (natural only)

Скачать в `assets/sfx/` и `assets/music/beds/`. Логировать источник+лицензию.

## A. Mixkit (без аккаунта) — приоритет

| # | Категория URL | Что взять (слух!) | Имя файла |
|---|---|---|---|
| 1 | mixkit.co/free-sound-effects/paper/ | page turn single, paper soft | `foley-paper-turn.mp3` |
| 2 | paper/ | paper shuffle soft | `foley-paper-shuffle.mp3` |
| 3 | whoosh/ | soft airy whoosh (не epic) | `trans-whoosh-soft.mp3` |
| 4 | whoosh/ | fast short whoosh | `trans-whoosh-fast.mp3` |
| 5 | swoosh/ | fast small sweep | `trans-swoosh-short.mp3` |
| 6 | transition/ | soft transition | `trans-soft.mp3` |
| 7 | click/ | typewriter soft click | `ui-tick-soft.mp3` |
| 8 | click/ | soft button / UI | `ui-click.mp3` |
| 9 | misc/ | bag of coins touch | `foley-coin-soft.mp3` |
| 10 | misc/ | positive tech alert (тише) | `ui-notify-soft.mp3` |

Уже есть: `click.mp3`, `typing.mp3`, `whoosh.mp3` — не удалять; новые = доп. слои.

## B. Freesound (CC0 only — проверить лицензию на странице)

| Search | Пример | Use |
|---|---|---|
| page turn | davidbain / Kodack book page | смена темы |
| soft whoosh | RescopicSound airy | text in |
| UI click pack | Breviceps clicks | letter-build |
| soft button click | FOSSarts | settle |

## C. Music beds (3 кандидата под short-01 = relief/clarity)

| Mood | Source | Notes |
|---|---|---|
| calm premium podcast | YouTube Studio → Audio Library → mood: calm / inspirational quiet | no vocal |
| soft ambient | Mixkit free stock music → ambient / corporate soft | 80–100 BPM sparse |
| clarity piano/pad | Pixabay music calm | duck under VO |

**Reject:** tension-candidate.mp3, epic trailer, AI-music sites, vocal beds.

## D. Громкости (заводской стандарт)

- VO = 0 dB reference  
- Music bed peak ≈ −18…−22 dBFS; duck −12…−15 dB under speech  
- SFX −12…−18 dB vs VO  
- Outro hop SFX short <150 ms  

## E. После скачивания

```text
assets/sfx/foley/
assets/sfx/ui/
assets/sfx/trans/
assets/music/beds/
assets/sfx-library.json  # id, path, tags, source, license
```
