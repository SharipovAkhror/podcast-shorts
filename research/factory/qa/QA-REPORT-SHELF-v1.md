# QA REPORT — FACTORY SHELF v1 (short-01 rebuild readiness)

**Auditor:** quality gate (harsh)  
**Date:** 2026-07-16  
**Scope:** shelf inventory + SHORT-01 plan + contact sheets + on-disk assets  
**Not in scope:** video render, asset deletion  

**Brand laws enforced:** natural only · calm premium / soft gold `#E8C84A` · face-first · honest digits `75M` / `4–5` / `$1500` · multi-person headset call-center (full faces) · music relief/clarity not tension · human micro-SFX  

---

## Score /10 (overall shelf readiness for short-01 rebuild)

### **5.5 / 10**

**Why not higher:** bulk assets *exist* (multi call-center, gold icons, Mixkit beds, paper/click/whoosh dumps), but the shelf is **not pick-ready**. Titles are garbage IDs, music is **filename-mood not ear-verified**, claimed 12s previews **do not exist on disk**, blueprint must-SFX (hop/outro, coin, stamp, soft ding) **not stocked**, plan screen digits **not locked** to brand form, library tags missing faces/mood/res. A human editor still cannot assemble short-01 without a second hunting pass.

**Bar from blueprint:** self-score **&lt;8 → не сдавать**. Shelf is under that bar for rebuild.

---

## Pass (what is good enough)

1. **Natural-only stack** — Mixkit video/SFX/music + Iconify SVG. No AI video/music/images on the short-01 shelf path. Correct brand law.
2. **Multi call-center pull is real on disk**  
   - `assets/broll/callcenter/people-working-in-a-call-center-22987.mp4`  
   - `assets/broll/callcenter/group-of-people-working-on-a-call-center-23064.mp4`  
   - backups 4658 / 4603 / 4610 present  
   - Contact sheets `review-22987.jpg`, `review-23064.jpg`, `review-4658.jpg` exist and are inspectable.
3. **Old solo risk flagged** — shelf correctly rejects legacy `assets/broll/callcenter.mp4` for short-01.
4. **Plan shot table names real files** that exist:  
   - money `assets/broll/money/counting-bills-18296.mp4`  
   - AI `assets/broll/ai/robot-eyes-20961.mp4`, `code-screen-10325.mp4`  
   - `assets/broll/datacenter.mp4`
5. **Icons pack** — 27 SVGs under `assets/icons/flat/`, color **`#E8C84A`** verified in SVG stroke/fill (e.g. `money.svg`). Library matches disk. Business set (factory, warehouse, handshake, headset, bot, server…) is usable.
6. **Music volume of beds** — 10 Mixkit beds on disk including `relaxation-127.mp3` and `relaxation-140.mp3`; tension-candidate correctly banned in plan/shelf text.
7. **SFX raw mass** — 30 new Mixkit previews (11 paper foley + 12 ui click + 7 whoosh trans) + 3 legacy (`click.mp3`, `typing.mp3`, `whoosh.mp3`). Folder taxonomy `foley/` `ui/` `trans/` is a start.
8. **SHORT-01 plan structure** — owner-facing, render blocked until OK, honest-number table, face-first beat grid, VO cleaned vs raw Whisper. Right *process* even if copy/pack incomplete.
9. **Honesty about some gaps** — shelf §5 admits id-only SFX titles, no ear-approved music, empty Pexels key. Partial self-awareness (still overclaims elsewhere).

---

## Fail (must fix before render)

1. **SFX catalog is unusable for production pick**  
   - Titles in `assets/sfx-library.json` are **`"paper 1097"`, `"click 1109"`, `"whoosh 1485"`** — useless Mixkit IDs, not human names.  
   - Scripts `factory_name_sfx.py` / `factory_label_assets.py` exist and are *claimed* in shelf §6 as “human titles”, but **library still id-only**. Naming failed or was never successfully applied.  
   - Blueprint must-pack missing as named/ear-picked files: **hop-ui (outro)**, coin-soft, stamp, notification-soft, book-close, keyboard soft, soft ding settle. **No hop/pop on disk at all** (grep empty outside icon noise). Outro plan says hop — shelf cannot deliver.

2. **Music not ear-verified; previews overclaimed**  
   - All entries `score_name: 0`. Mood `relief-clarity` for 127/140 is **regex on title “Relaxation”**, not listening under VO.  
   - Shelf claims `assets/music/beds/previews/` 12s cuts — **folder does not exist**. Cannot A/B in 12s without making them.  
   - Plan still **A or B** — no single locked bed for short-01.

