#!/usr/bin/env python3
"""Smoke tests for ReelArchitect harness (no full render required).

Usage:
  PYTHONUTF8=1 python scripts/smoke_engine.py

Exit 0 = all RUN cases passed (SKIP is ok).
Exit 1 = any FAIL.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT / "scripts"))

SHORTS_CFG = PROJECT / "shorts" / "configs"
VTT = PROJECT / "podcast" / "podcast.uz.vtt"
FFMPEG = PROJECT / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"
FIXTURES = PROJECT / "scripts" / "fixtures"

passed = failed = skipped = 0


def ok(name: str, detail: str = "") -> None:
    global passed
    passed += 1
    print(f"  PASS  {name}" + (f"  ({detail})" if detail else ""))


def fail(name: str, detail: str) -> None:
    global failed
    failed += 1
    print(f"  FAIL  {name}: {detail}")


def skip(name: str, reason: str) -> None:
    global skipped
    skipped += 1
    print(f"  SKIP  {name}: {reason}")


def test_docs_router() -> None:
    name = "docs_router_present"
    need = [
        PROJECT / "README.md",
        PROJECT / "STATUS.md",
        PROJECT / "AGENTS.md",
        PROJECT / "GOTCHAS.md",
        PROJECT / "START-HERE-ARCHITECT.md",
        PROJECT / "START-HERE-GENERATOR.md",
        PROJECT / "research" / "factory" / "CRITIC-PROTOCOL.md",
        PROJECT / "research" / "factory" / "STYLE-PASS-SPEC.md",
        PROJECT / "research" / "factory" / "BIZNES-VIZ-SPEC.md",
    ]
    missing = [str(p.relative_to(PROJECT)) for p in need if not p.exists()]
    if missing:
        fail(name, "missing: " + ", ".join(missing))
    else:
        ok(name, f"{len(need)} entry docs")


def test_agents_gotchas_clean() -> None:
    """Critic: AGENTS gotchas block must not contain broken escapes."""
    name = "agents_gotchas_clean"
    text = (PROJECT / "AGENTS.md").read_text(encoding="utf-8")
    if "GOTCHAS.md" not in text:
        fail(name, "no GOTCHAS.md pointer")
        return
    bad = []
    # Broken escape artifacts: "\r" eaten from "\research" -> bare "esearch" at line start
    for line in text.splitlines():
        s = line.lstrip("> ").strip()
        if s.startswith("esearch/") or s.startswith("ools/") or s.startswith("elegram"):
            bad.append(f"broken path line: {s[:40]}")
            break
    if "\x0b" in text or "\x0c" in text:
        bad.append("control chars in AGENTS")
    chunk = text.split("## Известные грабли")[1].split("## Текущее состояние")[0]
    if "GOTCHAS.md" not in chunk:
        bad.append("gotchas section missing GOTCHAS.md")
    if "CRITIC-PROTOCOL" not in chunk:
        bad.append("gotchas section missing Critic pointer")
    if bad:
        fail(name, "; ".join(bad))
    else:
        ok(name, "GOTCHAS link + clean text")


def test_configs_load() -> None:
    name = "configs_json_load"
    if not SHORTS_CFG.is_dir():
        fail(name, "shorts/configs missing")
        return
    cfgs = list(SHORTS_CFG.glob("*.json"))
    if not cfgs:
        fail(name, "no configs")
        return
    bad = []
    for p in cfgs:
        try:
            c = json.loads(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as e:
            bad.append(f"{p.name}: {e}")
            continue
        # client-clip may drop broll_map entirely (CLIENT-CLIPS-SPEC §7 A)
        required = ("source", "segments_full")
        if c.get("_mode") != "client-clip":
            required += ("broll_map",)
        for k in required:
            if k not in c:
                bad.append(f"{p.name}: missing {k}")
        segs = c.get("segments_full") or []
        if not segs:
            bad.append(f"{p.name}: empty segments_full")
        else:
            for a, b in segs:
                if b <= a:
                    bad.append(f"{p.name}: bad seg {a}->{b}")
    if bad:
        fail(name, "; ".join(bad[:8]))
    else:
        ok(name, f"{len(cfgs)} configs")


def test_style_pass_fixture() -> None:
    """Load fixture file from disk (not in-memory tautology)."""
    name = "style_pass_fixture"
    path = FIXTURES / "style-pass-min.json"
    if not path.exists():
        fail(name, f"missing {path}")
        return
    c = json.loads(path.read_text(encoding="utf-8"))
    if c.get("_mode") != "style-pass":
        fail(name, "need _mode=style-pass")
        return
    segs = c.get("segments_full") or []
    if not segs or segs[0][0] != 0:
        fail(name, "segments should start at 0")
        return
    plans = c.get("broll_map") or []
    if not plans or plans[0].get("file") != "FACE":
        fail(name, "minimal FACE plan required")
        return
    if abs(plans[-1]["end"] - sum(b - a for a, b in segs)) > 0.01:
        fail(name, "broll end != segment total")
        return
    ok(name, path.name)


def test_biznes_viz_fixture() -> None:
    name = "biznes_viz_fixture"
    path = FIXTURES / "viz-map-sample.json"
    if not path.exists():
        fail(name, f"missing {path}")
        return
    allowed = {"kpi-row", "line-up", "sheet", "compare", "alert"}
    data = json.loads(path.read_text(encoding="utf-8"))
    items = data.get("viz_map") or []
    if not items:
        fail(name, "empty viz_map")
        return
    for item in items:
        if item.get("type") not in allowed:
            fail(name, f"unknown type {item.get('type')}")
            return
        if item["end"] <= item["start"]:
            fail(name, "bad times")
            return
    ok(name, f"{len(items)} viz items")


def test_cut_is_stale_real() -> None:
    """Call Short.cut_is_stale() with temp cut + sidecar (not reimplemented logic)."""
    name = "cut_is_stale_real"
    try:
        import make_short
    except Exception as e:
        skip(name, f"import make_short: {e}")
        return
    # Need a real config on disk to construct Short; use 01 if present
    cfg_path = SHORTS_CFG / "01.json"
    if not cfg_path.exists():
        skip(name, "no 01.json")
        return
    try:
        s = make_short.Short("01")
    except Exception as e:
        fail(name, f"Short('01'): {e}")
        return
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        s.cut = td / "01-cut.mp4"
        s.cut_meta = td / "01-cut.segments.json"
        s.cut.write_bytes(b"\x00" * 200)
        # mismatch vs live segments -> stale True
        s.cut_meta.write_text(json.dumps([[0, 1]]), encoding="utf-8")
        if not s.cut_is_stale():
            fail(name, "expected stale on mismatch")
            return
        # match -> stale False
        s.cut_meta.write_text(json.dumps([list(x) for x in s.segments]), encoding="utf-8")
        if s.cut_is_stale():
            fail(name, "expected fresh on match")
            return
    ok(name, "Short.cut_is_stale()")


def test_bot_norm_sid() -> None:
    """Import real norm_sid from telegram bot (no drift)."""
    name = "bot_norm_sid"
    try:
        import telegram_delivery_bot as bot
    except Exception as e:
        fail(name, f"import: {e}")
        return
    if not hasattr(bot, "norm_sid"):
        fail(name, "norm_sid missing on bot module")
        return
    cases = [("1", "01"), ("10", "10"), ("A", "A"), ("style-01", "style-01"),
             ("acme-01", "acme-01"), ("", "01")]
    for raw, want in cases:
        got = bot.norm_sid(raw)
        if got != want:
            fail(name, f"{raw!r} -> {got!r} want {want!r}")
            return
    ok(name, "telegram_delivery_bot.norm_sid")


def test_vtt_words_slice() -> None:
    name = "vtt_words_slice"
    if not VTT.exists():
        skip(name, "podcast.uz.vtt missing")
        return
    try:
        import vtt_words
    except Exception as e:
        fail(name, f"import: {e}")
        return
    segs = [(504.0, 509.0)]
    try:
        out = vtt_words.build_cut_words(
            VTT, segs, fixups={}, money=set(), drop=[], overrides=[]
        )
    except Exception as e:
        fail(name, str(e))
        return
    if not out:
        fail(name, "0 words in window")
        return
    if "start" not in out[0] or "word" not in out[0]:
        fail(name, "word shape")
        return
    ok(name, f"{len(out)} words")


def test_media_optional() -> None:
    name = "ffmpeg_available"
    if not FFMPEG.exists():
        skip(name, "tools/ffmpeg not in this worktree (ok for harness/doc work)")
        return
    ok(name, FFMPEG.name)


def test_page_schedule_money_cascade() -> None:
    """ENGINE-FIXME §4: two nearby money plates must not overlap on the timeline."""
    name = "page_schedule_money_cascade"
    try:
        import page_schedule as ps
    except Exception as e:
        fail(name, f"import: {e}")
        return
    pages = [
        {"text": "50", "startMs": 1000},
        {"text": "100", "startMs": 1500},  # would overlap without cascade
        {"text": "keyingi so'z", "startMs": 2000},
    ]
    sched = ps.schedule_pages(pages)
    plates = [s for s in sched if s["isMoney"]]
    if len(plates) != 2:
        fail(name, f"expected 2 plates, got {len(plates)}: {sched}")
        return
    if ps.money_intervals_overlap(sched):
        fail(name, f"money still overlaps: {plates}")
        return
    if plates[1]["startMs"] < plates[0]["endMs"]:
        fail(name, f"second plate starts before first ends: {plates}")
        return
    ok(name, f"plates @ {plates[0]['startMs']}–{plates[0]['endMs']}, "
             f"{plates[1]['startMs']}–{plates[1]['endMs']}")


def test_page_schedule_speech_push_cap() -> None:
    """ENGINE-FIXME §3: speech delay after a plate is capped (not full hold)."""
    name = "page_schedule_speech_push_cap"
    try:
        import page_schedule as ps
    except Exception as e:
        fail(name, f"import: {e}")
        return
    pages = [
        {"text": "1500", "startMs": 0},
        {"text": "so'z", "startMs": 200},  # natural start inside plate
    ]
    sched = ps.schedule_pages(pages)
    speech = [s for s in sched if not s["isMoney"]]
    if not speech:
        fail(name, f"speech dropped entirely: {sched}")
        return
    push = speech[0]["startMs"] - 200
    if push > ps.MAX_SPEECH_PUSH_MS:
        fail(name, f"speech push {push}ms > cap {ps.MAX_SPEECH_PUSH_MS}: {speech[0]}")
        return
    ok(name, f"push={push}ms ≤ {ps.MAX_SPEECH_PUSH_MS}")


def test_subtitle_offset_clamp() -> None:
    """subtitle_offset_ms subtracts from word times and clamps to ≥0."""
    name = "subtitle_offset_clamp"
    words = [
        {"start": 0.1, "end": 0.4, "word": "a"},
        {"start": 0.5, "end": 0.8, "word": "b"},
    ]
    offset_ms = 200  # 0.2s earlier
    off = offset_ms / 1000.0
    for w in words:
        w["start"] = max(0.0, round(w["start"] - off, 3))
        w["end"] = max(w["start"] + 0.04, round(w["end"] - off, 3))
    if words[0]["start"] != 0.0:
        fail(name, f"expected clamp 0, got {words[0]}")
        return
    if words[1]["start"] != 0.3:
        fail(name, f"expected 0.3, got {words[1]}")
        return
    ok(name, "offset 200ms")


def test_style_profiles() -> None:
    """ENGINE-FIXME §5: load otizim/osonish, guard foreign vtt without own profile."""
    name = "style_profiles_resolve_guard"
    try:
        import style_profile as sp
    except Exception as e:
        fail(name, f"import: {e}")
        return
    try:
        ot = sp.resolve("otizim")
        osn = sp.resolve("osonish")
    except Exception as e:
        fail(name, f"resolve: {e}")
        return
    if ot.get("palette", {}).get("accent") != "#E8C84A":
        fail(name, f"otizim accent expected soft gold, got {ot.get('palette')}")
        return
    if osn.get("palette", {}).get("accent") == ot.get("palette", {}).get("accent"):
        fail(name, "osonish accent must differ from otizim")
        return
    if osn.get("fonts", {}).get("heading") == ot.get("fonts", {}).get("heading"):
        fail(name, "osonish heading font must differ from otizim")
        return
    # Default O·TIZIM vtt may use empty/otizim
    if sp.guard_style_profile({"vtt": "podcast/podcast.uz.vtt"}) is not None:
        fail(name, "default vtt should allow missing style_profile")
        return
    if sp.guard_style_profile({"vtt": "podcast/podcast.uz.vtt", "style_profile": "otizim"}) is not None:
        fail(name, "default vtt + otizim should pass")
        return
    # Foreign podcast without own profile → FAIL
    msg = sp.guard_style_profile(
        {"vtt": "build/osonish-6uZuij/podcast.uz.vtt", "style_profile": "otizim"}
    )
    if not msg or "style_profile" not in msg:
        fail(name, f"expected guard FAIL for foreign+otizim, got {msg!r}")
        return
    msg2 = sp.guard_style_profile(
        {"vtt": "build/osonish-6uZuij/podcast.uz.vtt", "style_profile": "osonish"}
    )
    if msg2 is not None:
        fail(name, f"foreign+osonish should pass, got {msg2!r}")
        return
    # money display glyphs from map
    g = sp.money_display_glyphs("6-7", osn)
    if g != len("6–7M"):
        fail(name, f"osonish 6-7 glyphs {g} != {len('6–7M')}")
        return
    ok(name, f"otizim={ot['id']} osonish={osn['id']} accent={osn['palette']['accent']}")


def test_client_clip_guard() -> None:
    """CLIENT-CLIPS §1/§7 A: client-clip config must be identified; podcast
    configs 01..23 must stay untouched. Calls the real guard, no render."""
    name = "client_clip_guard"
    try:
        import make_short
    except Exception as e:
        skip(name, f"import make_short: {e}")
        return
    tpl_path = SHORTS_CFG / "client-example.json"
    if not tpl_path.exists():
        fail(name, f"missing {tpl_path}")
        return
    tpl = json.loads(tpl_path.read_text(encoding="utf-8"))
    if tpl.get("_mode") != make_short.CLIENT_MODE:
        fail(name, f"template _mode {tpl.get('_mode')!r}")
        return
    cap = tpl.get("captions") or {}
    if len([k for k in ("vtt", "words_file") if cap.get(k)]) != 1:
        fail(name, "template needs exactly one caption source")
        return
    segs = tpl.get("segments_full") or []
    if not segs or segs[0][0] != 0:
        fail(name, "template segments_full should start at 0")
        return
    plans = tpl.get("broll_map") or []
    if plans and abs(plans[-1]["end"] - sum(b - a for a, b in segs)) > 0.01:
        fail(name, "template broll end != segment total")
        return
    # Template points at a profile that does not exist yet -> loud FAIL.
    msg = make_short.guard_client_clip(tpl)
    if not msg or "STYLE-PROFILES.md" not in msg:
        fail(name, f"template should FAIL citing STYLE-PROFILES.md, got {msg!r}")
        return
    real = dict(tpl, client_id="osonish", style_profile="osonish")
    if make_short.guard_client_clip(real) is not None:
        fail(name, f"real profile should pass: {make_short.guard_client_clip(real)}")
        return
    cases = [
        ("no style_profile", dict(real, style_profile=""), "style_profile"),
        ("otizim on client", dict(real, style_profile="otizim"), "otizim"),
        ("no client_id", dict(real, client_id=""), "client_id"),
        ("bad slug", dict(real, client_id="Acme Ltd"), "slug"),
        ("podcast vtt", dict(real, vtt="podcast/podcast.uz.vtt"), "vtt"),
        ("two caption srcs", dict(real, captions={"vtt": "a.vtt", "words_file": "b.json"}),
         "captions"),
        ("no caption src", dict(real, captions={}), "captions"),
        ("outro unset", dict(real, outro_style=None), "outro_style"),
        ("yt card unbranded", dict(real, outro_style="youtube_card"), "yt_channel"),
    ]
    for label, cfg, needle in cases:
        got = make_short.guard_client_clip(cfg)
        if not got or not got.startswith("FAIL:") or needle not in got:
            fail(name, f"{label}: expected FAIL about {needle}, got {got!r}")
            return
    # O·TIZIM as its own client may keep its own profile
    if make_short.guard_client_clip(
            dict(real, client_id="otizim", style_profile="otizim")) is not None:
        fail(name, "otizim client + otizim profile should pass")
        return
    # Backward compat: every existing config is a no-op for this guard
    for p in sorted(SHORTS_CFG.glob("*.json")):
        c = json.loads(p.read_text(encoding="utf-8"))
        if c.get("_mode") == make_short.CLIENT_MODE:
            continue
        if make_short.guard_client_clip(c) is not None:
            fail(name, f"{p.name}: podcast config must be untouched by guard")
            return
    ok(name, f"{len(cases)} FAIL cases + podcast configs untouched")


def test_client_clip_words_and_plans() -> None:
    """client-clip words_file + synthesized one-plan b-roll, no render:
    real Short.gen_words()/broll_plans() on a temp non-numeric sid."""
    name = "client_clip_words_plans"
    try:
        import make_short
    except Exception as e:
        skip(name, f"import make_short: {e}")
        return
    fx = FIXTURES / "client-clip-min.json"
    if not fx.exists():
        fail(name, f"missing {fx}")
        return
    cfg = json.loads(fx.read_text(encoding="utf-8"))
    if cfg.get("broll_map"):
        fail(name, "fixture must have NO broll_map (one-plan synthesis)")
        return
    real_shorts, sid = make_short.SHORTS, "osonish-clip-01"
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        (td / "configs").mkdir()
        (td / "configs" / f"{sid}.json").write_text(
            json.dumps(cfg), encoding="utf-8")
        try:
            make_short.SHORTS = td
            s = make_short.Short(sid)
            if s.mode != make_short.CLIENT_MODE:
                fail(name, f"mode {s.mode!r}")
                return
            plans = s.broll_plans()
            if len(plans) != 1 or plans[0]["file"] != "PASS":
                fail(name, f"expected one PASS plan, got {plans}")
                return
            if abs(plans[-1]["end"] - s.total) > 0.25:  # composite's own gate
                fail(name, f"plan end {plans[-1]['end']} != total {s.total}")
                return
            s.words = td / f"{sid}-words.json"
            s.gen_words()
        except SystemExit as e:
            fail(name, f"gen_words exited: {e}")
            return
        finally:
            make_short.SHORTS = real_shorts
        payload = json.loads(s.words.read_text(encoding="utf-8"))
    for k in ("words", "segment_starts_ms", "total_seconds", "style"):
        if k not in payload:
            fail(name, f"words.json missing {k}")
            return
    if payload["style"].get("id") != "osonish":
        fail(name, f"style not the client profile: {payload['style'].get('id')}")
        return
    if payload["source"] == "podcast.uz.vtt sliced":
        fail(name, "client clip must not be labelled podcast.uz.vtt")
        return
    words = payload["words"]
    if len(words) != 7 or words[0]["word"] != "Bizning":
        fail(name, f"words from fixture expected, got {words[:2]}")
        return
    if words[-1]["end"] > payload["total_seconds"]:
        fail(name, f"last word {words[-1]} past total {payload['total_seconds']}")
        return
    ok(name, f"{sid}: {len(words)} words, PASS plan 0-{payload['total_seconds']}s")


UZ_TURNED_COMMA = "ʻ"   # ʻ — oʻ / gʻ, 279x in podcast/podcast.uz.vtt
UZ_COMMA = "ʼ"          # ʼ
LEFT_QUOTE = "‘"        # ‘ — same shape, present in every font we ship
RIGHT_QUOTE = "’"       # ’


def _gen_words_with_profile(profile: dict, words: list[dict], td: Path):
    """Run the REAL Short.gen_words() against a throwaway style profile.

    STYLE-PROFILES.md forbids inventing profiles under style/profiles, so both
    the profile and the config live in a temp dir for the duration of the call.
    Returns (payload, None) or (None, SystemExit message).
    """
    import make_short
    import style_profile as sp

    fx = json.loads((FIXTURES / "client-clip-min.json").read_text(encoding="utf-8"))
    pid = str(profile["id"])
    (td / "profiles").mkdir(exist_ok=True)
    (td / "profiles" / f"{pid}.json").write_text(
        json.dumps(profile, ensure_ascii=False), encoding="utf-8")
    wf = td / "words-in.json"
    wf.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
    cfg = dict(fx, client_id=pid, style_profile=pid,
               captions={"words_file": str(wf)})
    sid = f"{pid}-clip-01"
    (td / "configs").mkdir(exist_ok=True)
    (td / "configs" / f"{sid}.json").write_text(
        json.dumps(cfg, ensure_ascii=False), encoding="utf-8")

    real_shorts, real_profiles = make_short.SHORTS, sp.PROFILES_DIR
    try:
        make_short.SHORTS = td
        sp.PROFILES_DIR = td / "profiles"
        s = make_short.Short(sid)
        s.words = td / f"{sid}-words.json"
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            s.gen_words()
    except SystemExit as e:
        return None, str(e)
    finally:
        make_short.SHORTS, sp.PROFILES_DIR = real_shorts, real_profiles
    payload = json.loads(s.words.read_text(encoding="utf-8"))
    payload["_stdout"] = buf.getvalue()
    return payload, None


def test_font_guard() -> None:
    """ENGINE-FIXME §8.3: a profile naming a font load-font.ts does not load
    must STOP the build. Before this it was a silent system-font fallback with
    exit 0 — i.e. a client shipping in the wrong typeface."""
    name = "font_guard_unloaded_family"
    try:
        import style_profile as sp
    except Exception as e:
        fail(name, f"import: {e}")
        return
    try:
        registry = sp.loaded_fonts()
    except Exception as e:
        fail(name, f"loaded_fonts(): {e}")
        return
    families = set(registry)
    need = {"Anton", "Montserrat", "Montserrat Black", "Oswald", "Bebas Neue",
            "Caveat", "Cal Sans", "Manrope"}
    if not need <= families:
        fail(name, f"load-font.ts missing families: {sorted(need - families)}")
        return
    for fam, files in registry.items():
        for f in files:
            if not (sp.FONT_PUBLIC_DIR / f).exists():
                fail(name, f"{fam}: {f} registered but not in textengine/public")
                return
    # Every profile the engine may read must name loaded fonts only.
    for pid in sp.list_profile_ids():
        if pid.endswith(".draft"):
            continue
        msg = sp.guard_fonts(sp.resolve(pid))
        if msg:
            fail(name, f"profile {pid} rejected by its own guard: {msg}")
            return
    # Unloaded family -> FAIL naming the font AND listing what IS loaded.
    bad = sp.guard_fonts({"id": "smoke", "fonts": {
        "heading": "Unbounded", "body": "Manrope", "money": "Manrope"}})
    if not bad or not bad.startswith("FAIL:") or "Unbounded" not in bad:
        fail(name, f"expected FAIL about Unbounded, got {bad!r}")
        return
    if any(f not in bad for f in families):
        fail(name, f"FAIL text must list every loaded family, got: {bad}")
        return
    # Registered family whose .ttf vanished is just as fatal as an unknown name.
    real_dir = sp.FONT_PUBLIC_DIR
    with tempfile.TemporaryDirectory() as td:
        try:
            sp.FONT_PUBLIC_DIR = Path(td)
            gone = sp.guard_fonts({"id": "smoke", "fonts": {"heading": "Cal Sans"}})
        finally:
            sp.FONT_PUBLIC_DIR = real_dir
    if not gone or "missing file" not in gone:
        fail(name, f"missing .ttf on disk must FAIL, got {gone!r}")
        return
    # And the guard must actually run on the build path, not just exist.
    with tempfile.TemporaryDirectory() as td:
        payload, err = _gen_words_with_profile(
            {"id": "smokebadfont", "fonts": {"heading": "Unbounded",
                                             "body": "Manrope"}},
            [{"start": 0.0, "end": 1.0, "word": "test"}],
            Path(td))
    if payload is not None or not err or "Unbounded" not in err:
        fail(name, f"gen_words did not stop on an unloaded font: {err!r}")
        return
    ok(name, f"{len(families)} families loaded, 4 FAIL cases")


def test_apostrophe_fallback() -> None:
    """ENGINE-FIXME §8.2: Cal Sans / Manrope have no U+02BB — the substitution
    happens at the RENDER layer only; vtt / words.json keep correct Uzbek."""
    name = "apostrophe_render_fallback"
    try:
        import style_profile as sp
    except Exception as e:
        fail(name, f"import: {e}")
        return
    # 1. Coverage is MEASURED from the real cmap, not from a list of names.
    for fam in ("Cal Sans", "Manrope"):
        cps = sp.family_codepoints(fam)
        if not cps:
            fail(name, f"{fam}: cmap unreadable")
            return
        if ord(UZ_TURNED_COMMA) in cps:
            fail(name, f"{fam} now HAS U+02BB - drop the fallback for it")
            return
    for fam in ("Anton", "Montserrat", "Montserrat Black", "Oswald"):
        if ord(UZ_TURNED_COMMA) not in sp.family_codepoints(fam):
            fail(name, f"{fam} lost U+02BB - O·TIZIM captions would degrade")
            return
    # 2. Fonts that cover oʻ/gʻ emit NOTHING -> words.json stays byte-identical.
    for pid in ("otizim", "osonish"):
        if "glyph_fallback" in sp.resolve(pid):
            fail(name, f"{pid} must not carry a fallback map (its fonts cover ʻ)")
            return
    # 3. Brand pair -> turned comma / comma mapped to the same-shaped quotes.
    brand = {"id": "smoke", "fonts": {"heading": "Cal Sans", "body": "Manrope",
                                      "money": "Manrope"}}
    fb = sp.glyph_fallback_for_style(brand)
    want = {UZ_TURNED_COMMA: LEFT_QUOTE, UZ_COMMA: RIGHT_QUOTE}
    for fam in ("Cal Sans", "Manrope"):
        if fb.get(fam) != want:
            fail(name, f"{fam} fallback {fb.get(fam)!r} != {want!r}")
            return
    # 4. Profile may override the measurement (documented escape hatch).
    ov = sp.glyph_fallback_for_style(brand, {"Cal Sans": {UZ_TURNED_COMMA: "'"}})
    if ov.get("Cal Sans") != {UZ_TURNED_COMMA: "'"}:
        fail(name, f"profile override ignored: {ov.get('Cal Sans')!r}")
        return
    # 5. End to end: source text must survive gen_words UNCHANGED.
    words = [{"start": 0.0, "end": 0.8, "word": "o" + UZ_TURNED_COMMA + "zingni"},
             {"start": 0.9, "end": 1.6, "word": "top"},
             {"start": 1.8, "end": 2.6, "word": "g" + UZ_TURNED_COMMA + "alaba"},
             {"start": 2.8, "end": 3.4, "word": "ya" + UZ_COMMA + "ni"}]
    with tempfile.TemporaryDirectory() as td:
        payload, err = _gen_words_with_profile(
            {"id": "smokebrand", "fonts": {"heading": "Cal Sans",
                                           "body": "Manrope",
                                           "money": "Manrope"}},
            words, Path(td))
    if err or payload is None:
        fail(name, f"gen_words failed: {err}")
        return
    got = [w["word"] for w in payload["words"]]
    if got != [w["word"] for w in words]:
        fail(name, f"SOURCE TEXT WAS REWRITTEN: {got}")
        return
    if payload["style"].get("glyph_fallback", {}).get("Cal Sans") != want:
        fail(name, f"words.json carries no fallback map: {payload['style']}")
        return
    if "WARN" not in payload["_stdout"] or "U+02BB" not in payload["_stdout"]:
        fail(name, f"build log must WARN about the substitution: {payload['_stdout']!r}")
        return
    # 6. The renderer must actually apply it where text is drawn.
    cv = PROJECT / "textengine" / "src" / "CaptionedVideo"
    style_ts = (cv / "styleProfile.ts").read_text(encoding="utf-8")
    page_tsx = (cv / "Page.tsx").read_text(encoding="utf-8")
    kt_tsx = (cv / "KeyTakeaway.tsx").read_text(encoding="utf-8")
    if "applyGlyphFallback" not in style_ts or "export function drawText" not in style_ts:
        fail(name, "styleProfile.ts lost the fallback helpers")
        return
    if page_tsx.count("drawText(") < 4:
        fail(name, f"Page.tsx draws text without the fallback "
                   f"({page_tsx.count('drawText(')} of 4 sites wired)")
        return
    if "applyGlyphFallback(active.text" not in kt_tsx:
        fail(name, "KeyTakeaway.tsx draws text without the fallback")
        return
    ok(name, f"Cal Sans/Manrope ʻ→‘ ʼ→’, source untouched ({len(got)} words)")


def test_brand_fonts_shipped() -> None:
    """A font may not ship without the licence text we verified (project law)."""
    name = "brand_fonts_licensed"
    pub = PROJECT / "textengine" / "public"
    need = {
        "CalSans-Regular.ttf": "CalSans-OFL.txt",
        "Manrope-Regular.ttf": "Manrope-OFL.txt",
        "Manrope-ExtraBold.ttf": "Manrope-OFL.txt",
    }
    for ttf, lic in need.items():
        if not (pub / ttf).exists() or (pub / ttf).stat().st_size < 20_000:
            fail(name, f"missing/short font file: {ttf}")
            return
        lp = pub / lic
        if not lp.exists():
            fail(name, f"{ttf} ships without {lic}")
            return
        text = lp.read_text(encoding="utf-8", errors="replace")
        if "SIL Open Font License" not in text or "Version 1.1" not in text:
            fail(name, f"{lic} is not the SIL OFL 1.1 text")
            return
    ok(name, f"{len(need)} brand font files + OFL 1.1")


def _run_module_selftest(name: str, module: str) -> None:
    """Run a module's own --selftest suite as one smoke case (its own output is
    swallowed; only the tally, or the failing lines, are reported here)."""
    try:
        mod = __import__(module)
    except Exception as e:
        fail(name, f"import {module}: {e}")
        return
    if not hasattr(mod, "selftest"):
        fail(name, f"{module}.selftest() missing")
        return
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            rc = mod.selftest()
    except (Exception, SystemExit) as e:
        fail(name, f"{module}.selftest() raised {type(e).__name__}: {e}")
        return
    lines = buf.getvalue().splitlines()
    bad = [ln.strip() for ln in lines if ln.strip().startswith("FAIL")]
    if rc != 0 or bad:
        fail(name, f"rc={rc} " + ("; ".join(bad[:4]) or "no FAIL line but rc != 0"))
        return
    tally = next((ln for ln in reversed(lines) if "PASS=" in ln), "")
    ok(name, tally.strip("= ") or f"{module}.selftest() rc=0")


def test_timemap_selftest() -> None:
    """ENGINE-FIXME §7.2/6: the TIME-MAP suite is a mandatory gate now - its
    BLOCKER (every short word counted as a monotonic repair) shipped because
    neither planner module was wired into this file."""
    _run_module_selftest("timemap_selftest", "timemap")


def test_filler_cut_selftest() -> None:
    """ENGINE-FIXME §7.2/6: same for the filler-cut planner."""
    _run_module_selftest("filler_cut_selftest", "filler_cut")


def test_tg_ingest_state_junk() -> None:
    """ENGINE-FIXME §7.4: a hand-edited state file whose files{} values are not
    objects hit the REAL pull path as a raw AttributeError (resolve_target and the
    "уже принят ранее" line both call .get('path') on the value). No network and
    no token here - only load_state() on a temp path plus resolve_target()."""
    name = "tg_state_junk_records"
    try:
        import tg_ingest
    except Exception as e:                                    # noqa: BLE001
        fail(name, f"import tg_ingest: {e}")
        return
    keep = tg_ingest.STATE_PATH
    junk = {"version": 1, "last_update_id": True,
            "files": {"good": {"path": "inbox/clients/x/tg-1.mp4", "size": 10},
                      "as_string": "inbox/clients/x/tg-2.mp4",
                      "as_number": 42, "as_list": ["a", 1], "as_null": None,
                      "path_not_text": {"path": 7}}}
    try:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            tg_ingest.STATE_PATH = tmp / "tg_ingest_state.json"
            tg_ingest.STATE_PATH.write_text(json.dumps(junk), encoding="utf-8")
            dest = tmp / "inbox"
            dest.mkdir()
            (dest / "tg-1.mp4").write_bytes(b"x" * 10)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                st = tg_ingest.load_state()
                target = tg_ingest.resolve_target(dest, "tg-1.mp4", "uid-new", st)
                known = st["files"].get("as_string")
                known_path = known.get("path") if known else None
    except Exception as e:                                    # noqa: BLE001
        fail(name, f"real pull path raised {type(e).__name__}: {e}")
        return
    finally:
        tg_ingest.STATE_PATH = keep
    if set(st["files"]) != {"good"}:
        fail(name, f"junk records survived: {sorted(st['files'])}")
    elif st["last_update_id"] != 0:
        fail(name, f"last_update_id={st['last_update_id']!r} (True is not an offset)")
    elif known_path is not None:
        fail(name, "a dropped record still answers .get('path')")
    elif "warn" not in buf.getvalue():
        fail(name, "records were dropped SILENTLY - the owner must be told")
    else:
        ok(name, f"5 junk records dropped, 1 kept, resolve_target -> {target.name}")


def test_brand_dna_selftest() -> None:
    """ENGINE-FIXME §7.3/5: the brand-DNA suite (WCAG math, colour-type flip,
    CSS/<link> parsing, extraction thresholds) ran by hand only - so its own
    over-corrections were found by an outside agent, not by the gate."""
    _run_module_selftest("brand_dna_selftest", "brand_dna")


def test_tg_readonly_guard() -> None:
    """The Telegram user session must be read-only and pinned to one group BY
    CODE. This case does not just run the suite: it insists that the specific
    guard cases exist and passed, so deleting the guard turns smoke red instead
    of quietly shrinking the tally.

    Not reusable via _run_module_selftest(): that suite prints simulated
    'FAIL tg-201.mp4 сеть: ...' lines on purpose, so the tally line is the only
    honest verdict here.
    """
    name = "tg_readonly_guard"
    try:
        mod = __import__("tg_pull_telethon")
    except Exception as e:
        fail(name, f"import tg_pull_telethon: {e}")
        return
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            rc = mod.selftest()
    except (Exception, SystemExit) as e:
        fail(name, f"selftest() raised {type(e).__name__}: {e}")
        return
    out = buf.getvalue()
    tally = next((ln for ln in reversed(out.splitlines()) if "selftest PASS=" in ln), "")
    if rc != 0 or "FAIL=0" not in tally:
        bad = [ln.strip() for ln in out.splitlines() if ln.strip().startswith("FAIL  ")]
        fail(name, f"rc={rc} {tally.strip()} " + "; ".join(bad[:4]))
        return
    # anti-vacuity: these exact proofs must be present and green
    must = [
        "guard_write_methods_raise",            # send/delete/edit/... raise
        "guard_raw_write_requests_refused",     # raw invoke of a writer refused
        "guard_foreign_peer_refused",           # another chat refused
        "guard_saved_messages_refused",         # own Saved Messages refused
        "guard_allowed_reads_pass",             # the tool still works
        "guard_wrapper_hides_raw_client",       # no raw client off the wrapper
        "guard_grabbed_raw_client_still_refuses",
        "guard_works_on_real_telegramclient",   # not only against the stub
        "guard_floodwait_stops_pull",           # no retry storm
    ]
    # Second round: the nine escapes an outside red team demonstrated with
    # runnable code (research/factory/TG-LOCKDOWN-FINDINGS.md). Each case first
    # reproduces the ORIGINAL escape, then asserts it now refuses - so a future
    # edit that reopens one of them turns this gate red by name.
    must += [
        "escape_b1_raw_sender_send_refused",        # client._sender.send(...)
        "escape_b1_every_sender_factory_guarded",
        "escape_b1_new_sender_refuses_writes",      # exported/borrowed senders
        "escape_b1_foreign_sender_rejected_by_call",
        "escape_b1_preflight_refuses_half_locked_client",
        "escape_b2_client_secrets_sealed",          # session/api_id/api_hash
        "escape_b2_wrapper_gives_nothing",
        "escape_b3_peer_checked_after_resolve",     # pin ran before resolve()
        "escape_b4_peerless_get_messages_refused",  # messages.GetMessages
        "escape_b4_download_refresh_uses_channel_form",
        "escape_b5_getdifference_refused_and_unused",   # every chat's messages
        "escape_b5_on_login_sends_only_getstate",
        "escape_b5_update_loop_disarmed",
        "escape_b6_policy_cannot_be_widened",       # public mutable pin
        "escape_b7_repo_has_one_telethon_entry",    # repo-level second door
        "escape_b7_saved_sender_refuses_user_session",
        "escape_b8_background_refusal_is_not_fatal",   # pull survives a refusal
        "escape_b8_refusal_in_foreground_stops_pull",  # ...but never silently
        "escape_b9_flood_threshold_is_sane",        # 0 killed 1.1 GB over 3 s
        "escape_small_name_spoofing_refused",
        "escape_small_scrub_covers_bare_channel_id",
        "escape_small_api_id_is_secret",
        "escape_small_main_scrubs_internal_errors",
    ]
    missing = [m for m in must if f"PASS  {m}" not in out]
    if missing:
        fail(name, "guard proofs missing/not green: " + ", ".join(missing))
        return
    ok(name, f"{tally.strip('= ')}, {len(must)} guard proofs green")


def main() -> int:
    print("=== smoke_engine ===")
    test_docs_router()
    test_agents_gotchas_clean()
    test_configs_load()
    test_style_pass_fixture()
    test_biznes_viz_fixture()
    test_bot_norm_sid()
    test_cut_is_stale_real()
    test_vtt_words_slice()
    test_media_optional()
    test_page_schedule_money_cascade()
    test_page_schedule_speech_push_cap()
    test_style_profiles()
    test_client_clip_guard()
    test_client_clip_words_and_plans()
    test_subtitle_offset_clamp()
    test_brand_fonts_shipped()
    test_font_guard()
    test_apostrophe_fallback()
    test_timemap_selftest()
    test_filler_cut_selftest()
    test_brand_dna_selftest()
    test_tg_ingest_state_junk()
    test_tg_readonly_guard()
    print(f"\n=== result PASS={passed} FAIL={failed} SKIP={skipped} ===")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
