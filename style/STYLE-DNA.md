# STYLE-DNA: Business Podcast Short-Form Video

```yaml
version: 2.0   # v1.0 approved 2026-07-13; v1.1 montage layer; v2.0 adds LUX letterbox layout (owner's reference screenshots) + findings from 20 deep frame-level analyses (2026-07-15)
date: 2026-07-15
purpose: >
  Complete editing + speech DNA for producing viral short-form videos (YouTube
  Shorts / Instagram Reels) from Uzbek-language business podcasts. Distilled
  from frame-level and audio analysis of two reference creators. Any AI agent
  or human editor reading this document has everything needed to replicate
  the style.
sources:
  hartmann:
    channel: https://www.youtube.com/@OskarHartmannShorts
    videos_analyzed: 12   # 8 style + 4 montage-focused (b_SJEQJsPrw, ZwF5Cx0ipHw, 6oSyVUhfthw, W5aeMaH8dNY)
    method: Gemini full audio-visual analysis + manual frame verification
  isaev:
    channel: https://www.youtube.com/channel/UCUehHzRD5cp4yfnbCNeNg5Q  # Alisher Isaev
    videos_analyzed: 2 long-form segments + 2 shorts (Uzbek language)
    method: Gemini full audio-visual analysis
hard_constraints:
  - REAL footage only for B-roll (stock: Pexels/Pixabay/Storyblocks). AI-generated video is FORBIDDEN.
  - All subtitles in Uzbek.
  - A strong hook must land within the first 2–3 seconds. No exceptions.
  - Output: 1080x1920 (9:16), ≤ 60 s.
```

---

## 0. HOW TO USE THIS DOCUMENT

1. Pick the **archetype** (§1.1) that matches your source moment.
2. Apply the **universal grammar rules** (§2) — they hold for every archetype.
3. Layer the **Uzbek application rules** (§4) on top.
4. Render using the **production spec** (§5).
5. Gate the result through the **quality checklist** (§6) and **anti-patterns** (§7).

Rule IDs (`R-XXX-NN`) are stable references — cite them in edit plans.

---

## 1. REFERENCE PROFILES

### 1.1 HARTMANN — editing DNA (3 archetypes)

#### A1 · ARENA_PITCH — "TV-show deal drama"
*Source: multi-cam business show (Unicorn Arena). Best for: dialog, conflict, negotiations.*

| Element | Spec |
|---|---|
| Hook | Huge money number or absurd claim, spoken + duplicated as static centered title card in CAPS (e.g. "150.000.000₽") |
| Coverage | No stock B-roll. Reaction cutaways (judges, audience) every 2–5 s ≈ 8–12 per video |
| Graphics | Motion-graphic plates duplicate EVERY spoken number: "30%", "23 people", money sums. Money = yellow/orange gradient; positive money = green gradient. Mixed typography: bold sans + handwritten-script accent line |
| Shot length | 1.5–2 s; all pauses/breaths cut out |
| Sound | Tense low-frequency ambient ("business thriller"), ~-20 dB under voice; muffled BOOM/whoosh when a number plate appears; natural show noise (laughter, applause) kept |
| Why it works | Conflict + high stakes + social proof of famous investors |

#### A2 · PODCAST_CLIP — "premium talking head" ⭐ PRIMARY ARCHETYPE FOR OUR PROJECT
*Source: studio podcast table, mic in frame, warm grade, bokeh background. Two sub-modes:*

**A2a — B-roll-heavy monologue** (e.g. "High Society", 356K):
- Stock/luxury B-roll covers **50–60% of runtime**: aerial city shots, yachts, money counting, champagne, movie fragments.
- Every insert literally illustrates the words being spoken at that moment (speak "inheritance" → show money; speak "never worked" → show leisure).
- B-roll blocks of 2–4 s, hard-cut back to speaker for the key statements.

**A2b — multi-cam dialog** (e.g. "Russian business", 505K):
- Zero stock footage; 3–4 camera angles; cut on logical sentence blocks; listener reaction shots confirm importance.
- Motion comes from angle changes + slow zoom + active subtitles.

