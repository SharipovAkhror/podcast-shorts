"""Config-driven montage builder for all shorts (generalised from short-04).

Usage:  python scripts/make_short.py 01 [--skip-text]
        python scripts/make_short.py acme-01        # _mode=client-clip

Design:
  - captions from podcast.uz.vtt; FACE no-upscale; b-roll lanczos.
  - alpha text webm: -c:v libvpx; filter-graph concat (not demuxer).
  - outro: DAVOMI -> YouTube (2.8s) appended after cut.

Modes (config `_mode`, default podcast):
  - podcast (default): episode + segments_full + podcast.uz.vtt. Unchanged.
  - client-clip (CLIENT-CLIPS-SPEC §3/§7 A): source = ONE ready clip, captions
    from cfg captions.vtt / captions.words_file (never podcast.uz.vtt),
    broll_map optional (single PASS/FACE plan), own style_profile REQUIRED.
"""
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import style_profile
import vtt_words
from outro_card import build_youtube_outro

PROJECT = Path(__file__).resolve().parent.parent
FFMPEG = PROJECT / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"
FFPROBE = FFMPEG.with_name("ffprobe.exe")
TEXTENGINE = PROJECT / "textengine"
SHORTS = PROJECT / "shorts"
BUILD = PROJECT / "build"
VTT = PROJECT / "podcast" / "podcast.uz.vtt"
FONTS = PROJECT / "assets" / "fonts"
OUTRO_DUR = 2.8
OUTRO_FADE = 0.5  # 15f @ 30fps, in the 12-20f owner-required range
OUTRO_HOP_SFX = PROJECT / "assets" / "sfx" / "trans" / "whoosh-1486.mp3"
CLIENT_MODE = "client-clip"
# Plans whose media IS the cut: FACE = blur bg + side crop (landscape source),
# PASS = already-vertical clip straight through (FACE crop aborts on 1080x1920).
CUT_PLANS = ("FACE", "PASS")
SLUG_RE = re.compile(r"[a-z0-9][a-z0-9-]*")
STYLE_DOC = "see style/STYLE-PROFILES.md + research/factory/CLIENT-CLIPS-SPEC.md"
# Known `_mode` values; absent/empty still means "podcast" (01..23 back-compat).
# A typo used to degrade SILENTLY into podcast mode — podcast.uz.vtt words +
# O-TIZIM gold on a client clip, exit 0 (ENGINE-FIXME §7.1.1) → now a FAIL.
MODES = ("podcast", CLIENT_MODE)
# Music fade starts at total-1.2s (outro xfade at total-0.5s): a shorter cut
# pushes those offsets negative (ENGINE-FIXME §7.1.3).
MIN_TOTAL_S = 1.5
# Real duration/size from `ffmpeg -i` stderr — this build has no ffprobe (GOTCHAS X3).
DUR_RE = re.compile(r"Duration:\s*(\d+):(\d{2}):(\d{2}(?:\.\d+)?)")
DIM_RE = re.compile(r"[\s,](\d{2,5})x(\d{2,5})(?:[\s,\]]|$)")
PROBE_OVER_TOL = 0.05   # config total above the real duration → FAIL
PROBE_SHORT_WARN = 0.5  # config total this much below it → loud WARN


def run(cmd, label, cwd=PROJECT):
    print(f"=== {label} ===", flush=True)
    r = subprocess.run([str(c) for c in cmd], cwd=cwd)
    if r.returncode != 0:
        sys.exit(f"FAIL: {label}")


def check_output(path, min_bytes=10_000):
    p = Path(path)
    if not p.exists() or p.stat().st_size < min_bytes:
        sys.exit(f"FAIL: output missing/too small: {path}")


def _probe_ffprobe(p):
    """(duration_s, display_w, display_h) via ffprobe, honouring ROTATION.

    ENGINE-FIXME §7.1 (verifier finding): a phone shoots portrait as CODED
    1920x1080 plus a 90° display matrix. Reading only the coded size calls the
    single most common client clip "landscape" and lets the FACE guard through
    on a clip that will actually render vertical. ffprobe DOES ship with this
    build (GOTCHAS X3 was wrong), so ask it and swap the axes when rotated.
    Returns (None, None, None) if ffprobe is missing or says nothing usable.
    """
    if not FFPROBE.exists():
        return None, None, None
    cmd = [str(FFPROBE), "-v", "error", "-select_streams", "v:0",
           "-print_format", "json",
           "-show_entries",
           # side data is its OWN section name: "stream=...,side_data_list" returns
           # empty objects and silently loses the rotation (measured 2026-07-26).
           "stream=width,height,duration:stream_side_data=rotation"
           ":stream_tags=rotate:format=duration",
           str(p)]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=60)
        data = json.loads((r.stdout or b"{}").decode("utf-8", "replace") or "{}")
    except (OSError, subprocess.SubprocessError, ValueError):
        return None, None, None
    streams = data.get("streams") or []
    st = streams[0] if streams else {}
    w, h = st.get("width"), st.get("height")
    dur = st.get("duration") or (data.get("format") or {}).get("duration")
    try:
        dur = float(dur) if dur is not None else None
    except (TypeError, ValueError):
        dur = None
    rot = 0.0
    for sd in (st.get("side_data_list") or []):
        if "rotation" in sd:
            try:
                rot = float(sd["rotation"])
            except (TypeError, ValueError):
                rot = 0.0
            break
    else:
        try:
            rot = float((st.get("tags") or {}).get("rotate") or 0)
        except (TypeError, ValueError):
            rot = 0.0
    if w and h and int(abs(rot)) % 180 == 90:
        w, h = h, w  # display orientation, not coded orientation
    return dur, (int(w) if w else None), (int(h) if h else None)


