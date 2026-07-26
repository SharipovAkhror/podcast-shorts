#!/usr/bin/env python3
"""Filler-cut PLANNER: word timings -> build/<id>-cutlist.json (CLIENT-CLIPS-SPEC §5).

Owner's goal: "убрать э-э, б-б, вводные, запинки - оставить донесённую суть".
This module only PLANS. It never calls ffmpeg and never touches media: the cut
itself and the punch-in masking belong to make_short/build_cut, driven by the
cutlist this writes. Timings are then rewritten with scripts/timemap.py.

LAW: Uzbek ASR TEXT is garbage in this project - it is used for TIMINGS ONLY.
The word strings here are used exclusively as *detector evidence* (is this token
a filler?) and are never put on screen. Captions always come from vtt/manual.

INPUT (--words), any of:
  1. scripts/transcribe.py output: {"language","text","words":[{start,end,word}]}
     <- the only input with REAL word ends, i.e. the only valid silence source
  2. a make_short words.json:      {"language","words":[...],"total_seconds",...}
  3. generic: a bare JSON list      [{"start":0.0,"end":0.4,"word":"Salom"}, ...]
  start/end are SECONDS; "word"/"text"/"w" are accepted as the token key.

TRAP (verified on textengine/public/21-words.json: 29 words, largest gap 269ms,
zero gaps over 400ms): a make_short words.json has NO pauses to detect.
vtt_words sets every word's end to the next word's start (vtt_words.py:107), so
the silence detector is structurally blind on that input. plan() emits a loud
WARN for it. Feed transcribe.py output (or ffmpeg silencedetect) for pauses;
words.json is only usable for the filler/stutter detectors.

FOUR DETECTORS (each independently toggleable):
  filler   per-language stop-list, split into two tiers on purpose (spec risk
           row "ASR путает узбекские filler-слова со смысловыми"):
             HARD  non-lexical vocalisations (e, a-a, m-m, ...) -> conf 0.85 -> CUT
             SOFT  real words used as discourse markers (yaʼni, xoʻsh, demak,
                   shu, anaqa / ну, вот, значит, как бы, в общем) -> conf 0.45
                   -> PROPOSED, never auto-cut. Cutting every "shu" would delete
                   meaning, and no ASR can tell marker from content.
           Multi-word markers ("как бы", "в общем") match across up to 3 tokens.
  silence  intra-phrase pause > --silence-ms (default 400). The pause is SHRUNK,
           not removed: --silence-keep-air-ms (120) of the original pause stays
           on EACH side of the splice.
  stutter  exact adjacent repetition (cut the FIRST copy, keep the cleaner
           second one) and hyphen-doubled tokens ("m-m"). A short prefix
           fragment ("mu-" then "mustaqil") is PROPOSED only unless
           --stutter-prefix-cut: "bir"/"biraz" is not a stutter. Hyphen doubling
           is ALWAYS proposed, never auto-cut, and known grammatical uz/ru
           reduplication (REDUPLICATION: "tez-tez" = often) is not even a
           candidate - that doubling is meaning. Non-lexical doubling ("m-m",
           "э-э") is still cut, by the filler detector.
  restart  false start. DEFAULT OFF and ALWAYS emitted as "proposed", never
           "cut" (spec: "детект слабый -> предлагать, а не резать").

GATES (spec §5.3). Every candidate is checked; the first failing gate sets
action="rejected-by-gate" with the gate name, so the owner sees WHAT was skipped
and WHY instead of a silently thinner edit.
  midword    a cut boundary may never land inside a word. A candidate must
             either fully contain a word or not touch it (+-10ms, transcribe.py
             rounds to 10ms).
  protected  no cut may overlap a protected range. Money words auto-protect
             [word.start, word.start + page_schedule.money_hold_ms(token)] -
             the plate needs that much room or index.tsx collapses its hold to
             min-readable and the following caption pages get clipped.
  air        AMBIGUOUS RULE, conservative choice documented here. The spec says
             ">=120ms of air before and after the cut". Air can only be KEPT,
             never created: after removing [c0,c1] the surviving air at the
             splice is (c0 - prev_word.end) + (next_word.start - c1). Default
             --air-mode=combined requires that SUM >= --min-air-ms (120): the
             artefact the gate prevents is a clipped phoneme / two words glued
             with no breath. --air-mode=both demands 120 on EACH side (240ms of
             residual air per splice, i.e. an audibly slower edit) - it is the
             literal reading of the spec, offered as a flag because it rejects
             most fillers that sit tight between two words.
  rate       no more than 1 cut per --rate-ms (800). Measured on the NEW clock,
             because that is what the ear/eye experiences: two cuts 900ms apart
             with 500ms removed between them are 400ms apart in the result.
             Contiguous cuts count as ONE splice. Earliest candidate wins.
  breathing  the silence detector NEVER cuts a pause that (a) is >=
             --block-pause-ms (900) or (b) follows sentence-final punctuation.
             That pause is the breath between semantic blocks and carries the
             premium tone (spec §5.2). Conservative side effect: with garbage
             ASR punctuation the long-pause rule does most of the work.

OUTPUT build/<id>-cutlist.json - every candidate with
start/end/reason/detector/confidence/action/air_ms, plus `cuts_ms` (the
authoritative removal list), the gate settings used, and a summary (seconds
removed, percent, count by reason).

VETO LOOP: the owner flips one candidate's "action" to "keep"/"veto"/"proposed"
(or promotes a proposed one to "cut") and runs `apply`. That re-runs the GATES
over his intent and rewrites cuts_ms - detection does not run again, and a
promotion can still be rejected (promoting a marker can push the next cut inside
the rate gate). Actions are WHITELISTED (ACTION_ALIASES): case is ignored, and an
unknown value is a FAIL - it must never fall through to a cut.

FLOOR: `verify` refuses a plan that removes more than gates.max_removed_pct of
the clip, and always refuses one that leaves nothing. A cutlist the verifier
rejects is written to <name>.rejected.json, never to the path the cut reads.

CLI:
  python scripts/filler_cut.py plan --words <file> --lang uz --id 01
  python scripts/filler_cut.py plan --words w.json --lang ru --id acme-01 \
      --no-stutter --silence-ms 500 --air-mode both --out -
  python scripts/filler_cut.py apply --cutlist build/01-cutlist.json
  python scripts/filler_cut.py --selftest
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

import page_schedule
import timemap

PROJECT = Path(__file__).resolve().parent.parent
BUILD = PROJECT / "build"
FIXTURES = PROJECT / "scripts" / "fixtures"

# Uzbek uses modifier letters (oʻ U+02BB, ʼ U+02BC), owners type ASCII ', phones
# produce U+2019. All of them normalise to ASCII ' for matching.
APOSTROPHES = "ʻʼ‘’‛`´ʹʺ′"
EDGE_PUNCT = ".,!?:;…\"«»()[]{}*–—-"
SENTENCE_END = ".!?…:;"

# Non-lexical vocalisations -> safe to cut. Real words used as discourse markers
# -> proposed only. Adding a word to HARD means "an ASR token that is never
# content"; if in doubt it belongs in SOFT.
FILLERS: dict[str, dict[str, set[str]]] = {
    "uz": {
        "hard": {
            "e", "ee", "eee", "eh", "a", "aa", "aaa", "a-a", "a-a-a",
            "m", "mm", "mmm", "m-m", "m-m-m", "hm", "hmm", "xm", "xmm",
            "uh", "uhh", "um", "ummm", "b-b", "bb", "ie", "ye-ye",
        },
        "soft": {
            "ya'ni", "yani", "xo'sh", "xosh", "demak", "shu", "anaqa",
            "anaqasi", "anaqangi", "mana", "endi",
        },
        "phrases": {"soft": [("shu", "narsa"), ("mana", "shu")]},
    },
    "ru": {
        "hard": {
            "э", "ээ", "эээ", "э-э", "э-э-э", "мм", "ммм", "м-м", "а-а",
            "эм", "ммда", "мда", "ааа",
        },
        "soft": {
            "ну", "вот", "значит", "типа", "короче", "это", "так",
        },
        "phrases": {"soft": [("как", "бы"), ("в", "общем"), ("то", "есть"),
                             ("на", "самом", "деле")]},
    },
}

# Short words that are NOT stutter fragments even though they prefix a longer
# neighbour ("bir" before "biraz", "не" before "нет").
SHORT_REAL_WORDS: dict[str, set[str]] = {
    "uz": {"bu", "va", "biz", "bir", "ham", "men", "sen", "siz", "u", "o'z",
           "ha", "yo", "gap", "ish", "kun", "yil", "pul", "bor", "yo'q", "esa"},
    "ru": {"не", "но", "он", "мы", "вы", "я", "до", "за", "на", "по", "из",
           "то", "их", "уж", "год", "раз", "два", "три"},
}

HYPHEN_DOUBLE_RE = re.compile(r"^([^-]{1,3})-\1$")

# GRAMMATICAL reduplication is normal Uzbek/Russian morphology - an intensifier or a
# distributive ("tez-tez" = often, "bir-bir" = one by one, "sekin-sekin" = slowly
# slowly) - NOT a stutter. Cutting it deletes meaning, and it used to be auto-cut at
# confidence 0.8 (ENGINE-FIXME §7.2/4). Entries are compared AFTER norm_token(), so
# every apostrophe variant of an entry (oʻ / o‘ / o’ / o') matches. Not exhaustive by
# design: whatever slips through is only ever "proposed" now, never an auto-cut.
REDUPLICATION: dict[str, set[str]] = {
    "uz": {
        "tez-tez", "bir-bir", "oz-oz", "ozgina-ozgina", "sekin-sekin",
        "koʻp-koʻp", "katta-katta", "kichik-kichik", "yaxshi-yaxshi",
        "baland-baland", "past-past", "uzun-uzun", "qisqa-qisqa",
        "yangi-yangi", "toʻgʻri-toʻgʻri", "kun-kun", "yil-yil", "bir-birga",
        "qatra-qatra", "yaqin-yaqin", "chuqur-chuqur", "oʻz-oʻz", "ora-ora",
    },
    "ru": {
        "еле-еле", "чуть-чуть", "тихо-тихо", "быстро-быстро", "много-много",
        "давно-давно", "долго-долго", "едва-едва", "крепко-крепко",
        "мало-мало", "белый-белый", "далеко-далеко",
    },
}
_REDUP_NORM: dict[str, set[str]] = {}

# A hand-edited cutlist is the owner's VETO channel (ENGINE-FIXME §7.2/3). Only these
# values are legal; anything else is a FAIL and must NEVER silently become a cut.
# keep/veto = the owner said no, and no gate may reopen that decision.
ACTION_ALIASES: dict[str, str] = {
    "cut": "cut",                              # cut it (gates still run)
    "proposed": "proposed",                    # offered to the owner, not cut
    "keep": "keep",                            # owner veto
    "veto": "veto",                            # owner veto
    "vetoed": "veto",
    "rejected-by-gate": "rejected-by-gate",    # machine verdict -> recomputed
}
ACTIONS_VETO = ("keep", "veto")

DEFAULT_DETECTORS: dict[str, bool] = {
    "filler": True, "silence": True, "stutter": True, "restart": False,
}

DEFAULT_GATES: dict[str, Any] = {
    "min_air_ms": 120,              # spec §5.3
    "air_mode": "combined",         # "combined" | "both"
    "rate_ms": 800,                 # spec §5.3: max 1 cut per 0.8s
    "silence_ms": 400,              # spec §5.2 threshold
    "silence_keep_air_ms": 120,     # air left on EACH side of a pause cut
    "silence_min_cut_ms": 60,       # a shorter splice is not worth a junction
    "block_pause_ms": 900,          # >= this = breath between blocks, keep it
    "respect_punct": True,          # sentence-final punctuation = block break
    "midword_tol_ms": 10,           # transcribe.py rounds timings to 10ms
    "cut_confidence": 0.6,          # below this a candidate is only "proposed"
    "stutter_gap_ms": 400,          # max gap inside an exact repetition
    "stutter_prefix_gap_ms": 300,
    "stutter_prefix_cut": False,
    "restart_pause_ms": 500,
    "auto_money": True,             # protect plates found by page_schedule
    "max_removed_pct": 50.0,        # floor on what SURVIVES (ENGINE-FIXME §7.2/5):
                                    # a plan that deletes the clip is not an edit
}


# --------------------------------------------------------------------------- #
# input
# --------------------------------------------------------------------------- #

def load_json(path: Any) -> Any:
    """Read a JSON file with a `FAIL: ...` line instead of a raw traceback
    (ENGINE-FIXME §7.2/5)."""
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise SystemExit(f"FAIL: file not found: {p}")
    except OSError as e:
        raise SystemExit(f"FAIL: cannot read {p}: {e}")
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise SystemExit(f"FAIL: {p} is not valid JSON: {e}")


INTERVAL_HINT = ("a JSON array of [start_ms, end_ms] pairs of whole non-negative "
                 "milliseconds, e.g. [[950, 1100], [4000, 4450]]")


def check_intervals(raw: Any, where: str = "cuts_ms") -> list[list[int]]:
    """Validate an interval list ONCE, at load -> [[start_ms, end_ms], ...].

    ENGINE-FIXME §7.2/5: junk values reached the TIME-MAP and came back as a raw
    `ValueError: could not convert string to float: 'x'` /
    `OverflowError: cannot convert float infinity to integer` / `TimeMapError`
    traceback. The repo convention is one `FAIL:` line that names the offending
    pair and says what was expected. Missing/empty stays legal (no cuts).
    """
    if raw is None:
        return []
    if not isinstance(raw, (list, tuple)) or isinstance(raw, (str, bytes)):
        raise SystemExit(f"FAIL: {where} is {type(raw).__name__}, not a list - needs "
                         f"{INTERVAL_HINT}")
    out: list[list[int]] = []
    for i, pair in enumerate(raw):
        if not isinstance(pair, (list, tuple)) or isinstance(pair, (str, bytes)):
            raise SystemExit(f"FAIL: {where}[{i}] is {type(pair).__name__} ({pair!r}), "
                             f"not a [start_ms, end_ms] pair - {where} needs {INTERVAL_HINT}")
        if len(pair) != 2:
            raise SystemExit(f"FAIL: {where}[{i}] has {len(pair)} value(s) ({list(pair)!r}), "
                             f"needs exactly 2 - {where} needs {INTERVAL_HINT}")
        vals: list[int] = []
        for side, v in zip(("start", "end"), pair):
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise SystemExit(f"FAIL: {where}[{i}] {side} is {v!r} "
                                 f"({type(v).__name__}), needs a number of milliseconds")
            if isinstance(v, float) and not math.isfinite(v):
                raise SystemExit(f"FAIL: {where}[{i}] {side} is {v!r} - NaN/Infinity is "
                                 f"not a timestamp; give whole milliseconds")
            vals.append(int(round(float(v))))
        a, b = vals
        if a < 0:
            raise SystemExit(f"FAIL: {where}[{i}] starts at {a}ms - time does not go "
                             f"below zero")
        if b <= a:
            raise SystemExit(f"FAIL: {where}[{i}] = [{a}, {b}] is empty or reversed - end "
                             f"must be GREATER than start (milliseconds, not seconds?)")
        out.append([a, b])
    return out


def check_cutlist(cutlist: Any, where: str = "cutlist") -> dict[str, Any]:
    """Shape-check a whole cutlist object at load: containers + both interval
    lists. Returns it unchanged (never rewrites the owner's file)."""
    if not isinstance(cutlist, dict):
        raise SystemExit(f"FAIL: {where} must be a JSON object, got "
                         f"{type(cutlist).__name__}")
    for key in ("summary", "gates"):
        v = cutlist.get(key)
        if v is not None and not isinstance(v, dict):
            raise SystemExit(f"FAIL: {where}.{key} must be an object, got "
                             f"{type(v).__name__}")
    cands = cutlist.get("candidates")
    if cands is not None:
        if not isinstance(cands, list):
            raise SystemExit(f"FAIL: {where}.candidates must be a list, got "
                             f"{type(cands).__name__}")
        for i, c in enumerate(cands):
            if not isinstance(c, dict):
                raise SystemExit(f"FAIL: {where}.candidates[{i}] is "
                                 f"{type(c).__name__} ({c!r}), not an object")
    check_intervals(cutlist.get("cuts_ms"), "cuts_ms")
    check_intervals(cutlist.get("protected_ms"), "protected_ms")
    return cutlist


def norm_action(raw: Any) -> str | None:
    """Canonical action, or None when the value is not whitelisted.

    Case- and whitespace-insensitive: a hand-typed "Proposed" / " CUT " obviously
    means the same thing. An unknown value returns None -> the caller FAILs; it must
    never fall through to a cut (that silently ate the owner's veto).
    """
    if not isinstance(raw, str):
        return None
    return ACTION_ALIASES.get(raw.strip().lower().replace("_", "-"))


def norm_token(raw: str) -> str:
    """lower + unify apostrophes + strip edge punctuation. Internal '-' and "'"
    are KEPT: "a-a" and "xo'sh" are stop-list entries."""
    s = (raw or "").strip()
    for ch in APOSTROPHES:
        s = s.replace(ch, "'")
    return s.strip(EDGE_PUNCT).lower()


def is_reduplication(norm: str, lang: str) -> bool:
    """Is this already-normalised token grammatical X-X reduplication, not a stutter?

    The table is normalised through norm_token() on first use, so an entry typed with
    any apostrophe variant (koʻp / ko‘p / ko'p) matches any variant in the ASR.
    """
    if lang not in _REDUP_NORM:
        _REDUP_NORM[lang] = {norm_token(w) for w in (REDUPLICATION.get(lang) or ())}
    return bool(norm) and norm in _REDUP_NORM[lang]


def ends_sentence(raw: str) -> bool:
    s = (raw or "").rstrip().rstrip("\"»')")
    return bool(s) and s[-1] in SENTENCE_END


def source_shape(src: Any) -> str:
    """"transcribe" | "words.json" | "list" | "dict" - which input format is this.

    words.json is a TRAP for the silence detector (see the module docstring): its
    word ends are stretched to the next word's start, so no pause survives.
    """
    data = src
    if isinstance(src, (str, Path)):
        data = load_json(src)
    if isinstance(data, list):
        return "list"
    if isinstance(data, dict):
        if {"segment_starts_ms", "total_seconds", "style"} & set(data):
            return "words.json"
        if {"language_probability", "text"} & set(data):
            return "transcribe"
        return "dict"
    return "unknown"


def source_total_ms(src: Any) -> int | None:
    """words.json `total_seconds` in ms, or None when the input has no duration.

    ENGINE-FIXME §7.2/5: this was never read, so every words.json plan estimated the
    duration from the last word end and reported the wrong removed-percentage.
    """
    data = src
    if isinstance(src, (str, Path)):
        data = load_json(src)
    if not isinstance(data, dict):
        return None
    raw = data.get("total_seconds")
    if raw is None or isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return None
    ms = timemap.s2ms(raw)
    return ms if ms > 0 else None


def load_words(src: Any) -> list[dict[str, Any]]:
    """Accept a path / dict / list (see module docstring) -> [{start_ms,end_ms,word}]."""
    data = src
    if isinstance(src, (str, Path)):
        data = load_json(src)
    if isinstance(data, dict):
        data = data.get("words")
    if not isinstance(data, list) or not data:
        raise SystemExit("FAIL: no words[] in input (need transcribe.py / words.json shape)")
    out: list[dict[str, Any]] = []
    for i, w in enumerate(data):
        if not isinstance(w, dict):
            raise SystemExit(f"FAIL: words[{i}] is not an object: {w!r}")
        if "start" not in w or "end" not in w:
            raise SystemExit(f"FAIL: words[{i}] needs start/end (seconds): {w!r}")
        tok = w.get("word", w.get("text", w.get("w", "")))
        a, b = timemap.s2ms(w["start"]), timemap.s2ms(w["end"])
        if b < a:
            raise SystemExit(f"FAIL: words[{i}] reversed: {w!r}")
        out.append({"i": i, "start_ms": a, "end_ms": b, "word": str(tok),
                    "norm": norm_token(str(tok))})
    out.sort(key=lambda w: (w["start_ms"], w["end_ms"]))
    return out


# --------------------------------------------------------------------------- #
# detectors
# --------------------------------------------------------------------------- #

def _cand(detector: str, reason: str, a: int, b: int, conf: float, text: str,
          idx: list[int], note: str = "") -> dict[str, Any]:
    c = {
        "detector": detector,
        "reason": reason,
        "start_ms": int(a),
        "end_ms": int(b),
        "start": timemap.ms2s(a),
        "end": timemap.ms2s(b),
        "confidence": round(float(conf), 3),
        "text": text,
        "words": idx,
        "action": "cut",
    }
    if note:
        c["note"] = note
    return c


def detect_filler(words: list[dict[str, Any]], lang: str,
                  gates: dict[str, Any]) -> list[dict[str, Any]]:
    pack = FILLERS.get(lang) or {}
    hard, soft = pack.get("hard") or set(), pack.get("soft") or set()
    phrases = (pack.get("phrases") or {}).get("soft") or []
    out: list[dict[str, Any]] = []
    used: set[int] = set()
    # multi-word markers first (they swallow their tokens)
    for k, wds in enumerate(words):
        for ph in phrases:
            n = len(ph)
            if k + n > len(words):
                continue
            span = words[k:k + n]
            if any(w["i"] in used for w in span):
                continue
            if tuple(w["norm"] for w in span) != ph:
                continue
            if any(span[j + 1]["start_ms"] - span[j]["end_ms"] > 300 for j in range(n - 1)):
                continue
            out.append(_cand("filler", "filler-soft-phrase", span[0]["start_ms"],
                             span[-1]["end_ms"], 0.45, " ".join(w["word"] for w in span),
                             [w["i"] for w in span],
                             "discourse marker phrase - owner decides"))
            used.update(w["i"] for w in span)
    for w in words:
        if w["i"] in used or not w["norm"]:
            continue
        if w["norm"] in hard:
            out.append(_cand("filler", "filler-hard", w["start_ms"], w["end_ms"],
                             0.85, w["word"], [w["i"]], "non-lexical vocalisation"))
        elif w["norm"] in soft:
            out.append(_cand("filler", "filler-soft", w["start_ms"], w["end_ms"],
                             0.45, w["word"], [w["i"]],
                             "real word used as a discourse marker - owner decides"))
    return out


def detect_silence(words: list[dict[str, Any]], lang: str,
                   gates: dict[str, Any]) -> list[dict[str, Any]]:
    thr = gates["silence_ms"]
    keep = gates["silence_keep_air_ms"]
    out: list[dict[str, Any]] = []
    for k in range(len(words) - 1):
        cur, nxt = words[k], words[k + 1]
        gap = nxt["start_ms"] - cur["end_ms"]
        if gap <= thr:
            continue
        if gap >= gates["block_pause_ms"]:
            continue  # breath between semantic blocks - keep it (spec §5.2)
        if gates["respect_punct"] and ends_sentence(cur["word"]):
            continue  # sentence boundary breath
        a, b = cur["end_ms"] + keep, nxt["start_ms"] - keep
        if b - a < gates["silence_min_cut_ms"]:
            continue
        conf = min(0.95, 0.6 + (gap - thr) / 2000.0)
        out.append(_cand("silence", "silence-pause", a, b, conf,
                         f"pause {gap}ms -> {gap - (b - a)}ms",
                         [cur["i"], nxt["i"]],
                         f"keeps {keep}ms air on each side"))
    return out


def detect_stutter(words: list[dict[str, Any]], lang: str,
                   gates: dict[str, Any]) -> list[dict[str, Any]]:
    short_real = SHORT_REAL_WORDS.get(lang) or set()
    out: list[dict[str, Any]] = []
    for w in words:
        # "6-7" / "50-50" are money PLATES, not doubled syllables. Skipping them
        # here (not relying on the protected gate) keeps --no-auto-money safe.
        if (w["norm"] and HYPHEN_DOUBLE_RE.match(w["norm"])
                and not page_schedule.is_money_text(w["norm"])):
            # ENGINE-FIXME §7.2/4: grammatical uz/ru reduplication ("tez-tez" = often)
            # is meaning, not a stutter - and no detector can tell the rest apart from
            # a real doubled syllable, so what survives is PROPOSED, never auto-cut.
            # Non-lexical doubling ("m-m", "a-a", "э-э") is still cut, by the FILLER
            # detector at confidence 0.85, which wins the overlap resolution here.
            if is_reduplication(w["norm"], lang):
                continue
            c = _cand("stutter", "stutter-hyphen", w["start_ms"], w["end_ms"],
                      0.4, w["word"], [w["i"]],
                      "doubled syllable token - may be grammatical reduplication, "
                      "owner decides")
            c["action"] = "proposed"
            out.append(c)
    for k in range(len(words) - 1):
        cur, nxt = words[k], words[k + 1]
        if not cur["norm"] or not nxt["norm"]:
            continue
        if page_schedule.is_money_text(cur["norm"]) or page_schedule.is_money_text(nxt["norm"]):
            continue  # a repeated number is a plate the engine renders, not a stutter
        gap = nxt["start_ms"] - cur["end_ms"]
        if cur["norm"] == nxt["norm"] and gap <= gates["stutter_gap_ms"]:
            # ENGINE-FIXME §7.2/4 (second half): ASR writes grammatical reduplication
            # with a SPACE far more often than with a hyphen ("tez tez", "чуть чуть"),
            # so the table has to be consulted on the joined form too - otherwise the
            # hyphen branch protects meaning and this branch deletes it.
            if is_reduplication(f"{cur['norm']}-{nxt['norm']}", lang):
                c = _cand("stutter", "stutter-repeat", cur["start_ms"], cur["end_ms"],
                          0.4, cur["word"], [cur["i"]],
                          f"repeated as {nxt['word']!r} {gap}ms later - but this pair is "
                          "grammatical reduplication, owner decides")
                c["action"] = "proposed"
                out.append(c)
                continue
            # cut the FIRST copy: the second attempt is usually the clean one
            out.append(_cand("stutter", "stutter-repeat", cur["start_ms"], cur["end_ms"],
                             0.7, cur["word"], [cur["i"]],
                             f"repeated as {nxt['word']!r} {gap}ms later"))
            continue
        if (len(cur["norm"]) <= 3 and gap <= gates["stutter_prefix_gap_ms"]
                and nxt["norm"].startswith(cur["norm"]) and len(nxt["norm"]) > len(cur["norm"])
                and cur["norm"] not in short_real):
            conf = 0.65 if gates["stutter_prefix_cut"] else 0.4
            out.append(_cand("stutter", "stutter-prefix", cur["start_ms"], cur["end_ms"],
                             conf, cur["word"], [cur["i"]],
                             f"fragment of {nxt['word']!r} - weak signal"))
    return out


def detect_restart(words: list[dict[str, Any]], lang: str,
                   gates: dict[str, Any]) -> list[dict[str, Any]]:
    """False start: the phrase after a pause reopens with a word already said
    just before it. ALWAYS proposed - never cut (spec §5.2)."""
    out: list[dict[str, Any]] = []
    for k in range(len(words) - 1):
        cur, nxt = words[k], words[k + 1]
        if nxt["start_ms"] - cur["end_ms"] < gates["restart_pause_ms"]:
            continue
        after = nxt["norm"]
        if len(after) < 3:
            continue
        for j in range(max(0, k - 4), k + 1):
            if words[j]["norm"] != after:
                continue
            if words[j]["start_ms"] >= cur["end_ms"]:
                break
            c = _cand("restart", "restart-repeat-opening", words[j]["start_ms"],
                      cur["end_ms"], 0.3,
                      " ".join(w["word"] for w in words[j:k + 1]),
                      [w["i"] for w in words[j:k + 1]],
                      f"abandoned attempt, restarted with {nxt['word']!r}")
            c["action"] = "proposed"
            out.append(c)
            break
    return out


DETECTORS = {
    "filler": detect_filler,
    "silence": detect_silence,
    "stutter": detect_stutter,
    "restart": detect_restart,
}


# --------------------------------------------------------------------------- #
# protected ranges
# --------------------------------------------------------------------------- #

def protected_ranges(words: list[dict[str, Any]], *, money_tokens: list[str] | None = None,
                     auto_money: bool = True, extra_ms: list[list[int]] | None = None,
                     money_map: dict | None = None) -> list[tuple[int, int]]:
    """Money plates + caller ranges, merged. A plate owns
    [word.start, word.start + money_hold_ms(token)] (page_schedule mirror of
    index.tsx): cutting into that window collapses the plate's hold."""
    money = {norm_token(t) for t in (money_tokens or [])}
    spans: list[list[int]] = [list(x) for x in (extra_ms or [])]
    for w in words:
        tok = w["norm"]
        if not tok:
            continue
        if tok in money or (auto_money and page_schedule.is_money_text(tok)):
            hold = page_schedule.money_hold_ms(tok, money_map)
            spans.append([w["start_ms"], max(w["end_ms"], w["start_ms"] + hold)])
    return timemap.normalize_intervals(spans)


# --------------------------------------------------------------------------- #
# gates
# --------------------------------------------------------------------------- #

def gate_midword(c: dict[str, Any], words: list[dict[str, Any]], tol_ms: int) -> str | None:
    """A cut must fully contain a word or not touch it at all."""
    a, b = c["start_ms"], c["end_ms"]
    for w in words:
        ov = min(b, w["end_ms"]) - max(a, w["start_ms"])
        if ov <= tol_ms:
            continue
        if a <= w["start_ms"] + tol_ms and b >= w["end_ms"] - tol_ms:
            continue
        return "midword"
    return None


def gate_protected(c: dict[str, Any], protected: list[tuple[int, int]]) -> str | None:
    a, b = c["start_ms"], c["end_ms"]
    for pa, pb in protected:
        if b > pa and a < pb:
            return "protected"
    return None


AIR_EDGE = 10 ** 9  # no neighbouring speech on that side: a trim, not a junction


def air_around(c: dict[str, Any], words: list[dict[str, Any]]) -> tuple[int, int]:
    """(left_air, right_air) in ms that SURVIVE at the splice.

    With no word before (or after) the candidate, that side is the EDGE of the
    material: removing it is a trim, no two pieces of speech get joined, so there
    is nothing to clip and the side is reported as AIR_EDGE (unconstrained).
    """
    a, b = c["start_ms"], c["end_ms"]
    prev_end = None
    next_start = None
    for w in words:
        if w["end_ms"] <= a:
            prev_end = w["end_ms"] if prev_end is None else max(prev_end, w["end_ms"])
        if w["start_ms"] >= b and next_start is None:
            next_start = w["start_ms"]
    left = AIR_EDGE if prev_end is None else max(0, a - prev_end)
    right = AIR_EDGE if next_start is None else max(0, next_start - b)
    return left, right


def gate_air(c: dict[str, Any], words: list[dict[str, Any]],
             gates: dict[str, Any]) -> str | None:
    need = gates["min_air_ms"]
    left, right = air_around(c, words)
    # -1 in the cutlist = material edge, this side is not constrained
    c["air_ms"] = [-1 if left >= AIR_EDGE else left, -1 if right >= AIR_EDGE else right]
    if gates["air_mode"] == "both":
        return None if (left >= need and right >= need) else "air"
    return None if (left + right) >= need else "air"


def apply_gates(cands: list[dict[str, Any]], words: list[dict[str, Any]],
                protected: list[tuple[int, int]], gates: dict[str, Any],
                respect_action: bool = False) -> list[dict[str, Any]]:
    """Assign the final action to every candidate, in place, and return the list
    sorted by start. Order: overlap -> midword -> protected -> air -> rate.
    midword/protected/air are checked for PROPOSED candidates too (the owner must
    not be offered an illegal cut); the rate gate only binds real cuts.

    respect_action=True (the `apply` command): an existing "cut"/"proposed" is the
    OWNER'S INTENT and is kept, while "rejected-by-gate" is a machine verdict and
    is recomputed from confidence - so lowering a gate in the file re-opens those
    candidates, and every gate still runs on a promoted one.

    Every action is whitelisted through norm_action() (ENGINE-FIXME §7.2/3): an
    unknown value is a FAIL, never a cut. "keep"/"veto" is the owner's final word -
    it is never recomputed and no gate may relabel it.
    """
    for c in cands:
        c.pop("gate", None)
        c.pop("splice_new_ms", None)
        act = norm_action(c.get("action"))
        if act is None:
            raise SystemExit(
                f"FAIL: candidate {c.get('reason')!r} @{c.get('start_ms')}ms has an "
                f"unknown action {c.get('action')!r} - allowed: "
                + ", ".join(sorted(ACTION_ALIASES))
                + " (keep/veto = never cut). Refusing to guess: guessing 'cut' here "
                  "would delete material the owner vetoed.")
        c["action"] = act
        if act in ACTIONS_VETO:
            pass          # owner veto: NEVER recomputed into a cut, in either mode
        elif respect_action and act in ("cut", "proposed"):
            pass          # owner's intent for this candidate
        elif act != "proposed":
            c["action"] = "cut" if c["confidence"] >= gates["cut_confidence"] else "proposed"
        # recorded for EVERY candidate, not just the ones that reach the air gate:
        # the owner reviewing a rejection needs to see how much air was available
        left, right = air_around(c, words)
        c["air_ms"] = [-1 if left >= AIR_EDGE else left, -1 if right >= AIR_EDGE else right]

    # overlap: keep the most confident candidate for the same material
    order = sorted(cands, key=lambda c: (-c["confidence"], c["start_ms"], c["end_ms"]))
    taken: list[dict[str, Any]] = []
    for c in order:
        if c["action"] in ACTIONS_VETO:
            continue      # vetoed material is not being removed: it cannot clash
        clash = next((t for t in taken
                      if c["end_ms"] > t["start_ms"] and c["start_ms"] < t["end_ms"]), None)
        if clash is not None:
            c["action"] = "rejected-by-gate"
            c["gate"] = "overlap"
            c["note"] = (c.get("note", "") + f" | overlaps {clash['reason']}").strip(" |")
        else:
            taken.append(c)

    cands.sort(key=lambda c: (c["start_ms"], c["end_ms"]))
    for c in cands:
        # a veto is final: relabelling it "rejected-by-gate" would make the NEXT
        # apply recompute it from confidence, i.e. resurrect the cut the owner killed
        if c["action"] == "rejected-by-gate" or c["action"] in ACTIONS_VETO:
            continue
        bad = (gate_midword(c, words, gates["midword_tol_ms"])
               or gate_protected(c, protected)
               or gate_air(c, words, gates))
        if bad:
            c["action"] = "rejected-by-gate"
            c["gate"] = bad

    # rate gate on the NEW clock, greedy in time order
    removed = 0
    last_splice_new: int | None = None
    last_end: int | None = None
    for c in cands:
        if c["action"] != "cut":
            continue
        contiguous = last_end is not None and c["start_ms"] <= last_end
        splice_new = c["start_ms"] - removed
        if not contiguous and last_splice_new is not None \
                and splice_new - last_splice_new < gates["rate_ms"]:
            c["action"] = "rejected-by-gate"
            c["gate"] = "rate"
            c["note"] = (c.get("note", "")
                         + f" | {splice_new - last_splice_new}ms after the previous splice "
                           f"(< {gates['rate_ms']}ms)").strip(" |")
            continue
        c["splice_new_ms"] = splice_new
        removed += c["end_ms"] - c["start_ms"]
        if not contiguous:
            last_splice_new = splice_new
        last_end = max(last_end or 0, c["end_ms"])
    return cands


# --------------------------------------------------------------------------- #
# plan
# --------------------------------------------------------------------------- #

def plan(words_src: Any, *, lang: str = "uz", sid: str = "clip",
         detectors: dict[str, bool] | None = None, gates: dict[str, Any] | None = None,
         money_tokens: list[str] | None = None, protected_ms: list[list[int]] | None = None,
         duration_ms: int | None = None, words_source: str = "(inline)") -> dict[str, Any]:
    """Detect -> gate -> cutlist dict. Pure: no ffmpeg, no file writes."""
    det = {**DEFAULT_DETECTORS, **(detectors or {})}
    gts = {**DEFAULT_GATES, **(gates or {})}
    if gts["air_mode"] not in ("combined", "both"):
        raise SystemExit(f"FAIL: air_mode must be combined|both, got {gts['air_mode']!r}")
    if lang not in FILLERS:
        raise SystemExit(f"FAIL: no filler pack for lang {lang!r} (have: "
                         + ", ".join(sorted(FILLERS)) + ")")
    words = load_words(words_src)
    warnings: list[str] = []
    last_end = int(words[-1]["end_ms"])
    # ENGINE-FIXME §7.2/5: --duration-ms wins, then the payload's own total_seconds,
    # and only then the last word end (an ESTIMATE that skews removed_pct).
    src_total = None if duration_ms is not None else source_total_ms(words_src)
    if src_total is not None and src_total < last_end:
        warnings.append(
            f"WARN total_seconds says {src_total}ms but the last word ends at {last_end}ms "
            f"- ignoring total_seconds and estimating from the words")
        src_total = None
    if duration_ms is not None:
        dur, est = int(duration_ms), False
    elif src_total is not None:
        dur, est = int(src_total), False
    else:
        dur, est = last_end, True

    shape = source_shape(words_src)
    gaps = [words[k + 1]["start_ms"] - words[k]["end_ms"] for k in range(len(words) - 1)]
    if det["silence"] and shape == "words.json":
        warnings.append(
            "WARN input is a make_short words.json: vtt_words stretches every word end to "
            "the next word start (vtt_words.py:107), so intra-phrase pauses are ALREADY "
            "erased and the silence detector is blind here. Use scripts/transcribe.py "
            "output (real ASR word ends) or ffmpeg silencedetect for pauses.")
    if det["silence"] and gaps and max(gaps) < gts["silence_ms"]:
        warnings.append(
            f"WARN largest word gap is {max(gaps)}ms, below the {gts['silence_ms']}ms "
            f"silence threshold - the silence detector had nothing to work with")
    if est:
        warnings.append(
            "WARN source duration estimated from the last word end - pass duration_ms "
            "for exact percentages (no ffprobe in this ffmpeg build, GOTCHAS X3)")

    protected = protected_ranges(words, money_tokens=money_tokens,
                                 auto_money=gts["auto_money"], extra_ms=protected_ms)
    cands: list[dict[str, Any]] = []
    for name, enabled in det.items():
        if enabled:
            cands.extend(DETECTORS[name](words, lang, gts))
    apply_gates(cands, words, protected, gts)
    cuts, summary = _cuts_and_summary(cands, dur, est)
    return {
        "_comment": "filler-cut plan (CLIENT-CLIPS-SPEC §5). To veto one cut set its "
                    "\"action\" to \"keep\" or \"veto\" (or to \"proposed\"; promote a "
                    "proposed one with \"cut\") and run: filler_cut.py apply --cutlist "
                    "<this file>. Legal actions: cut, proposed, keep, veto, "
                    "rejected-by-gate - case does not matter and ANY other value is a "
                    "FAIL, never a silent cut. keep/veto is final: no gate reopens it. "
                    "apply re-runs the GATES and rewrites cuts_ms without re-running "
                    "detection. cuts_ms is what the cut and the TIME-MAP consume.",
        "id": sid,
        "lang": lang,
        "words_source": words_source,
        "words_shape": shape,
        "words_count": len(words),
        "warnings": warnings,
        "detectors": det,
        "gates": gts,
        "protected_ms": [list(p) for p in protected],
        "candidates": cands,
        "cuts_ms": [list(c) for c in cuts],
        "summary": summary,
    }


def _cuts_and_summary(cands: list[dict[str, Any]], dur: int,
                      est: bool) -> tuple[list[tuple[int, int]], dict[str, Any]]:
    cuts = timemap.normalize_intervals(
        [(c["start_ms"], c["end_ms"]) for c in cands if c["action"] == "cut"])
    removed = sum(b - a for a, b in cuts)
    by_reason: dict[str, int] = {}
    gate_hits: dict[str, int] = {}
    for c in cands:
        if c["action"] == "cut":
            by_reason[c["reason"]] = by_reason.get(c["reason"], 0) + 1
        elif c["action"] == "rejected-by-gate":
            gate_hits[c["gate"]] = gate_hits.get(c["gate"], 0) + 1
    return cuts, {
        "source_duration_ms": dur,
        "source_duration_estimated": est,
        "removed_ms": removed,
        "removed_pct": round(100.0 * removed / dur, 2) if dur else 0.0,
        "new_duration_ms": dur - removed,
        "cut_count": len(cuts),
        "by_reason": by_reason,
        "proposed_count": sum(1 for c in cands if c["action"] == "proposed"),
        "vetoed_count": sum(1 for c in cands if c["action"] in ACTIONS_VETO),
        "rejected_count": sum(1 for c in cands if c["action"] == "rejected-by-gate"),
        "rejected_by_gate": gate_hits,
    }


def replan(cutlist: dict[str, Any], words_src: Any = None) -> dict[str, Any]:
    """Re-derive cuts_ms + summary from an owner-edited cutlist (the veto loop).

    Candidate "action" values in the file are the owner's intent; gates are all
    re-run on top of them, so a promoted candidate can still be rejected (e.g.
    promoting a marker can push the next cut inside the rate gate).
    NOTE mutates cutlist["candidates"] in place (deep-copy first if that matters).
    """
    check_cutlist(cutlist)          # junk shape -> FAIL:, never a traceback (§7.2/5)
    src = words_src if words_src is not None else cutlist.get("words_source")
    if not src:
        raise SystemExit("FAIL: cutlist has no words_source - pass --words")
    words = load_words(src)
    gts = {**DEFAULT_GATES, **(cutlist.get("gates") or {})}
    protected = timemap.normalize_intervals(cutlist.get("protected_ms") or [])
    cands = cutlist.get("candidates") or []
    apply_gates(cands, words, protected, gts, respect_action=True)
    summary = cutlist.get("summary") or {}
    dur = summary.get("source_duration_ms") or words[-1]["end_ms"]
    cuts, new_summary = _cuts_and_summary(cands, dur,
                                          bool(summary.get("source_duration_estimated")))
    out = dict(cutlist)
    out["candidates"] = cands
    out["cuts_ms"] = [list(c) for c in cuts]
    out["summary"] = new_summary
    return out


def summary_line(cutlist: dict[str, Any]) -> str:
    s = cutlist["summary"]
    reasons = " ".join(f"{k}={v}" for k, v in sorted(s["by_reason"].items())) or "none"
    gates = " ".join(f"{k}={v}" for k, v in sorted(s["rejected_by_gate"].items())) or "none"
    est = " (est)" if s["source_duration_estimated"] else ""
    veto = f" vetoed={s['vetoed_count']}" if s.get("vetoed_count") else ""
    return (f"[{cutlist['id']}] cutlist: removed {s['removed_ms'] / 1000:.2f}s / "
            f"{s['removed_pct']:.1f}% of {s['source_duration_ms'] / 1000:.2f}s{est} | "
            f"{s['cut_count']} cuts ({reasons}) | proposed={s['proposed_count']}{veto} "
            f"rejected={s['rejected_count']} ({gates}) -> "
            f"new {s['new_duration_ms'] / 1000:.2f}s")


def verify_cutlist(words_src: Any, cutlist: dict[str, Any]) -> list[str]:
    """Cross-check a cutlist against the words it was planned from, through the
    real TimeMap. Empty list = clean. This is the tripwire for the whole pass."""
    check_cutlist(cutlist)          # before the TIME-MAP sees it (§7.2/5)
    words = load_words(words_src)
    tm = timemap.TimeMap.from_cutlist(cutlist)
    problems: list[str] = []
    # tolerate a hand-edited cutlist that dropped the bookkeeping blocks
    summary = cutlist.get("summary") or {}
    gates = cutlist.get("gates") or {}
    dur = summary.get("source_duration_ms") or words[-1]["end_ms"]
    tol = gates.get("midword_tol_ms", DEFAULT_GATES["midword_tol_ms"])
    removed_claim = summary.get("removed_ms")
    if removed_claim is None:
        removed_claim = tm.removed_total_ms

    # A word must be either fully removed or fully kept. classify_ms() cannot be
    # used for this: removed spans are half-open, so for a word cut exactly at
    # its own boundaries end==b classifies as "kept". Measure the overlap.
    fully_removed: set[int] = set()
    for i, w in enumerate(words):
        ws, we = w["start_ms"], w["end_ms"]
        ov = sum(max(0, min(we, rb) - max(ws, ra)) for ra, rb in tm.removed)
        if ws < we and tol < ov < (we - ws) - tol:
            problems.append(f"word {w['word']!r} @{ws}..{we}ms is PARTIALLY cut "
                            f"({ov}ms of {we - ws}ms removed)")
        elif ov >= we - ws and (ws < we or tm.classify_ms(ws)[0] == "removed"):
            fully_removed.add(i)
    payload = {"words": [{"start": timemap.ms2s(w["start_ms"]),
                          "end": timemap.ms2s(w["end_ms"]), "word": w["word"]} for w in words],
               "total_seconds": timemap.ms2s(dur)}
    new, rep = timemap.remap_words_payload(payload, tm)
    # ENGINE-FIXME §7.2/1: only a repair the MAP forced means "a cut clipped into
    # speech". Words that were already shorter than timemap.MIN_WORD_MS in the SOURCE
    # are reported separately by the remapper and are NOT this cutlist's fault.
    if rep["repaired"]:
        problems.append(f"{rep['repaired']} word(s) needed monotonic repair - a cut clipped "
                        f"into speech")
    if rep["overlap_in_source"]:
        problems.append(
            f"{len(rep['overlap_in_source'])} adjacent word pair(s) already OVERLAP in the "
            f"SOURCE transcript (not this cutlist's fault, but the timings are unusable): "
            + ", ".join(f"{s['word']!r}" for s in rep["overlap_in_source"][:5]))
    # ENGINE-FIXME §7.2/2: dropped words were never inspected. A word may only
    # disappear from the remap because a cut swallowed it whole - anything else (a
    # zero-length word the remapper used to eat, an off-by-one in cuts_ms) is a bug.
    dropped_idx = {d["index"] for d in rep["dropped"] if d.get("field") == "words"}
    for i in sorted(dropped_idx - fully_removed):
        w = words[i]
        problems.append(f"word {w['word']!r} @{w['start_ms']}..{w['end_ms']}ms was DROPPED by "
                        f"the remap but is NOT fully inside a cut")
    for i in sorted(fully_removed - dropped_idx):
        w = words[i]
        problems.append(f"word {w['word']!r} @{w['start_ms']}..{w['end_ms']}ms is fully inside a "
                        f"cut but SURVIVED the remap")
    nw = new["words"]
    src_overlap = {s["index"] for s in rep["overlap_in_source"]}
    for k in range(1, len(nw)):
        if k in src_overlap:
            continue      # already reported above as a SOURCE problem, once is enough
        if nw[k]["start"] < nw[k - 1]["end"]:
            problems.append(f"non-monotonic after remap at {nw[k]}")
    if removed_claim != tm.removed_total_ms:
        problems.append(f"summary removed_ms {removed_claim} != sum(cuts_ms) "
                        f"{tm.removed_total_ms}")
    if rep["new_total_ms"] != dur - removed_claim:
        problems.append(f"duration accounting: {rep['new_total_ms']} != {dur} - {removed_claim}")
    if summary.get("new_duration_ms", dur - removed_claim) != dur - removed_claim:
        problems.append("summary new_duration_ms does not match removed_ms")
    for pa, pb in (tuple(p) for p in cutlist.get("protected_ms") or []):
        for ca, cb in (tuple(c) for c in cutlist.get("cuts_ms") or []):
            if cb > pa and ca < pb:
                problems.append(f"cut [{ca},{cb}] overlaps protected [{pa},{pb}]")
    splices = tm.splice_points_new_ms()
    rate = gates.get("rate_ms", DEFAULT_GATES["rate_ms"])
    for a, b in zip(splices, splices[1:]):
        if b - a < rate:
            problems.append(f"splices {a}ms and {b}ms are {b - a}ms apart (< {rate}ms)")
    # ENGINE-FIXME §7.2/5: there was no floor on how much a plan may delete, so a
    # runaway detector could hand back a cutlist that removes the whole clip.
    max_pct = float(gates.get("max_removed_pct", DEFAULT_GATES["max_removed_pct"]))
    if dur > 0:
        pct = 100.0 * tm.removed_total_ms / dur
        if tm.removed_total_ms >= dur:
            problems.append(f"the plan removes {pct:.1f}% of the {dur}ms clip - nothing would "
                            f"survive; this is not an edit")
        elif pct > max_pct:
            problems.append(f"the plan removes {pct:.1f}% of the clip (> max_removed_pct "
                            f"{max_pct}%) - raise the gate deliberately if that is intended")
    return problems


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def _parse_protected(raw: str | None) -> list[list[int]]:
    out: list[list[int]] = []
    for chunk in (raw or "").split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if ":" not in chunk:
            raise SystemExit(f"FAIL: --protected wants a:b in seconds, got {chunk!r}")
        a, b = chunk.split(":", 1)
        out.append([timemap.s2ms(float(a)), timemap.s2ms(float(b))])
    return out


def cmd_plan(args: argparse.Namespace) -> int:
    gates = dict(DEFAULT_GATES)
    gates.update({
        "silence_ms": args.silence_ms,
        "min_air_ms": args.min_air_ms,
        "air_mode": args.air_mode,
        "rate_ms": args.rate_ms,
        "block_pause_ms": args.block_pause_ms,
        "cut_confidence": args.cut_confidence,
        "max_removed_pct": args.max_removed_pct,
        "stutter_prefix_cut": args.stutter_prefix_cut,
        "auto_money": not args.no_auto_money,
    })
    detectors = {
        "filler": not args.no_filler,
        "silence": not args.no_silence,
        "stutter": not args.no_stutter,
        "restart": args.restart,
    }
    cutlist = plan(
        args.words, lang=args.lang, sid=args.id, detectors=detectors, gates=gates,
        money_tokens=[t for t in (args.money or "").split(",") if t.strip()],
        protected_ms=_parse_protected(args.protected),
        duration_ms=None if args.duration_ms is None else args.duration_ms,
        words_source=str(args.words),
    )
    problems = verify_cutlist(args.words, cutlist)
    text = json.dumps(cutlist, ensure_ascii=False, indent=2)
    if args.out == "-":
        print(text)
    print(summary_line(cutlist))
    for w in cutlist["warnings"]:
        print("  " + w)
    for p in problems:
        print(f"  FAIL verify: {p}")
    # ENGINE-FIXME §7.2/5: the cutlist used to be written BEFORE the problems were
    # printed and even on exit 1. A cutlist our own verifier rejects must never sit
    # at the path the cut/TIME-MAP reads, so it goes to *.rejected.json instead.
    if args.out != "-":
        out = Path(args.out) if args.out else (BUILD / f"{args.id}-cutlist.json")
        if problems:
            out = out.with_suffix(".rejected.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"wrote {out}" + (" (REJECTED - do NOT feed this to the cut; fix the "
                                "problems above)" if problems else ""))
    return 1 if problems else 0


def cmd_apply(args: argparse.Namespace) -> int:
    path = Path(args.cutlist)
    # ONE shape check, right at load: everything downstream (gates, TIME-MAP,
    # verifier) may then assume ints (ENGINE-FIXME §7.2/5).
    cutlist = check_cutlist(load_json(path), where=str(path))
    words_src = args.words or cutlist.get("words_source")
    if not words_src or not Path(words_src).exists():
        raise SystemExit(f"FAIL: words file not found ({words_src!r}) - pass --words")
    new = replan(cutlist, words_src)
    out = Path(args.out) if args.out else path
    text = json.dumps(new, ensure_ascii=False, indent=2)
    if args.out == "-":
        print(text)
    print(summary_line(new))
    problems = verify_cutlist(words_src, new)
    for p in problems:
        print(f"  FAIL verify: {p}")
    # never overwrite the owner's edited cutlist (the default --out IS `path`) with a
    # plan our own verifier rejects - park it beside the original instead
    if args.out != "-":
        if problems:
            out = out.with_suffix(".rejected.json")
        out.write_text(text, encoding="utf-8")
        print(f"wrote {out}" + (" (REJECTED - the original cutlist was left "
                                "untouched)" if problems else ""))
    return 1 if problems else 0


def _build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="filler_cut.py",
        description="Plan a filler-cut (CLIENT-CLIPS-SPEC §5). Planning only - no ffmpeg.")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("plan", help="detect + gate -> build/<id>-cutlist.json")
    p.add_argument("--words", required=True, help="transcribe.py json / words.json / [ ... ]")
    p.add_argument("--lang", default="uz", choices=sorted(FILLERS))
    p.add_argument("--id", required=True, help="short id (output build/<id>-cutlist.json)")
    p.add_argument("--out", default=None, help="output path, or - for stdout")
    p.add_argument("--no-filler", action="store_true")
    p.add_argument("--no-silence", action="store_true")
    p.add_argument("--no-stutter", action="store_true")
    p.add_argument("--restart", action="store_true", help="enable the weak false-start detector")
    p.add_argument("--stutter-prefix-cut", action="store_true",
                   help="promote prefix-fragment stutters from proposed to cut")
    p.add_argument("--silence-ms", type=int, default=DEFAULT_GATES["silence_ms"])
    p.add_argument("--min-air-ms", type=int, default=DEFAULT_GATES["min_air_ms"])
    p.add_argument("--air-mode", default=DEFAULT_GATES["air_mode"], choices=("combined", "both"))
    p.add_argument("--rate-ms", type=int, default=DEFAULT_GATES["rate_ms"])
    p.add_argument("--block-pause-ms", type=int, default=DEFAULT_GATES["block_pause_ms"])
    p.add_argument("--cut-confidence", type=float, default=DEFAULT_GATES["cut_confidence"])
    p.add_argument("--max-removed-pct", type=float, default=DEFAULT_GATES["max_removed_pct"],
                   help="verify FAILs above this share of the clip (100%% removal never passes)")
    p.add_argument("--no-auto-money", action="store_true",
                   help="do not auto-protect tokens that look like money plates")
    p.add_argument("--money", default="", help="comma list of plate tokens to protect")
    p.add_argument("--protected", default="", help="extra protected ranges, seconds: 5.0:6.8,9:9.5")
    p.add_argument("--duration-ms", type=int, default=None,
                   help="real media duration (no ffprobe in this build - GOTCHAS X3)")
    p.set_defaults(func=cmd_plan)

    a = sub.add_parser("apply", help="re-run the gates over an owner-edited cutlist")
    a.add_argument("--cutlist", required=True, help="build/<id>-cutlist.json to re-apply")
    a.add_argument("--words", default=None, help="override the recorded words_source")
    a.add_argument("--out", default=None, help="output path (default: in place), or - for stdout")
    a.set_defaults(func=cmd_apply)
    return ap