| Element | Spec |
|---|---|
| Shot length | 2–4 s |
| Zoom | Constant barely-visible push-in on speaker; harder punch-in on key numbers/phrases |
| Sound | Low-frequency pulsing ambient, 20–30% quieter than voice; almost no SFX — clean voice is the premium signal |
| Grade | Warm, saturated, "expensive": lit faces, dark/bokeh background, gold-blue accents |
| Why it works | Visual contrast (ideas vs. luxury imagery), no fatigue from a single face, paradox/strong thought at the end |

#### A3 · MOTIVATION_STORY — "two-act explosion"
*Source: personal achievement stories (world record, 126K). Best for: emotional peaks, transformations.*

- **Act 1 (0 – ~40% runtime):** calm talking head + B&W archive photos; tense quiet ambient; 2–3 s shots.
- **Act 2 (payoff):** explosive real footage of the event; shots < 1 s; aggressive phonk/electronic drop; flash transitions + camera shake; native sound (crowd, machine, screams) pushed forward; timer/beep SFX at climax.
- Color codes the narrative: warm studio = present, B&W = struggle/past, saturated = victory.
- Ends with a direct challenge to the viewer ("Could YOU endure this?").

#### HARTMANN cross-archetype constants (manually verified on frames)

- **Running subtitles:** relatively SMALL, white, lowercase, geometric sans (distinctive `д`→`g` glyph in Cyrillic), positioned center-bottom (~65–72% of frame height), 1–4 words at a time, synced to speech rhythm.
- **Key-number plates are separate from subtitles:** huge CAPS typography with color gradients, occupy center of frame, arrive with a boom SFX.
- **Script-font accent line** occasionally layered with the bold plates (e.g. italic handwritten "что мешает её масштабировать?").
- Hard cuts only. No dissolves, no wipes (exception: A3 act 2 flashes).
- No shot longer than ~3 s without SOME motion event (cut / zoom / insert / plate).

### 1.2 ISAEV — editing + speech DNA (Uzbek reference)

#### Editing
| Element | Spec |
|---|---|
| Shot length | 2–3.5 s, cuts on emphasis words and thematic shifts |
| B-roll | High frequency: drone footage of locations, historical/archive photos, brand logos, stock clips acting as ANALOGIES (dental procedure → "focus", shoe shopping → admissions strategy) |
| Text overlays | Key concept words on textured cards (e.g. paper texture), yellow highlight on the key term; lower-third name/location tags |
| Camera | Mix of handheld walk-and-talk (vlog energy) + static stage/desk; frequent digital punch-ins on insights |
| Grade | Warm, saturated |
| Sound | Low corporate/inspirational track well under voice; minimal SFX |

#### Isaev short-form specifics (from his Uzbek shorts)
- Subtitles in his shorts are **Latin-script Uzbek**, white sans-serif, phrase-by-phrase pop-in, accent color on key words (yellow or red — one per video).
- Hook = personal story + name-drop, duplicated as a CAPS text card ("23 YOSHDA GORBACHEV BILAN KO'RISHGANMAN").
- Pacing 2.0–2.5 s per shot; punch-zooms on emphasis; cuts on breath pauses and key nouns.
- ⚠️ **Divergence:** Isaev heavily uses AI-generated imagery (historical scenes, portraits). **Our project forbids this** (hard constraint) — replicate his structure and rhythm, but substitute REAL stock/archive footage for every illustration.

#### Speech DNA (the verbal style to preserve/emulate in Uzbek content)
- **Persona:** accessible mentor / "insider who translates elite knowledge for you". Formal-friendly.
- **Direct address:** constant "siz" (you) — bridges his experience to the viewer's reality.
- **Analogy-driven:** every abstract concept is explained through a concrete everyday story (dental tool, shoe seller). THE signature device.
- **Intonation:** rising pitch on rhetorical questions; stretched vowels on key concept words ("fooocus"); pitch drop when delivering the lesson learned.
- **Rhythm:** short punchy statements alternate with explanatory sentences; strategic ~1 s micro-pause right BEFORE a new concept (viewer processing time).
- **Energy:** steady informative-energetic baseline (~6/10) with peaks at story resolutions — not hype, authority.
- **Language texture:** standard Uzbek + naturally embedded international business/academic terms (management, focus, case, cohort). This code-switching signals competence — keep it.

