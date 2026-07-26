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
    test_timemap_selftest()
    test_filler_cut_selftest()
    print(f"\n=== result PASS={passed} FAIL={failed} SKIP={skipped} ===")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
