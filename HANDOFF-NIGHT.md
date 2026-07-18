# HANDOFF-NIGHT · checkpoint 2 · **ОТКРОЙ НОВЫЙ ЧАТ**

> Триггер handoff: ≥4 крупных блока + rebase-конфликт с origin + длинная сессия  
> (эвристика NIGHT-HANDOFF-PROTOCOL, % CLI не всегда виден).

**Роль следующего:** Lead · **Производство:** СТОП  
**Папка:** `C:\Users\User\Documents\GitHub\podcast-shorts`

## Прочитай в новом чате
1. `STATUS.md`
2. Этот файл
3. `research/factory/NIGHT-HANDOFF-PROTOCOL.md`

## Done (ночь)
| Что | Где / коммит |
|---|---|
| 70% protocol | `NIGHT-HANDOFF-PROTOCOL.md` |
| HANDOFF live | этот файл |
| Onboarding slim | GOTCHAS, START-HERE-ARCHITECT (origin a85a82f + merge) |
| Bot letter sid | `norm_sid` in telegram_delivery_bot |
| TG >48MB reencode | `_prep_video` TG_MAX_BYTES — FIXME #2 closed |
| smoke_engine | origin fixtures, PASS |
| MANIFEST | `assets/MANIFEST.md` + `_gen_manifest.py` |
| MF-2a doc | `research/factory/MF-2a-SPEAKER-TURNS.md` |
| Specs (origin) | STYLE-PASS, BIZNES-VIZ, CRITIC-PROTOCOL |
| Roles≠models | AGENT-ROLES earlier |

## Next (новый чат, по приоритету)
1. `python scripts/smoke_engine.py` — убедиться PASS
2. Style-pass thin code по `STYLE-PASS-SPEC.md` (без master render) **или**
3. Critic loop dry-run на short-10 sheet (только чтение кадров)
4. Music shelf: drive beds tags / unused
5. Не: make_short полных роликов, send TG без команды

## Verify
```
cd C:\Users\User\Documents\GitHub\podcast-shorts
$env:PYTHONUTF8=1
python scripts/smoke_engine.py
python scripts/_gen_manifest.py
git log --oneline -5
```

## Git note
Был rebase conflict с `a85a82f` (другой агент сделал похожий харнесс).  
Слито: master ahead of origin. Stash мог остаться: `git stash list`.

## Do not
Рендер masters · Telegram send · вердикт short-10 за владельца