def probe_media(path):
    """(duration_s, width, height) — ffprobe first, `ffmpeg -i` stderr as fallback.

    ENGINE-FIXME §7.1.4: segments_full is hand-typed, so a wrong T silently
    desyncs composite `-t`, the music fade and the outro xfade. Any field we
    cannot parse comes back None — the caller degrades to a warning, it never
    guesses. Width/height are DISPLAY dimensions when ffprobe answers; the
    stderr fallback reports coded dimensions and cannot see rotation.
    """
    p = Path(path)
    if not p.exists():
        return None, None, None
    dur, w, h = _probe_ffprobe(p)
    if dur is not None and w and h:
        return dur, w, h
    if not FFMPEG.exists():
        return dur, w, h
    try:
        r = subprocess.run([str(FFMPEG), "-hide_banner", "-i", str(p)],
                           capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None, None, None
    err = (r.stderr or b"").decode("utf-8", "replace")
    dur = None
    m = DUR_RE.search(err)
    if m:
        try:
            dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
        except ValueError:
            dur = None
    w = h = None
    for line in err.splitlines():
        if "Video:" in line:
            d = DIM_RE.search(line.split("Video:", 1)[1])
            if d:
                w, h = int(d.group(1)), int(d.group(2))
            break
    return dur, w, h


def guard_client_clip(cfg):
    """FAIL message for an unidentified/mis-typed config mode, else None.

    CLIENT-CLIPS-SPEC §1: client work needs its own client_id + style profile.
    O·TIZIM defaults (otizim palette, podcast.uz.vtt, Uch Avlod outro card) must
    never leak onto a paying client's clip — so here they are errors, not
    fallbacks. No-op for podcast configs (no `_mode`), so 01..23 are untouched.
    """
    mode = str(cfg.get("_mode") or "podcast").strip()
    if mode not in MODES:
        return (f"FAIL: unknown _mode {cfg.get('_mode')!r} - valid: "
                f"{', '.join(MODES)} (key absent = podcast). A typo used to fall "
                "back to podcast: podcast.uz.vtt words + O-TIZIM gold on client "
                f"work. (style-pass is spec-only, not implemented.) {STYLE_DOC}")
    if mode != CLIENT_MODE:
        return None
    cid = str(cfg.get("client_id") or "").strip()
    if not cid:
        return (f"FAIL: {CLIENT_MODE} requires client_id (lowercase latin slug, "
                f"e.g. \"acme\"); {STYLE_DOC}")
    if not SLUG_RE.fullmatch(cid):
        return f"FAIL: client_id {cid!r} must be a lowercase latin slug; {STYLE_DOC}"
    sp = str(cfg.get("style_profile") or "").strip()
    if not sp:
        return (f"FAIL: client {cid!r} requires own style_profile "
                f"(style/profiles/{cid}.json); {STYLE_DOC}")
    if sp.lower() == style_profile.DEFAULT_ID and cid != style_profile.DEFAULT_ID:
        return (f"FAIL: style_profile {sp!r} is O-TIZIM's, not allowed on client "
                f"{cid!r}; every client gets its own profile; {STYLE_DOC}")
    prof = style_profile.profiles_dir() / f"{sp}.json"
    if not prof.exists():
        return (f"FAIL: style_profile {sp!r} not found at {prof} - approve 2-3 "
                f"style probes first; {STYLE_DOC}")
    if cfg.get("vtt"):
        return (f"FAIL: {CLIENT_MODE} must not use podcast `vtt` ({cfg['vtt']!r}) "
                "- put the clip's own transcript in captions.vtt / "
                "captions.words_file")
    cap = cfg.get("captions") or {}
    have = [k for k in ("vtt", "words_file") if cap.get(k)]
    if len(have) != 1:
        return (f"FAIL: {CLIENT_MODE} needs exactly ONE caption source: "
                f"captions.vtt OR captions.words_file (got {have or 'none'})")
    outro = str(cfg.get("outro_style") or "").strip().lower()
    if outro not in ("none", "youtube_card"):
        return (f"FAIL: {CLIENT_MODE} requires explicit outro_style \"none\" or "
                f"\"youtube_card\" (got {cfg.get('outro_style')!r}) - otherwise "
                "the Uch Avlod card lands on client work")
    if outro == "youtube_card":
        miss = [k for k in ("yt_channel", "outro_thumb") if not cfg.get(k)]
        if miss:
            return (f"FAIL: outro_style=youtube_card on client {cid!r} needs "
                    f"{', '.join(miss)} (else Uch Avlod / O-TIZIM defaults leak)")
    return None


class Short:
    def __init__(self, sid):
        self.sid = sid
        cfg_path = SHORTS / "configs" / f"{sid}.json"
        if not cfg_path.exists():
            sys.exit(f"FAIL: config not found: {cfg_path}")
        self.cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        self.mode = str(self.cfg.get("_mode") or "podcast").strip()
        # Client identity BEFORE any ffmpeg work (CLIENT-CLIPS-SPEC §1).
        guard = guard_client_clip(self.cfg)
        if guard:
            sys.exit(guard)
        self.source = PROJECT / self.cfg["source"]
        if not self.cfg.get("segments_full"):
            sys.exit(f"FAIL: {sid}: segments_full required ({CLIENT_MODE}: "
                     "[[0, clip_duration]]; no ffprobe here -> read Duration "
                     "from `ffmpeg -i <clip>`)")
        
        self.segments = []
        for s in self.cfg["segments_full"]:
            if len(s) != 2:
                sys.exit(f"FAIL: {sid}: segments_full item {s} is not a pair [start, end]")
            try:
                a, b = float(s[0]), float(s[1])
            except (TypeError, ValueError):
                sys.exit(f"FAIL: {sid}: segments_full item {s} contains NaN or non-numbers")
            if a < 0 or b < 0:
                sys.exit(f"FAIL: {sid}: segments_full item {s} has negative times")
            if a >= b:
                sys.exit(f"FAIL: {sid}: segments_full item {s} start >= end")
            if math.isnan(a) or math.isnan(b) or math.isinf(a) or math.isinf(b):
                sys.exit(f"FAIL: {sid}: segments_full item {s} contains NaN/Inf")
            self.segments.append((a, b))
        BUILD.mkdir(exist_ok=True)
        self.cut = BUILD / f"{sid}-cut.mp4"
        self.cut_meta = BUILD / f"{sid}-cut.segments.json"
        self.words = BUILD / f"{sid}-words.json"
        self.music = PROJECT / "assets" / "music" / self.cfg.get("music", "tension-candidate.mp3")
        self.music_vol = self.cfg.get("music_vol", 0.18)
        # Optional 2nd bed: tone change at a turning point (owner note 2026-07-17).
        # music2 crossfades in at music_switch with a whoosh impact ("smooth but felt").
        self.music2 = self.cfg.get("music2")
        self.music_switch = self.cfg.get("music_switch")
        self.music2_vol = self.cfg.get("music2_vol", self.music_vol)
        self.music_switch_xf = self.cfg.get("music_switch_xf", 0.8)
        self.face_x = self.cfg.get("face_crop_x", 460)
        self.total = sum(b - a for a, b in self.segments)
        # ENGINE-FIXME §7.1.3: presence of segments_full was the only check, so a
        # 0.8s "clip" produced afade st=-0.4 / xfade offset=0.3 instead of a FAIL.
        if self.total < MIN_TOTAL_S:
            sys.exit(f"FAIL: {sid}: segments_full total {self.total:.2f}s < "
                     f"{MIN_TOTAL_S}s minimum - music fade / outro offsets go "
                     "negative on a cut this short")
        if self.mode == CLIENT_MODE:
            self._check_client_source()

    def _check_client_source(self):
        """CLIENT_MODE only: check the hand-typed config against the real file.

        ENGINE-FIXME §7.1.4 (duration) + §7.1.3 (FACE on a vertical clip). Podcast
        configs never reach this. Unparsable stderr → WARN, never a guess; a
        missing source stays build_cut's FAIL.
        """
        if not self.source.exists():
            return  # build_cut owns that FAIL; nothing to probe
        dur, w, h = probe_media(self.source)
        if dur is None:
            print(f"[{self.sid}] WARN no Duration in `ffmpeg -i "
                  f"{self.source.name}` - segments_full total "
                  f"{self.total:.2f}s stays UNVERIFIED")
        elif self.total > dur + PROBE_OVER_TOL:
            sys.exit(f"FAIL: {self.sid}: segments_full total {self.total:.2f}s > real "
                     f"clip duration {dur:.2f}s ({self.source.name}) - every offset "
                     "(composite -t, music fade, outro xfade) would be wrong; retype "
                     "segments_full from `ffmpeg -i <clip>` Duration")
        elif dur - self.total > PROBE_SHORT_WARN:
            print(f"[{self.sid}] WARN segments_full total {self.total:.2f}s is "
                  f"{dur - self.total:.2f}s SHORT of the real clip ({dur:.2f}s) - "
                  f"{dur - self.total:.2f}s of the end will be dropped; intended?")
        faces = [p for p in (self.cfg.get("broll_map") or [])
                 if str(p.get("file")) == "FACE"]
        if faces and w and h and h >= w:
            sys.exit(f"FAIL: {self.sid}: broll_map file=\"FACE\" on an already "
                     f"vertical clip ({w}x{h}) - FACE is the LANDSCAPE path (blur bg "
                     "+ side crop) and ffmpeg aborts here with \"Invalid too big or "
                     "non positive size for width 1080\"; use \"PASS\" (or omit "
                     "broll_map) for a 9:16 clip")

    def build_cut(self):
        if not self.source.exists():
            sys.exit(f"FAIL: source not found: {self.source}")
        parts, maps = [], ""
        for i, (a, b) in enumerate(self.segments):
            parts.append(f"[0:v]trim={a}:{b},setpts=PTS-STARTPTS[v{i}];"
                         f"[0:a]atrim={a}:{b},asetpts=PTS-STARTPTS[a{i}];")
            maps += f"[v{i}][a{i}]"
        fc = "".join(parts) + f"{maps}concat=n={len(self.segments)}:v=1:a=1[v][a]"
        run([FFMPEG, "-y", "-v", "error", "-i", self.source,
             "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
             "-c:v", "libx264", "-crf", "18", "-preset", "medium",
             "-c:a", "aac", "-b:a", "192k", self.cut], f"[{self.sid}] cut")
        check_output(self.cut, 300_000)
        self.cut_meta.write_text(json.dumps(self.segments), encoding="utf-8")

    def cut_is_stale(self):
        """True if build/NN-cut.mp4 was cut with different segments_full than
        the current config (e.g. leftover from an earlier session/pilot) —
        reusing it silently desyncs self.total from the real cut length and
        breaks the outro crossfade offset (found on short-03, 2026-07-17)."""
        if not self.cut.exists():
            return True
        if not self.cut_meta.exists():
            return True  # pre-existing cut with no recorded segments -> can't trust it
        try:
            saved = json.loads(self.cut_meta.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return True
        return [tuple(s) for s in saved] != self.segments

    def _slice_vtt(self, vtt_path):
        return vtt_words.build_cut_words(
            vtt_path, self.segments,
            fixups=self.cfg.get("fixups", {}),
            money=set(self.cfg.get("money", [])),
            drop=self.cfg.get("drop", []),
            overrides=self.cfg.get("overrides", []))

    def _client_words(self):
        """Captions for CLIENT_MODE: the clip's OWN sidecar vtt or a prepared
        words_file — never podcast.uz.vtt (that would put O·TIZIM words on a
        stranger's face). ASR text stays garbage for uz: words_file text must be
        hand-corrected, ASR is timings only (project law)."""
        cap = self.cfg.get("captions") or {}
        if cap.get("vtt"):
            path = PROJECT / cap["vtt"]
            if not path.exists():
                sys.exit(f"FAIL: captions.vtt not found: {path}")
            out = self._slice_vtt(path)
            # ENGINE-FIXME §7.1.2: the words_file route FAILed on an empty list and
            # this one did not → a sidecar vtt whose window misses the clip shipped
            # a caption-free video with exit 0. Same FAIL on both routes now.
            if not out:
                sys.exit(f"FAIL: captions.vtt gave 0 words inside the clip window "
                         f"{self.segments}: {path} - wrong sidecar or wrong "
                         "segments_full (a client clip is never caption-free)")
            return out
        path = PROJECT / cap["words_file"]
        if not path.exists():
            sys.exit(f"FAIL: captions.words_file not found: {path}")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as e:
            sys.exit(f"FAIL: captions.words_file unreadable: {path}: {e}")
        # A top-level scalar used to reach enumerate() as a raw TypeError.
        if isinstance(data, dict):
            raw = data.get("words") or []
        elif isinstance(data, list):
            raw = data
        else:
            raw = None
        if not isinstance(raw, list):
            sys.exit(f"FAIL: captions.words_file must be [{{start,end,word}}, ...] "
                     f"or {{\"words\": [...]}}, got {type(data).__name__}: {path}")
        out = []
        for i, w in enumerate(raw):
            try:
                st, en, word = float(w["start"]), float(w["end"]), w["word"]
            except (KeyError, TypeError, ValueError, IndexError):
                sys.exit(f"FAIL: captions.words_file[{i}] needs numeric "
                         f"start/end + word (seconds on the CUT clock): {w!r}")
            # NaN/Infinity are valid JSON-module floats and pass EVERY comparison
            # below (NaN < x is False), so they used to land in words.json.
            if not (math.isfinite(st) and math.isfinite(en)):
                sys.exit(f"FAIL: captions.words_file[{i}] non-finite time "
                         f"({st} -> {en}) - NaN/Infinity is not a timestamp")
            if isinstance(word, bool) or not isinstance(word, (str, int, float)):
                sys.exit(f"FAIL: captions.words_file[{i}] word must be a non-empty "
                         f"string (digits ok), got {type(word).__name__}: {w!r}")
            word = str(word).strip()
            if not word:
                sys.exit(f"FAIL: captions.words_file[{i}] empty word - a blank "
                         "caption token is a hole in the D-Stack page")
            if st < 0:
                sys.exit(f"FAIL: captions.words_file[{i}] negative start ({st}) - "
                         "times are seconds on the CUT clock, from 0")
            if en <= st:
                sys.exit(f"FAIL: captions.words_file[{i}] end<=start ({st} -> {en})")
            if out and st < out[-1]["end"] - 1e-6:
                sys.exit(f"FAIL: captions.words_file[{i}] {word!r} starts {st} "
                         f"before previous word ends {out[-1]['end']} - fix the "
                         "timings (must be sorted, non-overlapping)")
            out.append({"start": round(st, 3), "end": round(en, 3), "word": word})
        if not out:
            sys.exit(f"FAIL: captions.words_file has no words: {path}")
        if out[-1]["end"] > self.total + 0.25:
            sys.exit(f"FAIL: captions.words_file ends {out[-1]['end']:.2f}s > cut "
                     f"total {self.total:.2f}s - words must be on the CUT clock")
        return out

    def gen_words(self):
        # ENGINE-FIXME §5: foreign podcast must declare its own style_profile.
        guard = style_profile.guard_style_profile(self.cfg)
        if guard:
            sys.exit(guard)
        if self.mode == CLIENT_MODE:
            cap = self.cfg.get("captions") or {}
            src_label = f"{CLIENT_MODE} {cap.get('vtt') or cap.get('words_file')}"
            out = self._client_words()
        else:
            src_label = "podcast.uz.vtt sliced"
            vtt_path = PROJECT / self.cfg.get("vtt", "podcast/podcast.uz.vtt")
            if not vtt_path.exists():
                sys.exit(f"FAIL: vtt not found: {vtt_path}")
            out = self._slice_vtt(vtt_path)
        # ENGINE-FIXME §3: YouTube auto-VTT often lags real speech by 100–400ms.
        # Config knob (ms) is SUBTRACTED so words appear earlier. Default 0.
        # Calibrate per source: compare whisper large-v3-turbo vs words.json.
        offset_ms = float(self.cfg.get("subtitle_offset_ms", 0) or 0)
        if offset_ms:
            off = offset_ms / 1000.0
            for w in out:
                w["start"] = max(0.0, round(w["start"] - off, 3))
                w["end"] = max(w["start"] + 0.04, round(w["end"] - off, 3))
            print(f"[{self.sid}] subtitle_offset_ms={offset_ms:g} (words shifted earlier)")
        # Mark cut-clock start of every spliced podcast segment. Two DIFFERENT
        # segments can meet mid-page (no sentence punctuation right at the
        # splice) and merge unrelated captions onto one D-Stack page (found on
        # short-02 v2: "asosida" from one topic glued to "Ko'plari depressiyaga"
        # from the next). The text layer forces a page break at each of these.
        seg_starts_ms, acc = [], 0.0
        for (a, b) in self.segments:
            seg_starts_ms.append(round(acc * 1000))
            acc += (b - a)
        # Style profile → Remotion (colors/fonts/money/SFX). Default otizim.
        profile_id = self.cfg.get("style_profile") or style_profile.DEFAULT_ID
        try:
            style = style_profile.resolve(profile_id)
        except (FileNotFoundError, ValueError, OSError, json.JSONDecodeError) as e:
            sys.exit(f"FAIL: style_profile {profile_id!r}: {e}")
        # ENGINE-FIXME §8.3: a profile may only name fonts load-font.ts loads.
        # Without this the renderer silently substituted a system font (exit 0)
        # — that is how a client ships in the wrong typeface.
        font_fail = style_profile.guard_fonts(style)
        if font_fail:
            sys.exit(font_fail)
        # ENGINE-FIXME §8.2: brand fonts without U+02BB/U+02BC (Cal Sans,
        # Manrope) get a DRAW-TIME substitution to the same-shaped quotes. The
        # source text stays correct Uzbek everywhere; only the frame changes.
        for family, table in (style.get("glyph_fallback") or {}).items():
            for src, dst in table.items():
                print(f"[{self.sid}] WARN font {family!r} has no U+{ord(src):04X} "
                      f"{src!r} -> rendered as U+{ord(dst):04X} {dst!r} "
                      "(render layer only; vtt/words.json keep the Uzbek "
                      "original) - ENGINE-FIXME §8.2")
        # ENGINE-FIXME §7.1.5: caption language from the profile instead of a
        # hardcoded "uz" — CLIENT_MODE only. The 12 podcast configs keep the
        # literal "uz" on purpose: their words.json (tracked in git, e.g.
        # textengine/public/21-words.json) must stay byte-identical, and otizim's
        # caption_lang is "uz-latn". The style block carries caption_lang anyway.
        lang = "uz"
        if self.mode == CLIENT_MODE:
            lang = str(style.get("caption_lang") or "uz").strip() or "uz"
        # Optional longform overlays (chapter bar + key-takeaway). Pass-through
        # from config; empty/absent on short teasers. Additive — does not change
        # D-Stack path when fields are missing (BUILD-01 ERP-lie longform).
        payload = {
            "language": lang,
            "source": src_label,
            "words": out,
            "segment_starts_ms": seg_starts_ms,
            "total_seconds": round(self.total, 3),
            "subtitle_offset_ms": offset_ms,
            "style": style,
        }
        if self.cfg.get("chapters"):
            payload["chapters"] = self.cfg["chapters"]
        if self.cfg.get("key_takeaways"):
            payload["key_takeaways"] = self.cfg["key_takeaways"]
        self.words.write_text(json.dumps(
            payload, ensure_ascii=False, indent=2), encoding="utf-8")
        plates = [w["word"] for w in out if w["word"] in set(self.cfg.get("money", []))]
        print(f"[{self.sid}] words: {len(out)} over {self.total:.1f}s, plates={plates}"
              f"  style={style.get('id')}"
              f"  chapters={len(self.cfg.get('chapters') or [])}"
              f"  takeaways={len(self.cfg.get('key_takeaways') or [])}")

    def _sync_sfx_public(self):
        """Mirror assets/sfx/sets/* → textengine/public/sfx/sets (mp3 gitignored)."""
        src_sets = PROJECT / "assets" / "sfx" / "sets"
        dst_sets = TEXTENGINE / "public" / "sfx" / "sets"
        if src_sets.is_dir():
            for set_dir in src_sets.iterdir():
                if not set_dir.is_dir():
                    continue
                dest = dst_sets / set_dir.name
                dest.mkdir(parents=True, exist_ok=True)
                for f in set_dir.glob("*.mp3"):
                    shutil.copy2(f, dest / f.name)
        # Legacy root sfx/ (older templates + otizim fallback)
        pub_sfx = TEXTENGINE / "public" / "sfx"
        pub_sfx.mkdir(parents=True, exist_ok=True)
        for name in ("click.mp3", "whoosh.mp3", "typing.mp3"):
            root = PROJECT / "assets" / "sfx" / name
            if root.exists():
                shutil.copy2(root, pub_sfx / name)

    def render_text(self):
        pub = TEXTENGINE / "public"
        self._sync_sfx_public()
        shutil.copy(self.words, pub / f"{self.sid}-words.json")
        shutil.copy(self.cut, pub / "sample-video.mp4")
        out = BUILD / f"{self.sid}-layer.webm"
        run(["npx.cmd", "remotion", "render", "CaptionedVideo", out,
             "--props", json.dumps({"subtitlesFile": f"{self.sid}-words.json"}),
             "--gl=angle", "--codec=vp8",
             "--pixel-format=yuva420p", "--image-format=png"],
            f"[{self.sid}] remotion text layer", cwd=TEXTENGINE)
        check_output(out, 30_000)

    def _money_times(self):
        """Cut-clock starts of digit plates (for SFX)."""
        money = set(self.cfg.get("money", []))
        if not money or not self.words.exists():
            return []
        data = json.loads(self.words.read_text(encoding="utf-8"))
        return [w["start"] for w in data.get("words", []) if w.get("word") in money]

    def _money_sfx(self):
        """(click, typing, whoosh) for the ffmpeg money mix.

        ENGINE-FIXME §7.1.5: these were hardcoded to the root assets/sfx/*.mp3, so
        a CLIENT profile's `sfx_set` only reached the Remotion layer. Resolved from
        the set in CLIENT_MODE, root files as fallback when the set lacks one.
        Podcast configs deliberately keep the root files: 01..23 masters must stay
        byte-identical, and for osonish (21-23) the set files are NOT copies of the
        root ones — switching their ffmpeg money SFX is an ENGINE-FIXME §5 leftover
        that needs an owner-approved re-render, not a silent audio change here.
        """
        root = PROJECT / "assets" / "sfx"
        names = ("click.mp3", "typing.mp3", "whoosh.mp3")
        if self.mode != CLIENT_MODE:
            return [root / n for n in names]
        try:
            sset = style_profile.resolve(
                self.cfg.get("style_profile") or style_profile.DEFAULT_ID
            ).get("sfx_set")
        except (FileNotFoundError, ValueError, OSError, json.JSONDecodeError):
            sset = None
        out = []
        for name in names:
            p = root / "sets" / str(sset) / name if sset else None
            out.append(p if p and p.exists() else root / name)
        return out

    def broll_plans(self):
        """b-roll plans. montage-first is relaxed for CLIENT_MODE (spec §7 A):
        broll_map may be a single FACE/PASS plan or absent entirely."""
        plans = self.cfg.get("broll_map")
        if plans:
            return plans
        if self.mode != CLIENT_MODE:
            sys.exit(f"FAIL: {self.sid}: broll_map required (mode={self.mode!r})")
        print(f"[{self.sid}] no broll_map -> one PASS plan 0..{self.total:.2f} "
              "(9:16 source assumed; use file=FACE for a landscape clip)")
        return [{"start": 0.0, "end": round(self.total, 3),
                 "file": "PASS", "label": "full-clip"}]

    def composite(self):
        plans = self.broll_plans()
        if abs(plans[-1]["end"] - self.total) > 0.25:
            sys.exit(f"FAIL: broll end {plans[-1]['end']} != cut total {self.total:.2f}")
        # b-roll variety guard (owner law 2026-07-17): warn on repeats / long holds
        seen = {}
        for p in plans:
            if p["file"] in CUT_PLANS:
                continue
            if p["end"] - p["start"] > 3.5:
                print(f"[{self.sid}] WARN b-roll hold {p['end']-p['start']:.1f}s >3.5s: "
                      f"{p.get('label', p['file'])}")
            seen[p["file"]] = seen.get(p["file"], 0) + 1
        for f, c in seen.items():
            if c > 1:
                print(f"[{self.sid}] WARN b-roll repeated {c}x: {f}")
        # Cross-video repeat guard (owner law 2026-07-17 v3): a clip already used
        # in ANOTHER short reads as "recycled/сыро". Scan sibling configs and warn
        # so each video keeps a distinct visual footprint. Systemic, not per-file.
        mine = {p["file"] for p in plans if p["file"] not in CUT_PLANS}
        for other in sorted((SHORTS / "configs").glob("*.json")):
            if other.stem == self.sid:
                continue
            try:
                ocfg = json.loads(other.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            oused = {p.get("file") for p in ocfg.get("broll_map", [])}
            for f in sorted(mine & oused):
                print(f"[{self.sid}] WARN b-roll reused from short-{other.stem}: {f}")
        out = SHORTS / f"short-{self.sid}.mp4"
        sheet = SHORTS / f"short-{self.sid}-sheet.jpg"
        click, typing, whoosh = self._money_sfx()
        money_at = self._money_times()

        cmd = [FFMPEG, "-y", "-v", "error"]
        parts = []
        for i, p in enumerate(plans):
            dur = p["end"] - p["start"]
            if p["file"] in CUT_PLANS:
                f, inp = self.cut, p["start"]
            else:
                f, inp = PROJECT / p["file"], p.get("inpoint", 0)
                if not f.exists():
                    sys.exit(f"FAIL: broll missing: {f}")
            cmd += ["-ss", f"{inp}", "-t", f"{dur:.3f}", "-i", f]
            if p["file"] == "FACE":
                # Landscape sources (e.g. 1280x720) cannot crop 1080x1080 raw —
                # scale height to 1080 first, then side-crop with face_x.
                parts.append(
                    f"[{i}:v]split=2[b{i}][g{i}];"
                    f"[b{i}]scale=1080:1920:force_original_aspect_ratio=increase,"
                    f"crop=1080:1920,boxblur=24:3,eq=brightness=-0.06[bb{i}];"
                    f"[g{i}]scale=-2:1080,crop=1080:1080:{self.face_x}:0[gg{i}];"
                    f"[bb{i}][gg{i}]overlay=(W-w)/2:320,fps=30,setsar=1,"
                    f"setpts=PTS-STARTPTS[p{i}];")
            else:
                # b-roll file or PASS (ready 9:16 clip): plain fill-crop. The FACE
                # chain above aborts on a 1080x1920 input (crop wider than plane).
                parts.append(
                    f"[{i}:v]scale=1080:1920:force_original_aspect_ratio=increase:"
                    f"flags=lanczos,crop=1080:1920,fps=30,setsar=1,"
                    f"setpts=PTS-STARTPTS[p{i}];")
        n = len(plans)
        two_beds = bool(self.music_switch and self.music2
                        and (PROJECT / "assets" / "music" / self.music2).exists())
        use_sfx = bool(money_at and click.exists() and typing.exists() and whoosh.exists())

        # Input indices after video planes (0..n-1): layer, cut, music1, [music2],
        # [click, typing, whoosh], [switch-whoosh]. Order must match the -i appends.
        LAYER, CUT, MUS1 = n, n + 1, n + 2
        idx = n + 3
        MUS2 = CI = TI = WI = SW = None
        if two_beds:
            MUS2 = idx; idx += 1
        if use_sfx:
            CI, TI, WI = idx, idx + 1, idx + 2; idx += 3
        if two_beds:
            SW = idx; idx += 1

        fc = "".join(parts)
        fc += "".join(f"[p{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[bv];"
        fc += (f"[{LAYER}:v]setpts=PTS-STARTPTS[txt];"
               "[bv][txt]overlay=0:0:eof_action=pass[vout];"
               f"[{CUT}:a]volume=1.0[voice];")
        if two_beds:
            sw, xf = self.music_switch, self.music_switch_xf
            # dream bed 0->switch, crossfades into reality bed which runs to the end
            fc += (f"[{MUS1}:a]atrim=0:{sw + xf:.3f},volume={self.music_vol},"
                   f"afade=t=in:st=0:d=1.0[m1];"
                   f"[{MUS2}:a]atrim=0:{self.total - sw + 0.3:.3f},"
                   f"volume={self.music2_vol}[m2];"
                   f"[m1][m2]acrossfade=d={xf}:c1=tri:c2=tri[mbed];"
                   f"[mbed]afade=t=out:st={self.total - 1.2:.3f}:d=1.2[music];")
        else:
            fc += (f"[{MUS1}:a]volume={self.music_vol},"
                   f"afade=t=out:st={self.total - 1.2:.3f}:d=1.2[music];")
        amix = ["[voice]", "[music]"]
        if use_sfx:
            for k, t in enumerate(money_at):
                ms = int(t * 1000)
                fc += (f"[{CI}:a]atrim=0:0.12,volume=0.55,adelay={ms}|{ms}[c{k}];")
                fc += (f"[{TI}:a]atrim=0:0.9,volume=0.22,adelay={ms}|{ms}[t{k}];")
                fc += (f"[{WI}:a]atrim=0:0.5,volume=0.3,adelay={ms}|{ms}[w{k}];")
                amix += [f"[c{k}]", f"[t{k}]", f"[w{k}]"]
        if two_beds:
            sw_ms = int(self.music_switch * 1000)
            # felt-but-smooth transition impact right on the "biggest lie" reveal
            fc += (f"[{SW}:a]atrim=0:0.6,volume=0.5,adelay={sw_ms}|{sw_ms}[swf];")
            amix += ["[swf]"]
        fc += ("".join(amix) +
               f"amix=inputs={len(amix)}:duration=first:normalize=0[aout]")
        cmd += ["-c:v", "libvpx", "-i", BUILD / f"{self.sid}-layer.webm"]
        cmd += ["-i", self.cut, "-i", self.music]
        if two_beds:
            cmd += ["-i", PROJECT / "assets" / "music" / self.music2]
        if use_sfx:
            cmd += ["-i", click, "-i", typing, "-i", whoosh]
        if two_beds:
            cmd += ["-i", whoosh]
        cmd += ["-filter_complex", fc, "-map", "[vout]", "-map", "[aout]",
                "-t", f"{self.total:.2f}",
                "-c:v", "libx264", "-crf", "18", "-preset", "medium",
                "-c:a", "aac", "-b:a", "192k", "-pix_fmt", "yuv420p", out]
        run(cmd, f"[{self.sid}] composite")
        check_output(out, 800_000)
        # append unified outro (outro_style "none" = clip is finished content)
        if str(self.cfg.get("outro_style") or "youtube_card").strip().lower() == "none":
            final, final_dur = out, self.total
        else:
            final, final_dur = self.append_outro(out), self.total + OUTRO_DUR
        run([FFMPEG, "-y", "-v", "error", "-i", final,
             "-vf", "fps=0.45,scale=216:-1,tile=5x4", "-frames:v", "1", sheet],
            f"[{self.sid}] contact sheet")
        print(f"\n[{self.sid}] READY {final}\n  sheet: {sheet}  "
              f"dur~{final_dur:.1f}s  money_sfx={money_at}")

    def _make_outro_png(self) -> Path:
        """Outro = YouTube card (play button, channel, title, red CTA)."""
        path = BUILD / f"{self.sid}-outro.png"
        thumb = PROJECT / self.cfg.get("outro_thumb", "podcast/episode-thumb.jpg")
        return build_youtube_outro(self.cfg, FONTS, thumb, path)

    def append_outro(self, main_mp4: Path) -> Path:
        """Crossfade (not hard cut) into the outro card, with a soft hop SFX."""
        png = self._make_outro_png()
        outro_vid = BUILD / f"{self.sid}-outro.mp4"
        tmp = BUILD / f"{self.sid}-with-outro.mp4"
        # silent outro video from still
        run([FFMPEG, "-y", "-v", "error",
             "-loop", "1", "-i", png,
             "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
             "-t", f"{OUTRO_DUR + OUTRO_FADE}",
             "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
             "-c:a", "aac", "-b:a", "128k", "-shortest", outro_vid],
            f"[{self.sid}] outro clip")
        offset = self.total - OUTRO_FADE
        use_hop = OUTRO_HOP_SFX.exists()
        fc = (
            "[0:v]format=yuv420p,setsar=1,fps=30[v0];"
            "[1:v]format=yuv420p,setsar=1,fps=30[v1];"
            f"[v0][v1]xfade=transition=fade:duration={OUTRO_FADE}:offset={offset:.3f}[v];"
            "[0:a]aformat=sample_rates=44100:channel_layouts=stereo[a0];"
            "[1:a]aformat=sample_rates=44100:channel_layouts=stereo[a1];"
            f"[a0][a1]acrossfade=d={OUTRO_FADE}:c1=tri:c2=tri[am];"
        )
        cmd = [FFMPEG, "-y", "-v", "error", "-i", main_mp4, "-i", outro_vid]
        if use_hop:
            cmd += ["-i", OUTRO_HOP_SFX]
            hop_ms = int(offset * 1000)
            fc += (f"[2:a]atrim=0:0.7,volume=0.22,adelay={hop_ms}|{hop_ms}[hop];"
                   "[am][hop]amix=inputs=2:duration=first:normalize=0[a]")
        else:
            fc += "[am]anull[a]"
        cmd += ["-filter_complex", fc, "-map", "[v]", "-map", "[a]",
                "-t", f"{self.total + OUTRO_DUR:.2f}",
                "-c:v", "libx264", "-crf", "18", "-preset", "medium",
                "-c:a", "aac", "-b:a", "192k", tmp]
        run(cmd, f"[{self.sid}] crossfade outro")
        shutil.move(str(tmp), str(main_mp4))
        return main_mp4


def main():
    sid = sys.argv[1]
    s = Short(sid)
    if s.cut_is_stale() or "--force-cut" in sys.argv:
        s.build_cut()
    s.gen_words()
    if not ("--skip-text" in sys.argv and (BUILD / f"{sid}-layer.webm").exists()):
        s.render_text()
    s.composite()


if __name__ == "__main__":
    main()