3. **Plan screen digits not locked to brand law**  
   - Brand / owner law: **`75M` / `4–5` / `$1500`**.  
   - Plan §2.2: `75 000 000` **or** `75M` (“одно выбрать”) — **not chosen**.  
   - Plan: **`$1 500`** (space) vs brand **`$1500`**.  
   - Must lock one on-screen form before Remotion tokens.

4. **Caption source of truth split risk**  
   - Clean plan §2.1 is good.  
   - `research/factory/qa/short-01-vtt-words.txt` and `short-01-full-text.txt` are **Whisper garbage**: `tokina`, `ishlatadida`, `biznesni egasi`, `75 millionni`, `To'rttami`, `sunni`, `polnost unchilik`, **`15 yaring`**, `xarajot`, `tokinlarga`.  
   - If pipeline feeds VTT/full-text into captions instead of plan §2.1 → **instant fail** on honesty and orthography.

5. **B-roll library tags incomplete vs blueprint law**  
   - Blueprint: tag without topic/mood/**faces(0/n)**/res = garbage.  
   - Call-center rows have only `callcenter` + `multi-person` — **no faces count, no crop_x recommendation, no res, no mood, no “primary for short-01”**.  
   - 4658 (2-person studio) tagged same as real floor multi — **tag inflation**.

6. **9:16 crop not proven on contact sheets**  
   - Review sheets are 16:9 strip grids. No vertical crop preview for 22987. Risk: aggressive center crop → woman solo / half-face (exactly the brand failure mode).

7. **SFX not mapped to short-01 triggers**  
   - Plan says “soft tick ui-*.mp3 / whoosh / hop” without **chosen filenames**. Editor must open 30 random IDs by ear mid-render — not factory.

---

## Risks (medium)

| Risk | Why medium | Impact if ignored |
|---|---|---|
| 22987 profiles dominate mid/end frames | Man often side; FG woman looks down | Half-face feel after crop |
| `robot-eyes-20961` sci-fi vs calm B2B | Blueprint: robot only if AI topic — OK for line, but glowy eyes can read as slop | Tone clash with soft gold honesty |
| Paper SFX may be loud/long (110k–310k bytes) | No duration/level QC | Mask VO or feel cartoony |
| Tiny clicks (1124 = 3.2KB, 1120 = 5KB) | May be clicks or silence/clipped | Letter-build ticks dead |
| Music 127/140 could still be New-Age pad or soft tension under VO | Name ≠ mix | Mood law violation |
| PEXELS empty | Shelf honest; blueprint sometimes says “ключ есть” | Doc drift; no 4K alt |
| Icons unused in shot plan | 27 gold SVGs stocked but short-01 plan never places one | Dead shelf work for 01 |
| Russian loan on screen `POLNOSTYU JAVOB` | Matches speech; may look non-premium / half-RU | Owner taste risk |
| No plate/mask for text-behind | Blueprint T2 not stocked | Oscar depth not available |

---

## Concrete fix list (ordered, actionable paths)

1. **Lock on-screen digits in** `research/factory/SHORT-01-PLAN-FOR-OWNER.md` §2.2 / §2.3:  
   - `75M` (or full `75 000 000` — pick **one**)  
   - `4–5`  
   - `$1500` (no thin space)  
   Match brand law exactly.

2. **Freeze caption source:** pipeline must read plan §2.1 only. Add assert / note that `qa/short-01-vtt-words.txt` and `short-01-full-text.txt` are **timing/reference only**, never glyph source. Optionally write `build/01-words-clean.json` from plan.

3. **Ear-pass music (human, 60s each under VO duck):**  
   - Files: `assets/music/beds/relaxation-127.mp3`, `relaxation-140.mp3` (+ listen `meditation-138.mp3` as backup).  
   - Write `assets/music/beds/previews/*-12s.mp3` (folder **missing — create**).  
   - Set winner in plan + `music-library.json` fields: `mood`, `ear_ok: true`, `score_name` ≥1, `for_short: ["01"]`. Reject if any trailer/tension swell.

4. **Name SFX for real:** re-run or fix scrape → human titles in `assets/sfx-library.json` + rename files (`page-turn-soft-1101.mp3` not `paper-1101.mp3`). If Mixkit HTML parse fails, **manual title map** from Mixkit pages is still required — id titles = fail gate.