---

## 2. UNIVERSAL EDITING GRAMMAR

### 2.1 Hooks — `R-HOOK`
- **R-HOOK-01** The hook occupies seconds 0–3: the single most intriguing sentence of the clip, verbatim from the source audio.
- **R-HOOK-02** Hook taxonomy (pick one): `NUMBER` (huge sum/percent) · `RESULT` ("we sold X and broke even") · `PROVOCATION` (challenges common belief) · `INTRIGUE` (story opening mid-action: "I just returned from Japan...") · `STAKES` (deal/bet being made) · `CHALLENGE` (direct question to viewer).
- **R-HOOK-03** Reinforce the spoken hook with a static title card: 1–2 lines, CAPS, white + one accent color, centered upper-third, visible 2.5–4 s.
- **R-HOOK-04** If the source moment contains a number — the number IS the hook.
- **R-HOOK-05** Never open with greetings, context, or the guest's name. Cold open mid-thought.

### 2.2 Pacing — `R-PACE`
- **R-PACE-01** Shot length: 1.5–2 s (show/drama), 2–4 s (podcast clip). Never exceed 4 s static.
- **R-PACE-02** Remove ALL dead air: pauses, breaths, filler sounds ("ээ", "мм") — unless a pause is a deliberate dramatic beat.
- **R-PACE-03** Every ≤3 s a motion event must occur: cut, zoom step, B-roll insert, graphic plate, or subtitle burst.
- **R-PACE-04** Cut ON emphasis words, not between sentences — the cut lands where the voice hits.
- **R-PACE-05** End the clip within 1–2 s after the strongest closing line. No outros.

### 2.3 B-roll grammar — `R-BROLL`
- **R-BROLL-01** REAL footage only (stock or archive). AI-generated video is forbidden (hard constraint).
- **R-BROLL-02** Literal mapping: the insert shows exactly what the words say, lagging the word by ≤0.5 s.
- **R-BROLL-03** Analogy mapping (Isaev device): an everyday visual metaphor may replace the literal subject — but must be introduced by the speech itself.
- **R-BROLL-04** Coverage targets: A2a monologue 40–60% of runtime; dialog archetypes 0% stock (use reaction shots instead).
- **R-BROLL-05** B-roll blocks: 2–4 s each; return to the speaker's face for every key statement — the punchline always lands on the face.
- **R-BROLL-06** Sourcing keywords must be concrete: not "business" but "aerial Monaco marina yachts", "counting hundred dollar bills", "surgeon operating room macro".

### 2.4 Subtitle system — `R-SUB`
- **R-SUB-01** Two-layer system. Layer 1: running subtitles — small, white, lowercase, bold geometric sans, center-bottom (~68% height), 1–4 words per burst, synced word-groups to speech. Layer 2: key-number/concept plates — huge CAPS center-frame, color-coded.
- **R-SUB-02** Highlight color for key words in running subs: yellow `#FFD400` (money/numbers), occasionally green `#7CFC00` (positive money/growth). One highlight color per burst max.
- **R-SUB-03** Every spoken number ≥ 1000 (money, percentages, counts) gets a Layer-2 plate with boom SFX.
- **R-SUB-04** Max 5 words on screen at once (running layer). Long agglutinative Uzbek words → cap at 2–3 words per burst.
- **R-SUB-05** Subtitles never overlap the speaker's mouth or the title card.

### 2.5 Camera & effects — `R-CAM`
- **R-CAM-01** Slow constant push-in on the speaker (scale 1.00→1.06–1.08 across a continuous take) — "concentration effect".
- **R-CAM-02** Hard punch-in (instant 1.12–1.18) on climax words, numbers, jokes.
- **R-CAM-03** Transitions: hard cuts only. Flash/shake reserved for A3 act-2 payoffs.
- **R-CAM-04** Grade: warm, saturated, premium. Lit face, darker background. B&W = past/struggle when story-appropriate.