# --------------------------------------------------------------------------- #
# selftest
# --------------------------------------------------------------------------- #

_T_PASS = 0
_T_FAIL = 0


def _check(name: str, cond: bool, detail: str = "") -> None:
    global _T_PASS, _T_FAIL
    if cond:
        _T_PASS += 1
        print(f"  PASS  {name}" + (f"  ({detail})" if detail else ""))
    else:
        _T_FAIL += 1
        print(f"  FAIL  {name}: {detail}")


def _w(a: float, b: float, word: str) -> dict[str, float | str]:
    return {"start": a, "end": b, "word": word}


def _find(cl: dict[str, Any], reason: str, start_ms: int | None = None) -> dict[str, Any] | None:
    for c in cl["candidates"]:
        if c["reason"] == reason and (start_ms is None or c["start_ms"] == start_ms):
            return c
    return None


def selftest() -> int:
    global _T_PASS, _T_FAIL
    print("=== filler_cut --selftest ===")

    # 0. token normalisation across every Uzbek apostrophe variant
    variants = ["xoʻsh", "xo'sh", "xo’sh", "Xoʻsh.", "  XO`SH,  "]
    _check("apostrophe_variants_normalise",
           {norm_token(v) for v in variants} == {"xo'sh"},
           str(sorted({norm_token(v) for v in variants})))
    _check("internal_hyphen_kept", norm_token("A-A!") == "a-a", norm_token("A-A!"))

    # 1. fixture end to end ON DISK
    fx = FIXTURES / "filler-cut-words.json"
    if not fx.exists():
        _check("fixture_present", False, f"missing {fx}")
        return 1
    cl = plan(fx, lang="uz", sid="selftest", words_source=str(fx))
    _check("fixture_cuts", cl["cuts_ms"] == [[950, 1100], [4000, 4450], [8720, 9330]],
           str(cl["cuts_ms"]))
    _check("fixture_removed_accounting",
           cl["summary"]["removed_ms"] == 1210
           and cl["summary"]["new_duration_ms"] == cl["summary"]["source_duration_ms"] - 1210,
           f"{cl['summary']['removed_ms']}ms / {cl['summary']['removed_pct']}%")
    _check("fixture_by_reason",
           cl["summary"]["by_reason"] == {"filler-hard": 1, "stutter-repeat": 1,
                                          "silence-pause": 1},
           str(cl["summary"]["by_reason"]))

    # 2. soft filler is PROPOSED, never cut (Uzbek discourse marker)
    soft = _find(cl, "filler-soft", 3500)
    _check("soft_filler_proposed_not_cut",
           soft is not None and soft["action"] == "proposed" and soft["text"] == "Yaʼni",
           str(soft and (soft["text"], soft["action"], soft["confidence"])))

    # 3. breathing preserved: 650ms pause after "haqida." is not even a candidate
    _check("sentence_pause_preserved",
           not any(c["detector"] == "silence" and c["start_ms"] < 2950 for c in cl["candidates"]),
           "no silence candidate in 2300..2950ms")
    _check("block_pause_preserved",
           _find(cl, "silence-pause", 8720) is not None
           and plan(fx, lang="uz", sid="x", gates={"block_pause_ms": 800})["cuts_ms"]
           == [[950, 1100], [4000, 4450]],
           "850ms pause cut at 900ms threshold, kept at 800ms")

    # 4. protected money window blocks 3 candidates
    plate = cl["protected_ms"]
    _check("money_plate_protected",
           plate == [[5150, 6850]],
           f"{plate} (page_schedule.money_hold_ms('50')="
           f"{page_schedule.money_hold_ms('50')}ms)")
    blocked = [c for c in cl["candidates"] if c.get("gate") == "protected"]
    _check("protected_blocks_candidates", len(blocked) == 3,
           ", ".join(f"{c['reason']}@{c['start_ms']}" for c in blocked))

    # 5. air gate: filler glued to both neighbours (50+50ms) is rejected
    glued = _find(cl, "filler-hard", 7950)
    _check("air_gate_rejects_glued_filler",
           glued is not None and glued["action"] == "rejected-by-gate"
           and glued["gate"] == "air" and glued["air_ms"] == [50, 50],
           str(glued and (glued["gate"], glued["air_ms"])))
    kept = _find(cl, "filler-hard", 950)
    _check("air_gate_passes_50_plus_150",
           kept is not None and kept["action"] == "cut" and kept["air_ms"] == [50, 150],
           str(kept and (kept["action"], kept["air_ms"])))
    both = plan(fx, lang="uz", sid="x", gates={"air_mode": "both"})
    _check("air_mode_both_is_stricter",
           both["cuts_ms"] == [[8720, 9330]],
           f"combined={len(cl['cuts_ms'])} cuts, both={len(both['cuts_ms'])} cuts")

    # 6. silence cut keeps 120ms of air on EACH side
    sil = _find(cl, "silence-pause", 8720)
    _check("silence_keeps_air_each_side",
           sil is not None and sil["air_ms"] == [120, 120]
           and sil["end_ms"] == 9450 - 120, str(sil and sil["air_ms"]))

    # 7. rate gate: two legal cuts whose SPLICES land 700ms apart on the new
    # clock -> the second is rejected (source-clock distance is 850ms, so this
    # also proves the gate is measured on the new clock)
    rate_words = [_w(0.0, 0.5, "bir"), _w(0.7, 0.85, "e"), _w(1.0, 1.4, "ikki"),
                  _w(1.55, 1.7, "e"), _w(1.85, 2.35, "uch")]
    rc = plan(rate_words, lang="uz", sid="rate")
    second = _find(rc, "filler-hard", 1550)
    _check("rate_gate_rejects_close_cut",
           rc["cuts_ms"] == [[700, 850]] and second["action"] == "rejected-by-gate"
           and second["gate"] == "rate",
           f"{rc['cuts_ms']} second={second.get('gate')} ({second.get('note')})")
    rc2 = plan(rate_words, lang="uz", sid="rate", gates={"rate_ms": 300})
    _check("rate_gate_relaxable",
           rc2["cuts_ms"] == [[700, 850], [1550, 1700]], str(rc2["cuts_ms"]))
    splices = timemap.TimeMap.from_cutlist(rc).splice_points_new_ms()
    # this plan leaves ONE splice, so on its own it cannot prove a spacing rule
    # (zip over a 1-element list is empty = a vacuous assertion) - measure the
    # 3-cut fixture plan as well and require that it really has gaps to check
    fx_splices = timemap.TimeMap.from_cutlist(cl).splice_points_new_ms()
    _check("accepted_splices_respect_rate",
           splices == [700] and len(fx_splices) >= 2
           and all(b - a >= DEFAULT_GATES["rate_ms"]
                   for a, b in zip(fx_splices, fx_splices[1:])),
           f"rate plan splices={splices}, fixture splices={fx_splices}")

    # 8. midword gate (unit: a synthetic candidate straddling a word)
    mw_words = load_words([_w(0.0, 0.5, "bir"), _w(0.6, 1.2, "ikkinchi")])
    straddle = _cand("test", "synthetic", 800, 1500, 0.9, "mid", [1])
    inside = _cand("test", "synthetic", 700, 900, 0.9, "in", [1])
    whole = _cand("test", "synthetic", 600, 1200, 0.9, "whole", [1])
    _check("midword_gate_rejects_straddle",
           gate_midword(straddle, mw_words, 10) == "midword"
           and gate_midword(inside, mw_words, 10) == "midword",
           "boundary inside a word and cut fully inside a word both rejected")
    _check("midword_gate_allows_whole_word",
           gate_midword(whole, mw_words, 10) is None, "cut == word span is legal")
    _check("midword_gate_allows_gap",
           gate_midword(_cand("t", "s", 510, 590, 0.9, "gap", []), mw_words, 10) is None,
           "cut inside the gap is legal")

    # 9. protected-range collision via the CLI-style caller argument
    # (silence off: the 500ms pause before "e" is a legal cut and would mask
    #  whether the filler itself was blocked)
    pc = plan([_w(0.0, 0.5, "bir"), _w(1.0, 1.15, "e"), _w(1.4, 2.0, "ikki")],
              lang="uz", sid="prot", protected_ms=[[900, 1300]],
              detectors={"silence": False})
    _check("caller_protected_range_blocks",
           pc["cuts_ms"] == [] and _find(pc, "filler-hard")["gate"] == "protected",
           str(pc["summary"]["rejected_by_gate"]))

    # 10. stutter: exact repeat cuts the FIRST copy; "bir"/"biraz" is not a stutter
    st = plan([_w(0.0, 0.45, "bizning"), _w(0.65, 1.1, "bizning"), _w(1.3, 1.9, "ish")],
              lang="uz", sid="st")
    _check("stutter_cuts_first_copy", st["cuts_ms"] == [[0, 450]], str(st["cuts_ms"]))
    sp = plan([_w(0.0, 0.3, "bir"), _w(0.35, 0.9, "biraz"), _w(1.1, 1.6, "vaqt")],
              lang="uz", sid="sp")
    _check("short_real_word_not_a_stutter", sp["cuts_ms"] == [] and not sp["candidates"],
           str(sp["cuts_ms"]))
    frag = [_w(0.0, 0.3, "mus"), _w(0.35, 0.9, "mustaqil"), _w(1.1, 1.6, "davlat")]
    sp2 = plan(frag, lang="uz", sid="sp2")
    _check("prefix_stutter_only_proposed",
           sp2["cuts_ms"] == [] and _find(sp2, "stutter-prefix")["action"] == "proposed"
           and _find(sp2, "stutter-prefix")["confidence"] == 0.4,
           str(_find(sp2, "stutter-prefix")["action"]))
    sp3 = plan(frag, lang="uz", sid="sp3", gates={"stutter_prefix_cut": True})
    _check("prefix_stutter_promotable", sp3["cuts_ms"] == [[0, 300]], str(sp3["cuts_ms"]))
    # material edge: nothing to splice on the left, so the air gate frees that
    # side (right air alone is 50ms, which would fail a two-sided check)
    _check("air_edge_unconstrained",
           _find(sp3, "stutter-prefix")["air_ms"] == [-1, 50]
           and plan(frag, lang="uz", sid="sp4",
                    gates={"stutter_prefix_cut": True, "air_mode": "both"})["cuts_ms"] == [],
           str(_find(sp3, "stutter-prefix")["air_ms"]))

    # 10c. a money range token is a plate, never a doubled syllable - and that
    # must hold with auto-money protection OFF (otherwise "50-50" gets cut)
    mr = plan([_w(0.0, 0.5, "narx"), _w(0.6, 0.9, "50-50"), _w(1.0, 1.6, "million")],
              lang="uz", sid="mr", gates={"auto_money": False})
    _check("money_range_not_a_stutter",
           mr["cuts_ms"] == [] and not mr["candidates"] and mr["protected_ms"] == [],
           f"cuts={mr['cuts_ms']} candidates={len(mr['candidates'])}")
    mrep = plan([_w(0.0, 0.4, "50"), _w(0.5, 0.9, "50"), _w(1.0, 1.6, "million")],
                lang="uz", sid="mrep", gates={"auto_money": False})
    _check("repeated_plate_not_a_stutter", mrep["cuts_ms"] == [], str(mrep["cuts_ms"]))

    # 10d. owner veto / promote loop (replan re-runs the gates, not detection)
    veto = json.loads(json.dumps(cl))
    for c in veto["candidates"]:
        if c["reason"] == "stutter-repeat":
            c["action"] = "proposed"          # owner vetoes this one cut
    vre = replan(veto, fx)
    _check("owner_veto_removes_one_cut",
           vre["cuts_ms"] == [[950, 1100], [8720, 9330]]
           and vre["summary"]["removed_ms"] == 760
           and not verify_cutlist(fx, vre),
           f"{vre['cuts_ms']} removed={vre['summary']['removed_ms']}ms")
    promo = json.loads(json.dumps(cl))
    for c in promo["candidates"]:
        if c["reason"] == "filler-soft":
            c["action"] = "cut"               # owner promotes the marker
    pre = replan(promo, fx)
    _check("owner_promote_regates_neighbours",
           [3500, 3950] in pre["cuts_ms"]
           and [4000, 4450] not in pre["cuts_ms"]
           and _find(pre, "stutter-repeat")["gate"] == "rate"
           and not verify_cutlist(fx, pre),
           f"{pre['cuts_ms']} (promoting the marker pushed the stutter into the rate gate)")
    _check("replan_is_idempotent",
           replan(json.loads(json.dumps(cl)), fx)["cuts_ms"] == cl["cuts_ms"],
           "unedited cutlist replans to the same cuts")

    # 11. restart detector: off by default, proposed when on
    rw = [_w(0.0, 0.4, "kompaniya"), _w(0.45, 0.9, "bizda"), _w(1.6, 2.1, "kompaniya"),
          _w(2.2, 2.7, "ishlaydi")]
    _check("restart_off_by_default",
           not any(c["detector"] == "restart" for c in plan(rw, lang="uz", sid="r")["candidates"]),
           "no restart candidates without the flag")
    ron = plan(rw, lang="uz", sid="r", detectors={"restart": True, "silence": False})
    rcand = _find(ron, "restart-repeat-opening")
    _check("restart_always_proposed",
           rcand is not None and rcand["action"] == "proposed" and ron["cuts_ms"] == []
           and rcand["confidence"] == 0.3,
           str(rcand and (rcand["start_ms"], rcand["end_ms"], rcand["action"])))

    # 12. ru pack incl. multi-word markers
    ru = plan([_w(0.0, 0.4, "Мы"), _w(0.6, 0.75, "э"), _w(0.95, 1.4, "сделали"),
               _w(1.6, 1.8, "как"), _w(1.85, 2.05, "бы"), _w(2.25, 2.8, "быстро")],
              lang="ru", sid="ru")
    _check("ru_hard_filler_cut", ru["cuts_ms"] == [[600, 750]], str(ru["cuts_ms"]))
    ph = _find(ru, "filler-soft-phrase")
    _check("ru_phrase_marker_proposed",
           ph is not None and ph["action"] == "proposed" and ph["text"] == "как бы",
           str(ph and (ph["text"], ph["action"])))

    # 12b. words.json input is a silence-detector trap -> must WARN loudly
    _check("source_shape_detects_transcribe", source_shape(fx) == "transcribe",
           source_shape(fx))
    wj = {"language": "uz", "total_seconds": 1.6, "segment_starts_ms": [0],
          "words": [_w(0.0, 0.6, "toza"), _w(0.6, 1.1, "gap"), _w(1.1, 1.6, "yana")]}
    wjp = plan(wj, lang="uz", sid="wj")
    _check("words_json_input_warns",
           source_shape(wj) == "words.json"
           and any("vtt_words stretches" in w for w in wjp["warnings"])
           and any("largest word gap" in w for w in wjp["warnings"]),
           f"{len(wjp['warnings'])} warnings")
    # total_seconds is a REAL duration - reading it beats estimating from the last
    # word end (ENGINE-FIXME §7.2/5: it was never read, so removed_pct was wrong)
    wjt = {**wj, "total_seconds": 2.5}
    wjtp = plan(wjt, lang="uz", sid="wjt")
    _check("words_json_total_seconds_used",
           wjtp["summary"]["source_duration_ms"] == 2500
           and not wjtp["summary"]["source_duration_estimated"]
           and source_total_ms(wjt) == 2500,
           f"{wjtp['summary']['source_duration_ms']}ms from total_seconds=2.5 "
           f"(last word ends at 1600ms)")
    _check("total_seconds_shorter_than_words_ignored",
           plan({**wj, "total_seconds": 1.0}, lang="uz", sid="wjs"
                )["summary"]["source_duration_ms"] == 1600
           and any("ignoring total_seconds" in w for w in
                   plan({**wj, "total_seconds": 1.0}, lang="uz", sid="wjs")["warnings"]),
           "a total_seconds before the last word is a lie, not a duration")
    bare = [_w(0.0, 0.6, "toza"), _w(0.6, 1.1, "gap"), _w(1.1, 1.6, "yana")]
    _check("estimated_duration_warns",
           any("estimated from the last word end" in w
               for w in plan(bare, lang="uz", sid="wj3")["warnings"])
           and not any("estimated" in w for w in
                       plan(bare, lang="uz", sid="wj2", duration_ms=2000)["warnings"])
           and not any("estimated" in w for w in wjtp["warnings"]),
           "warns only without duration_ms AND without total_seconds")

    # 13. detector toggles
    off = plan(fx, lang="uz", sid="off", detectors={"silence": False, "stutter": False})
    _check("detector_toggles",
           off["cuts_ms"] == [[950, 1100]]
           and not any(c["detector"] in ("silence", "stutter") for c in off["candidates"]),
           str(off["cuts_ms"]))

    # 14. TIME-MAP cross-check: the plan must survive its own verifier
    for label, plan_obj, src in (("fixture", cl, fx), ("rate", rc, rate_words),
                                 ("ru", ru, [_w(0.0, 0.4, "Мы"), _w(0.6, 0.75, "э"),
                                             _w(0.95, 1.4, "сделали"), _w(1.6, 1.8, "как"),
                                             _w(1.85, 2.05, "бы"), _w(2.25, 2.8, "быстро")])):
        problems = verify_cutlist(src, plan_obj)
        _check(f"verify_{label}", not problems, "; ".join(problems) or "no problems")

    # 14b. the verifier must NOT be vacuous: tamper with a good cutlist and it
    # has to object. Without this, "verify: no problems" proves nothing.
    def _tamper(cuts: list[list[int]], removed: int) -> dict[str, Any]:
        bad = json.loads(json.dumps(cl))
        bad["cuts_ms"] = cuts
        bad["summary"]["removed_ms"] = removed
        bad["summary"]["new_duration_ms"] = bad["summary"]["source_duration_ms"] - removed
        return bad

    p_mid = verify_cutlist(fx, _tamper([[1000, 1300]], 300))
    _check("verify_catches_midword_cut",
           any("PARTIALLY cut" in p for p in p_mid), "; ".join(p_mid)[:88])
    p_prot = verify_cutlist(fx, _tamper([[5500, 5700]], 200))
    _check("verify_catches_protected_overlap",
           any("overlaps protected" in p for p in p_prot),
           next((p for p in p_prot if "protected" in p), "NONE"))
    p_rate = verify_cutlist(fx, _tamper([[950, 1100], [1800, 1850]], 200))
    _check("verify_catches_rate_violation",
           any("apart (<" in p for p in p_rate),
           next((p for p in p_rate if "apart" in p), "NONE"))
    p_dur = verify_cutlist(fx, _tamper([[950, 1100]], 999))
    _check("verify_catches_duration_mismatch",
           any("duration accounting" in p for p in p_dur),
           next((p for p in p_dur if "accounting" in p), "NONE"))

    # 15. remapping the fixture words through the plan: dropped words + monotonic
    tm = timemap.TimeMap.from_cutlist(cl)
    words = load_words(fx)
    payload = {"words": [{"start": timemap.ms2s(w["start_ms"]), "end": timemap.ms2s(w["end_ms"]),
                          "word": w["word"]} for w in words],
               "total_seconds": timemap.ms2s(cl["summary"]["source_duration_ms"])}
    new, rep = timemap.remap_words_payload(payload, tm)
    _check("remap_drops_only_cut_words",
           [d["item"]["word"] for d in rep["dropped"]] == ["e", "bizning"],
           str([d["item"]["word"] for d in rep["dropped"]]))
    _check("remap_no_repair_needed", rep["repaired"] == 0,
           "gates kept every cut off speech")
    _check("remap_total", new["total_seconds"] == timemap.ms2s(8690), str(new["total_seconds"]))
    _check("remap_monotonic",
           all(new["words"][k]["start"] >= new["words"][k - 1]["end"]
               for k in range(1, len(new["words"]))), f"{len(new['words'])} words")

    # 15b. ENGINE-FIXME §7.2/1 BLOCKER REGRESSION, from a fixture ON DISK: a
    # transcript that merely CONTAINS a sub-80ms word (and a zero-length one) must
    # plan cleanly. Before the fix the monotonic repair floored every short word,
    # counted it as "repaired", and verify_cutlist turned that into "a cut clipped
    # into speech" -> exit 1 on 352 of 400 fuzz transcripts.
    sfx = FIXTURES / "filler-cut-short-word.json"
    if not sfx.exists():
        _check("short_word_fixture_present", False, f"missing {sfx}")
        return 1
    sw = plan(sfx, lang="uz", sid="shortword", words_source=str(sfx))
    sw_problems = verify_cutlist(sfx, sw)
    _check("sub80ms_word_plans_cleanly",
           not sw_problems and sw["cuts_ms"] == [[1200, 1350]],
           f"cuts={sw['cuts_ms']} problems=" + ("; ".join(sw_problems) or "none"))
    sw_tm = timemap.TimeMap.from_cutlist(sw)
    sw_words = load_words(sfx)
    sw_payload = {"words": [{"start": timemap.ms2s(w["start_ms"]),
                             "end": timemap.ms2s(w["end_ms"]), "word": w["word"]}
                            for w in sw_words],
                  "total_seconds": timemap.ms2s(sw["summary"]["source_duration_ms"])}
    sw_new, sw_rep = timemap.remap_words_payload(sw_payload, sw_tm)
    _check("sub80ms_word_not_counted_as_repair",
           sw_rep["repaired"] == 0
           and [s["word"] for s in sw_rep["short_in_source"]] == ["juda", "nol"],
           f"repaired={sw_rep['repaired']} short_in_source="
           f"{[(s['word'], s['len_ms']) for s in sw_rep['short_in_source']]}")
    _check("sub80ms_word_kept_byte_identical",
           [w for w in sw_new["words"] if w["word"] == "juda"]
           == [{"start": 1.35, "end": 1.4, "word": "juda"}]
           and [w["word"] for w in sw_new["words"]]
               == ["Bizning", "kompaniya", "juda", "nol", "tez-tez", "ishlaydi"],
           str([w["word"] for w in sw_new["words"]]))
    _check("zero_length_word_survives_outside_a_cut",
           [d["item"]["word"] for d in sw_rep["dropped"]] == ["e"]
           and any(w["word"] == "nol" for w in sw_new["words"]),
           f"dropped={[d['item']['word'] for d in sw_rep['dropped']]}")
    # a zero-length word INSIDE a cut is a different story: it must be dropped, and
    # verify_cutlist now inspects report["dropped"] instead of ignoring it
    zin = [_w(0.0, 0.5, "bir"), _w(0.7, 0.7, "nol"), _w(0.72, 0.87, "e"),
           _w(1.05, 1.6, "ikki")]
    zc = plan(zin, lang="uz", sid="zin", detectors={"silence": False})
    zc["cuts_ms"] = [[700, 870]]
    zc["summary"]["removed_ms"] = 170
    zc["summary"]["new_duration_ms"] = zc["summary"]["source_duration_ms"] - 170
    _check("zero_length_word_inside_cut_is_dropped",
           not verify_cutlist(zin, zc), "; ".join(verify_cutlist(zin, zc)) or "no problems")
    # the dropped-word inspection is a cross-path invariant (overlap arithmetic vs
    # the remapper), so it cannot be tripped from the outside - prove it is not
    # vacuous by handing verify_cutlist a remapper that drops a word it must keep
    _real_remap = timemap.remap_words_payload

    def _lying_remap(payload, tm, **kw):
        new, rep = _real_remap(payload, tm, **kw)
        rep["dropped"].append({"field": "words", "index": 0, "old": [0, 500],
                               "why": "synthetic", "item": {"word": "bir"}})
        return new, rep

    timemap.remap_words_payload = _lying_remap
    try:
        lied = verify_cutlist(zin, zc)
    finally:
        timemap.remap_words_payload = _real_remap
    _check("verify_inspects_dropped_words",
           any("DROPPED by the remap but is NOT fully inside a cut" in p for p in lied),
           next((p for p in lied if "DROPPED" in p), "NONE"))
    # transcribe.py's optional per-word "prob" (§7.2/6) must ride through the remap
    _check("extra_word_fields_survive_remap",
           all("prob" in w for w in timemap.remap_words_payload(
               {"words": [dict(w) for w in load_json(sfx)["words"]],
                "total_seconds": 3.0}, sw_tm)[0]["words"]),
           "per-word prob is additive for every consumer")

    # 15c. ENGINE-FIXME §7.2/3: the action whitelist. A hand-edited cutlist is the
    # owner's VETO channel - "keep"/"veto" must never become a cut, "Proposed" is
    # obviously "proposed", and an unknown value is a FAIL, never a silent cut.
    def _all_actions(action: str) -> dict[str, Any]:
        c = json.loads(json.dumps(cl))
        for cand in c["candidates"]:
            cand["action"] = action
        return c

    for action in ("keep", "veto", "KEEP", " Veto "):
        got = replan(_all_actions(action), fx)
        _check(f"action_{action.strip()}_never_cuts",
               got["cuts_ms"] == [] and got["summary"]["removed_ms"] == 0
               and got["summary"]["vetoed_count"] == len(got["candidates"])
               and all(c["action"] in ACTIONS_VETO for c in got["candidates"]),
               f"cuts={got['cuts_ms']} vetoed={got['summary']['vetoed_count']}")
    _check("action_case_insensitive_proposed",
           replan(_all_actions("Proposed"), fx)["cuts_ms"] == []
           and not any(c["action"] == "cut"
                       for c in replan(_all_actions("PROPOSED"), fx)["candidates"]),
           "\"Proposed\" is proposed, not a cut (gates may still reject it)")
    _check("action_cut_still_honoured",
           replan(_all_actions("CUT"), fx)["cuts_ms"] == [[950, 1100], [3500, 3950],
                                                          [8720, 9330]],
           str(replan(_all_actions("CUT"), fx)["cuts_ms"]))
    for bad in ("banana", "", "cut it", None, 1):
        try:
            replan(_all_actions(bad) if isinstance(bad, str) else
                   {**json.loads(json.dumps(cl)),
                    "candidates": [{**json.loads(json.dumps(cl))["candidates"][0],
                                    "action": bad}]}, fx)
            _check(f"unknown_action_fails_{bad!r}", False, "no FAIL - it became a CUT")
        except SystemExit as e:
            _check(f"unknown_action_fails_{bad!r}",
                   "unknown action" in str(e) and "FAIL:" in str(e), str(e)[:60] + "...")
    _check("veto_survives_a_second_apply",
           replan(replan(_all_actions("veto"), fx), fx)["cuts_ms"] == [],
           "no gate may relabel a veto into rejected-by-gate and resurrect the cut")

    # 15d. ENGINE-FIXME §7.2/4: grammatical uz/ru reduplication is meaning, not a
    # stutter, and any surviving hyphen-doubling is PROPOSED, never an auto-cut.
    for tok in ("tez-tez", "bir-bir", "oz-oz", "TEZ-TEZ", "oʻz-oʻz", "o'z-o'z", "o’z-o’z"):
        rd = plan([_w(0.0, 0.4, "u"), _w(0.6, 0.9, tok), _w(1.2, 1.7, "gap")],
                  lang="uz", sid="rd", detectors={"silence": False})
        _check(f"reduplication_{tok}_not_a_stutter",
               rd["cuts_ms"] == [] and not rd["candidates"],
               f"cuts={rd['cuts_ms']} candidates={len(rd['candidates'])}")
    for tok in ("еле-еле", "чуть-чуть"):
        rd = plan([_w(0.0, 0.4, "мы"), _w(0.6, 0.9, tok), _w(1.2, 1.7, "шли")],
                  lang="ru", sid="rd", detectors={"silence": False})
        _check(f"ru_reduplication_{tok}_not_a_stutter",
               rd["cuts_ms"] == [] and not rd["candidates"], f"cuts={rd['cuts_ms']}")
    unk = plan([_w(0.0, 0.4, "u"), _w(0.6, 0.9, "ke-ke"), _w(1.2, 1.7, "gap")],
               lang="uz", sid="unk", detectors={"silence": False})
    hy = _find(unk, "stutter-hyphen")
    _check("surviving_hyphen_double_only_proposed",
           unk["cuts_ms"] == [] and hy is not None and hy["action"] == "proposed"
           and hy["confidence"] == 0.4,
           str(hy and (hy["text"], hy["action"], hy["confidence"])))
    _check("hyphen_double_not_promoted_by_low_confidence_gate",
           plan([_w(0.0, 0.4, "u"), _w(0.6, 0.9, "ke-ke"), _w(1.2, 1.7, "gap")],
                lang="uz", sid="unk2", detectors={"silence": False},
                gates={"cut_confidence": 0.1})["cuts_ms"] == [],
           "owner decides even when the confidence gate is wide open")
    _check("nonlexical_doubling_still_cut_by_filler_detector",
           plan([_w(0.0, 0.4, "bir"), _w(0.6, 0.75, "m-m"), _w(1.0, 1.6, "ikki")],
                lang="uz", sid="mm", detectors={"silence": False})["cuts_ms"]
           == [[600, 750]],
           "\"m-m\" is a vocalisation: filler-hard 0.85 wins the overlap")

    # 15e. ENGINE-FIXME §7.2/5: a plan may not delete the whole clip
    all_gone = {"id": "gone", "cuts_ms": [[0, 1100]],
                "summary": {"source_duration_ms": 1100, "removed_ms": 1100,
                            "new_duration_ms": 0, "source_duration_estimated": True}}
    gone_src = [_w(0.0, 0.5, "toza"), _w(0.6, 1.1, "gap")]
    _check("plan_removing_everything_fails",
           any("nothing would survive" in p for p in verify_cutlist(gone_src, all_gone)),
           next((p for p in verify_cutlist(gone_src, all_gone)
                 if "survive" in p), "NONE"))
    half = _tamper([[950, 1100], [2400, 7500], [8720, 9330]], 5860)
    _check("plan_over_max_removed_pct_fails",
           any("max_removed_pct" in p for p in verify_cutlist(fx, half)),
           next((p for p in verify_cutlist(fx, half) if "max_removed_pct" in p), "NONE"))

    # 15f. ENGINE-FIXME §7.2/5: FAIL: lines, not raw tracebacks
    import tempfile as _tf
    with _tf.TemporaryDirectory() as td:
        bad_json = Path(td) / "bad.json"
        bad_json.write_text("{not json", encoding="utf-8")
        for label, path in (("missing", Path(td) / "nope.json"), ("malformed", bad_json)):
            try:
                load_words(path)
                _check(f"{label}_json_fails_loudly", False, "no SystemExit")
            except SystemExit as e:
                _check(f"{label}_json_fails_loudly", str(e).startswith("FAIL:"), str(e)[:64])

    # 15g. ENGINE-FIXME §7.2/5: junk `cuts_ms` values used to reach the TIME-MAP
    # and come back as ValueError/OverflowError/TypeError/TimeMapError tracebacks.
    # Shape is checked ONCE at load, and the message must NAME the bad pair.
    junk_cases = (
        ("string_end", [[100, "x"]], "end is 'x'"),
        ("infinity", [[0, float("inf")]], "Infinity"),
        ("nan", [[0, float("nan")]], "Infinity"),
        ("one_element", [[100]], "needs exactly 2"),
        ("three_elements", [[0, 10, 20]], "needs exactly 2"),
        ("reversed", [[200, 100]], "reversed"),
        ("negative_start", [[-5, 100]], "below zero"),
        ("flat_list", [100, 200], "not a [start_ms, end_ms] pair"),
        ("null_inside", [[None, 10]], "start is None"),
        ("bool_inside", [[True, 10]], "start is True"),
        ("dict_shape", {"a": [0, 100]}, "cuts_ms is dict"),
        ("string_shape", "0:100", "cuts_ms is str"),
    )
    junk_src = [_w(0.0, 0.5, "toza"), _w(0.6, 1.1, "gap")]
    for label, cuts, needle in junk_cases:
        junk = {"id": "junk", "cuts_ms": cuts, "candidates": [],
                "summary": {"source_duration_ms": 1100, "removed_ms": 0,
                            "new_duration_ms": 1100}}
        try:
            verify_cutlist(junk_src, junk)
            _check(f"junk_cuts_{label}", False, "no SystemExit - junk accepted")
        except SystemExit as e:
            msg = str(e)
            _check(f"junk_cuts_{label}",
                   msg.startswith("FAIL:") and needle in msg, msg[:96])
        except Exception as e:                       # noqa: BLE001 - that IS the defect
            _check(f"junk_cuts_{label}", False, f"raw {type(e).__name__}: {e}")
    for label, obj, needle in (
            ("protected_ms", {"id": "j", "cuts_ms": [[0, 100]],
                              "protected_ms": [[5, "x"]],
                              "summary": {"source_duration_ms": 1100}},
             "protected_ms[0] end"),
            ("candidates_not_objects", {"id": "j", "cuts_ms": [],
                                        "candidates": ["cut it"],
                                        "summary": {"source_duration_ms": 1100}},
             "candidates[0] is str"),
            ("summary_not_object", {"id": "j", "cuts_ms": [], "summary": "none"},
             "summary must be an object")):
        try:
            check_cutlist(obj)
            _check(f"junk_{label}", False, "no SystemExit - junk accepted")
        except SystemExit as e:
            _check(f"junk_{label}", str(e).startswith("FAIL:") and needle in str(e),
                   str(e)[:96])
        except Exception as e:                       # noqa: BLE001
            _check(f"junk_{label}", False, f"raw {type(e).__name__}: {e}")
    # ...and the check must not be trigger-happy: real plans still pass unchanged
    _check("shape_check_passes_real_plan",
           check_intervals(cl["cuts_ms"]) == cl["cuts_ms"]
           and check_intervals(cl["protected_ms"], "protected_ms") == cl["protected_ms"]
           and not verify_cutlist(fx, cl),
           f"{cl['cuts_ms']} protected={cl['protected_ms']}")
    _check("shape_check_missing_is_empty",
           check_intervals(None) == [] and check_intervals([]) == []
           and check_cutlist({"id": "x"})["id"] == "x",
           "a cutlist without cuts_ms/protected_ms is legal (no cuts)")

    # 16. no-op plan is safe
    clean = plan([_w(0.0, 0.5, "toza"), _w(0.6, 1.1, "gap")], lang="uz", sid="clean")
    _check("clean_input_no_cuts",
           clean["cuts_ms"] == [] and clean["summary"]["removed_ms"] == 0
           and not verify_cutlist([_w(0.0, 0.5, "toza"), _w(0.6, 1.1, "gap")], clean),
           summary_line(clean)[:60] + "...")

    print(f"\n  summary line: {summary_line(cl)}")
    print(f"\n=== filler_cut selftest PASS={_T_PASS} FAIL={_T_FAIL} ===")
    return 1 if _T_FAIL else 0


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()
    ap = _build_parser()
    args = ap.parse_args()
    if not getattr(args, "func", None):
        ap.print_help()
        return 2
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