5. **Pick short-01 SFX set (write into plan §4 with full paths):**  
   - letter-build tick: one soft short from `assets/sfx/ui/`  
   - settle: soft click (+ ding if found)  
   - cut whoosh: one soft from `assets/sfx/trans/` (avoid long 1486 if loud)  
   - **download hop/pop** if none after ear pass → `assets/sfx/ui/hop-outro.mp3` (Mixkit UI pop / blueprint s15)  
   - levels note −12…−18 dB vs VO

6. **22987 crop proof:** export 3× 9:16 stills at t≈0 / mid / end with `crop_x` candidates; require **≥2 headset faces with both eyes** in frame. Store under `assets/broll/candidates/crop-22987-9x16-*.jpg`. If fail → fall back **23064** with same test.

7. **Enrich `assets/broll-library.json` for CC clips:**  
   `faces_n`, `faces_full_ok`, `crop_x_hint`, `res`, `verdict_short01` (`primary|alt|backup|reject`), `mood`. Demote 4658/4603/4610 from generic “multi-person floor” implication.

8. **Do not render** until plan owner checkboxes §6 + this report Fail #1–3 closed.

---

## Verdict on SHORT-01-PLAN text (approve / revise + why)

### **REVISE** (do not approve as render-ready)

**Keep (good):**
- Intent: 75M pain → $1500 relief → energy caveat — correct story for O·TIZIM B2B.
- §2.1 cleaned Uzbek Latin with `oʻ` / `gʻ` / `Toʻrt` / `sunʼiy` — correct direction vs Whisper.
- Speech numbers honest: 75 million, Toʻrtta-beshta, 1 500 dollargacha.
- Face-first + multi CC + tension music banned — brand-aligned.
- Explicit “render not started” — correct gate.

**Must revise:**
| Issue | Detail |
|---|---|
| Screen digit form unlocked | `75 000 000` vs `75M`; brand wants lock, preferably **`75M`** on graphic if space is tight, full form only if letter-build |
| `$1 500` vs **`$1500`** | Brand law / honest display consistency |
| Body pages still vague | “body 2–3 soʻz”, “или 2–3 слова” — not final captions |
| CAPS density | Many rows CAPS keys; risk CAPS &gt;30% without final page list |
| Music A/B not locked | Cannot composite without one bed |
| SFX not file-locked | “ui-*.mp3” is not a cue sheet |
| Orthography vs VTT | Plan correctly warns VTT is raw; **full-text dump still wrong** — danger if someone uses it |

**Orthography note (plan vs VTT):** plan §2.1 is the right source. VTT is not “slightly raw” — it **corrupts the money line** (`15 yaring` vs 1500). Never auto-promote VTT → on-screen text.

---

## Verdict on call-center primary 22987 (approve / reject + why)

### **APPROVE as PRIMARY** — **with crop conditions**

**Visual QC (contact sheet `assets/broll/candidates/review-22987.jpg`):**
- **Multiple people:** yes — FG woman + mid man + BG woman (+ more desks deeper). Not solo.
- **Headsets:** yes on all visible operators.
- **Full faces:** FG woman often ¾–full; man frequently **profile**; late frames woman looks down (eyes less readable). Better than half-face solo, **not** perfect “all full-face all the time.”
- **Premium calm:** night glass open-space, soft cool light — fits premium B2B more than white-studio 4658.
- **Duration ~18.5s** — enough for 6–10s insert.

**Conditions (else reject at composite):**
1. 9:16 crop must keep **≥2** headset operators with visible faces (not woman-only CU).  
2. Prefer early–mid segment where FG woman is face-up; avoid pure profile man as sole subject.  
3. Still ban `assets/broll/callcenter.mp4`.

**ALT:** `23064` — also multi + headsets; FG man profile-heavy, good team depth; use if 22987 crop fails.

**4658:** correctly backup only — 2 people, flat studio, man mostly profile; fails “call center floor” energy.

---

## Verdict on music candidates relaxation-127/140

### **NOT APPROVED for render** — **provisional candidates only**

| ID | File | Evidence | Verdict |
|---|---|---|---|
| 127 | `assets/music/beds/relaxation-127.mp3` | On disk (~4.1MB). Mood = title keyword. `score_name: 0`. No 12s preview. | **Candidate A — ear gate open** |
| 140 | `assets/music/beds/relaxation-140.mp3` | On disk (~3.0MB). Same. | **Candidate B — ear gate open** |