### ⚠️ DIRECTION SHIFT (2026-07-15, owner's verdict on pilots v1–v4)

Our format is **CALMER and more premium** than Hartmann's fast infobiz style. Adapt, don't copy.
**Text must read as DESIGNED SHAPES, not typed text:** big bold blocks, unusual square/geometric
forms, distinctive fonts (study what top reelsmakers use) — never "someone typed a caption".
Pending research (see AGENTS.md §research): calm-philosophy reelsmakers, own text-design system.
The rules below remain valid as the technical foundation; the visual language on top is being redesigned.

### 2.5-bis LUX / MULTI-LAYOUT — `R-LUX` + `F-*` (v2.1 → see `LAYOUT-DNA.md`)

*Primary catalog: `style/LAYOUT-DNA.md`. Renderer `scripts/render_lux.py` = F-SQUARE baseline.*

- **R-LUX-01 Formats (switch 2–3× per short):**  
  **F-CINEMA** (16:9 band + huge black top/bottom) · **F-SQUARE** (1080 window) · **F-FACE** · **F-DUAL** · **F-STACK** · **F-PLATE**.  
  Do not lock one layout for full runtime.
- **R-LUX-02 Headline zone (top).** Pinned CAPS / pill hook; white + yellow accent; up to ~50% runtime (R-MTG-05).
- **R-LUX-03 Bottom zone = WORD-BLOCKS (not plain subs).** Each word/group is a design block (size hierarchy, money larger, pop per block). Plain ASS line = fallback only. Spec: LAYOUT-DNA §2 + TEXT-DESIGN L2.
- **R-LUX-04 Graphic / F-PLATE.** Dim → giant letter-build number + optional icon; 1.2–1.5 s.
- **R-LUX-05 In-window polish.** eq contrast 1.06 / saturation 1.14 + vignette; slow zoompan 1.00→1.07.
- **R-LUX-06 B-roll** inside active frame only; short (≤0.9–1.2 s); on-topic only.
- **R-LUX-07 IG-safe.** Critical text above bottom ~280–300px (Reels description UI).

### 2.6 Montage layer — `R-MTG` *(v1.1 + v2.0 additions from 20 deep analyses)*
- **R-MTG-01 Scale-pop with overshoot.** Every subtitle burst pops in 0→104%→100% over 3–5 frames (overshoot = the "bounce" that reads as premium motion design).
- **R-MTG-02 Cascading zoom-punch.** As the speaker develops one thought, punch in 2–3 steps of +10–15% scale each — imitates multi-cam, builds tension.
- **R-MTG-03 Reaction cuts (0.5 s).** In dialog footage, cut to the listener/host for half a second on jokes and verdicts — manufactured empathy. Target: every 4–6 s in dialog archetypes.
- **R-MTG-04 Giant numbers ×2.** A spoken number appears as a SEPARATE plate at ~2× the running-subtitle size (never inline only).
- **R-MTG-05 Persistent title layer.** The hook title card may stay pinned for the whole first act (up to ~50% of runtime), while running subs change below — latecomers instantly get the topic.
- **R-MTG-06 Instant B-roll entry.** Graphics/screenshots enter with an instant cut or ≤0.15 s fade/slide — no slow dissolves; exit the same way.
- **R-MTG-07 Event density.** 1.5–3 montage events (word change / cut / zoom step / plate) per second; longest "quiet" stretch ≤ 2 s.
- **R-MTG-08 Circle-mask layout (variant).** Speaker in a circular mask on a clean background for act 1, then "break" to fullscreen at the climax — a layout contrast that replaces VFX.
- **R-MTG-09 Color-coded words.** Accent only key nouns/verbs/numbers in the brand accent color — the video must be readable with sound off.

