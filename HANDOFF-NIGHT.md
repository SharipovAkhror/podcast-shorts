# HANDOFF-NIGHT · checkpoint 1

> Новый чат: `STATUS.md` + этот файл + `NIGHT-HANDOFF-PROTOCOL.md`.

**Роль:** Lead · **Производство:** СТОП  
**Папка:** `C:\Users\User\Documents\GitHub\podcast-shorts`

## Progress

| # | Блок | Статус |
|---|---|---|
| 0 | NIGHT-HANDOFF-PROTOCOL | ✅ |
| 1 | GOTCHAS + START-HERE-ARCHITECT + AGENTS slim + README | ✅ |
| 2 | Bot zfill letter ids | ✅ |
| 3 | smoke_engine.py | ✅ PASS 24/24 |
| 4 | assets/MANIFEST.md + _gen_manifest.py | ✅ |
| 5 | Checkpoint commit | 🔥 this write |
| 6 | FIXME #2 size>48MB reencode helper | ⏳ next |
| 7 | MF-2a docs from speaker_turns | ⏳ |
| 8 | Music shelf tags pass | ⏳ |

## Done (paths)
- `research/factory/NIGHT-HANDOFF-PROTOCOL.md`
- `HANDOFF-NIGHT.md`, `GOTCHAS.md`, `START-HERE-ARCHITECT.md`
- `scripts/telegram_delivery_bot.py` (sid norm)
- `scripts/smoke_engine.py`, `scripts/_gen_manifest.py`
- `assets/MANIFEST.md`
- `AGENTS.md` (gotchas pointer), `README.md`, `STATUS.md`, `ENGINE-FIXME.md`, `PORTABILITY.md`

## Verify
```
cd C:\Users\User\Documents\GitHub\podcast-shorts
$env:PYTHONUTF8=1
python scripts/smoke_engine.py
python scripts/_gen_manifest.py
```

## Next one-liner
Implement ENGINE-FIXME #2: helper reencode if file >48MB (bot or make_short path), no TG send; then MF-2a example config docs.

## Do not
Render shorts, send Telegram, change owner verdicts.