**Why harsh:**  
- Blueprint S2 / brand: short-01 music = **relief/clarity after 75M pain**, not tension.  
- Shelf labels them relief-clarity **without listening**. That is **category hope**, not QC.  
- Previews path advertised in `FACTORY-SHELF-v1.md` **missing on disk** → overclaim.  
- Cannot certify “not tension / not trailer / not vocal / not muddy under Eldor VO” without ears.

**Required before use:** listen full bed + under VO duck 0.12–0.14; pick **one**; write `ear_ok` + reject list for drama-156 / city-135 / any swell.

---

## What agent overclaimed vs reality

| Claim (shelf / scripts / plan) | Reality |
|---|---|
| SFX “human titles” via `factory_name_sfx.py` | Titles still **`paper 1097` / `click 1109`** — id soup |
| “30 new” useful UI pack | 30 files exist; **0 production-picked**; hop/outro missing |
| Music previews in `assets/music/beds/previews/` | **Directory does not exist** |
| Mood `relief-clarity` for 127/140 | Filename/category inference only; **`score_name: 0`** |
| “Оценка глазами” 22987 as clean primary | Multi+headsets OK; **9:16 crop + full-face continuity not proven** |
| Blueprint-style library law (faces/mood/res tags) | broll-library: **tags thin**; no faces_n / crop / verdict fields |
| Blueprint “Pexels key exists” vs shelf “empty” | **Doc contradiction** — shelf more honest for this session |
| Plan ready for owner “ок” on music/b-roll as if locked | Music **A/B**; SFX **wildcards**; digits **unlocked** |
| `factory_label_assets.py` as completed labeling | Partial at best — music titles generic “Relaxation”; SFX not humanized |

**Not overclaimed (credit):** multi Mixkit CC download happened; gold icons real; natural-only respected; old solo CC rejected in writing; no render launched without owner OK.

---

## Improvements for factory process

1. **Asset gate = pick sheet, not download count.** No short may enter composite until `SHORT-NN-CUES.md` lists exact paths for bed + 4 SFX + each b-roll with `crop_x` and `faces_n`. “30 SFX downloaded” is not a gate.

2. **Ear QC protocol mandatory for audio.** 12s preview cut script + checklist (tension? vocal? duck under VO?). `score_name` / `ear_ok` required; filename mood banned as sole proof.

3. **Title scrape or manual map before library commit.** CI/assert: reject `sfx-library.json` entries matching `/^(paper|click|whoosh|sfx) \d+$/`. Failed rename scripts must fail the job, not update shelf markdown as success.

4. **Contact sheets must include 9:16 crop strip** for any face/group b-roll (3 timestamps × proposed crop). 16:9 grid alone is insufficient for Reels face law.

5. **Single caption truth file per short** (`build/NN-captions-final.json` from owner-approved plan), with machine check that digits match `75M|4–5|$1500` (or project-specific honest set) and that Whisper VTT is never the glyph source.

---

## File inventory checked (on disk)

### `assets/sfx/`
- Legacy: `click.mp3`, `typing.mp3`, `whoosh.mp3`
- `foley/`: paper-1097, 1099, 1100, 1101, 1102, 1103, 1104, 1105, 1107, 1108, 1530  
- `ui/`: click-1109, 1110, 1111, 1113, 1114, 1117, 1119, 1120, 1124, 1125, 1133, 1137  
- `trans/`: whoosh-1485, 1486, 1489, 1490, 1491, 1492, 1493  
- **No** hop / coin / stamp / notification named files

### `assets/music/beds/`
- city-135, documentary-148, drama-156, meditation-138, meditation-147, **relaxation-127**, **relaxation-140**, science-169, space-109, space-139  
- **No** `previews/` subfolder

### `assets/icons/flat/`
- 27 SVGs gold (factory…warning + ph-* + ms-*)

### `assets/broll/callcenter/`
- 22987, 23064, 4658, 4603, 4610 (all present)

### Contact sheets inspected
- `review-22987.jpg` — multi night floor, headsets  
- `review-23064.jpg` — multi, man FG  
- `review-4658.jpg` — duo studio backup  

---

**End QA-REPORT-SHELF-v1.** Render blocked until Fail items 1–3 closed and owner re-oks plan digits + music winner + 22987 crop proof.