*(v2.0 additions — from 20 deep frame-level analyses:)*
- **R-MTG-10 Rounded plates.** Colored title boxes (orange/terracotta bg, white caps) with soft radius R≈40 — "iPhone-clean" premium look. *(backlog: needs PIL-generated PNG plates)*
- **R-MTG-11 Mixed-font emotional accent.** Grotesque CAPS line + handwritten script line in one phrase («…НОМЕРОМ ОДИН» + «так важно?» in red/yellow Caveat Bold). Font ready: assets/fonts/Caveat-Bold.ttf. Use for emotional questions, max 1×per video.
- **R-MTG-12 Karaoke word highlight.** Current word turns yellow exactly as spoken (ASS \k timing). *(backlog)*
- **R-MTG-13 Associative inserts.** Archive/history photos, celebrity/meme footage (DiCaprio), inset photo frames with rounded corners over the speaker — proof-by-association. Movie clips approved by owner (short, his risk).
- **R-MTG-14 Semantic effects.** Effect literally visualizes the spoken word (glitch on «исчезает», timer for record countdown, heartbeat SFX in dramatic pause).
- **R-MTG-15 Gradient shade under subs.** Soft gradient/vignette shadow instead of a hard box behind bottom text (feels natural, not like a plate).
- **R-MTG-16 Money-accent variants.** Orange #FF8C00 for salary/percent triggers is a valid alternative to yellow #FFD400; red for warnings/red-flags.
- **R-MTG-17 Typing animation + ticks.** Key phrase types out letter-by-letter with tick-tick SFX (assets/sfx/typing.mp3). *(backlog)*

### 2.7 Sound design — `R-SND`
- **R-SND-01** Music bed mandatory, always UNDER the voice: −18…−22 dB relative. Genre by archetype: tense low-freq ambient (drama/dialog) · pulsing ambient (podcast clip) · phonk/electronic with a drop (motivation payoff) · light acoustic (wholesome/philosophy).
- **R-SND-02** Boom/whoosh SFX only where a graphic plate lands or on a hard punch-in. Podcast-clip archetype: minimal-to-zero SFX — clean voice signals premium.
- **R-SND-03** Keep natural ambience (laughter, applause, machine noise) — it authenticates. Foreground it during action peaks.
- **R-SND-04** Voice target: −14 LUFS integrated, compressed, warm; music ducked automatically under speech.

---

## 3. SPEECH DNA — what makes these speakers hold attention

*(For selecting podcast moments in Phase 2: prefer segments where the speaker naturally does these things. For future original content: this is the manner to practice.)*

- **S-01 Concrete numbers over adjectives.** "25.000.000₽" beats "a lot of money". Moments with numbers clip better.
- **S-02 Story mid-action.** Best moments start inside a scene ("I just came back from Japan, there's a guy who makes ONE knife").
- **S-03 Contrast frames.** "Not X — Y": focus vs. expansion, inherited vs. built, knowing vs. doing.
- **S-04 Direct address.** "Siz" — the viewer is spoken TO, not observed.
- **S-05 Analogy before abstraction.** Explain with a shoe store, then name the principle.
- **S-06 Micro-pause before the lesson.** ~1 s silence right before the takeaway = the editing hook for a punch-in.
- **S-07 Energy curve, not flat energy.** Calm setup → peak at resolution → quiet drop on the final lesson (pitch drops = wisdom signal).
- **S-08 End on a paradox or challenge.** "The more you build, the more you realize you know nothing." / "Could you endure this?" / direct closing question ("Nima qilasan shuncha o'ylab?").
- **S-09 Rhythmic triads.** Three-beat verb lists imply simplicity and momentum ("kelganmiz, gaplashganmiz, xayrlashganmiz") — great cut points for subtitle bursts.

---

## 4. UZBEK APPLICATION LAYER — `R-UZ`

- **R-UZ-01** All running subtitles and plates in Uzbek, **Latin script** (o'zbek lotin yozuvi) — confirmed by project owner 2026-07-13.
- **R-UZ-02** Keep the speaker's natural code-switching (Russian/English business terms) in subtitles verbatim — do not "purify" the language; it's an authenticity and competence signal.
- **R-UZ-03** Uzbek is agglutinative → words run long. Subtitle bursts: 2–3 words max, font may drop ~10% vs Cyrillic/Latin-Russian sizing to avoid overflow.
- **R-UZ-04** Transcription pipeline: faster-whisper word-level timestamps → group into 2–3-word bursts cut at phrase boundaries (never split suffix chains mid-word).
- **R-UZ-05** Money plates: format sums in local convention ("150 000 000 so'm" / "$375 000"), same yellow/green color coding as §2.4.

---

## 5. PRODUCTION SPEC (ffmpeg / ASS pipeline)

```yaml
canvas: 1080x1920 @ 30fps, H.264, CRF 18, AAC 192k
duration: 20–59 s

subtitles_running:   # ASS Layer 1
  font: "Montserrat ExtraBold"   # closest widely-available match; supports Latin+Cyrillic Uzbek
  size_px: 60-68 (at 1080 width); Uzbek long-word mode: 54-60
  color_primary: &HFFFFFF, border: 3px black @ 60% opacity, shadow: soft 2px
  case: lowercase (as spoken)
  position: centered, MarginV ≈ 550-620 from top of 1920 (≈ 65-72% height)
  burst: 1-4 words (uz: 2-3), timed word-groups from whisper word timestamps
  highlight: {money/number: "&H00D4FF" yellow, growth: "&H00FC7C" green}  # ASS BGR
  animation: per-burst pop-in (\fscx\fscy 90→100 over 80ms), optional \k karaoke fill on emphasis

plates_key_numbers:  # ASS Layer 2 or drawtext
  trigger: any spoken sum/percent/count (R-SUB-03)
  style: CAPS, 120-160px, gradient fill (yellow-orange for money, green for gains),
         centered, 0.5s scale-in, boom SFX synced
  accent_line: optional italic script font line above/below plate

hook_title_card:
  timing: 0.0-3.5 s, static
  style: 2 lines CAPS, white + one accent color, centered upper third, 80-100px

zoom:
  base: zoompan 1.00→1.07 linear across each continuous speaker take
  punch: instant scale 1.15 on emphasis word, hold 0.6-1.0 s, cut back

broll:
  insert: hard cut in/out (or ≤0.2s xfade if motion mismatch is jarring)
  block: 2-4 s, coverage 40-60% (A2a mode)
  source: Pexels/Pixabay API, real footage only

audio:
  voice: -14 LUFS, compressor 3:1, high-pass 80Hz
  music: sidechain-ducked -18..-22 dB under voice
  sfx: boom on plates only
```

---

## 6. QUALITY CHECKLIST (pre-render gate)

- [ ] Hook lands in 0–3 s and is the strongest sentence of the clip (R-HOOK-01)
- [ ] Title card readable in 1 glance, no overlap with subs (R-HOOK-03, R-SUB-05)
- [ ] No dead air; no static shot > 3 s (R-PACE-02/03)
- [ ] Every number visualized (R-SUB-03)
- [ ] B-roll maps literally/analogically to the words under it (R-BROLL-02/03)
- [ ] Punchlines land on the speaker's face, not on B-roll (R-BROLL-05)
- [ ] Subtitles: Uzbek, 2–3 word bursts, word-synced, no mid-word splits (R-UZ-03/04)
- [ ] Music under voice at all times; voice −14 LUFS (R-SND-01/04)
- [ ] Ends ≤2 s after the strongest closing line, on a paradox/challenge/lesson (R-PACE-05, S-08)
- [ ] Duration ≤ 59 s; 1080×1920

## 7. ANTI-PATTERNS (never do)

- ✗ AI-generated video of any kind (hard constraint)
- ✗ Opening with greetings, intros, channel branding
- ✗ Subtitles in huge CAPS filling the screen (that's the plate layer's job, not running subs)
- ✗ More than one highlight color in a single subtitle burst
- ✗ Dissolve/wipe transitions in conversational content
- ✗ Music overpowering voice, or SFX on every cut ("AMV syndrome")
- ✗ B-roll that is generically "business-y" but unrelated to the exact words
- ✗ Stretching a weak moment to 60 s — better a dense 25 s clip
- ✗ Cutting mid-word in Uzbek suffix chains
- ✗ Flat energy: no zoom development, same shot scale throughout
