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
           --stutter-prefix-cut: "bir"/"biraz" is not a stutter.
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

VETO LOOP: the owner flips one candidate's "action" to "proposed" (or promotes a
proposed one to "cut") and runs `apply`. That re-runs the GATES over his intent
and rewrites cuts_ms - detection does not run again, and a promotion can still be
rejected (promoting a marker can push the next cut inside the rate gate).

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
}


# --------------------------------------------------------------------------- #
# input
# --------------------------------------------------------------------------- #

def norm_token(raw: str) -> str:
    """lower + unify apostrophes + strip edge punctuation. Internal '-' and "'"
    are KEPT: "a-a" and "xo'sh" are stop-list entries."""
    s = (raw or "").strip()
    for ch in APOSTROPHES:
        s = s.replace(ch, "'")
    return s.strip(EDGE_PUNCT).lower()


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
        data = json.loads(Path(src).read_text(encoding="utf-8"))
    if isinstance(data, list):
        return "list"
    if isinstance(data, dict):
        if {"segment_starts_ms", "total_seconds", "style"} & set(data):
            return "words.json"
        if {"language_probability", "text"} & set(data):
            return "transcribe"
        return "dict"
    return "unknown"


def load_words(src: Any) -> list[dict[str, Any]]:
    """Accept a path / dict / list (see module docstring) -> [{start_ms,end_ms,word}]."""
    data = src
    if isinstance(src, (str, Path)):
        data = json.loads(Path(src).read_text(encoding="utf-8"))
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
            out.append(_cand("stutter", "stutter-hyphen", w["start_ms"], w["end_ms"],
                             0.8, w["word"], [w["i"]], "doubled syllable token"))
    for k in range(len(words) - 1):
        cur, nxt = words[k], words[k + 1]
        if not cur["norm"] or not nxt["norm"]:
            continue
        if page_schedule.is_money_text(cur["norm"]) or page_schedule.is_money_text(nxt["norm"]):
            continue  # a repeated number is a plate the engine renders, not a stutter
        gap = nxt["start_ms"] - cur["end_ms"]
        if cur["norm"] == nxt["norm"] and gap <= gates["stutter_gap_ms"]:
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
    """
    for c in cands:
        c.pop("gate", None)
        c.pop("splice_new_ms", None)
        if respect_action and c["action"] in ("cut", "proposed"):
            pass
        elif c["action"] != "proposed":
            c["action"] = "cut" if c["confidence"] >= gates["cut_confidence"] else "proposed"
        # recorded for EVERY candidate, not just the ones that reach the air gate:
        # the owner reviewing a rejection needs to see how much air was available
        left, right = air_around(c, words)
        c["air_ms"] = [-1 if left >= AIR_EDGE else left, -1 if right >= AIR_EDGE else right]

    # overlap: keep the most confident candidate for the same material
    order = sorted(cands, key=lambda c: (-c["confidence"], c["start_ms"], c["end_ms"]))
    taken: list[dict[str, Any]] = []
    for c in order:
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
        if c["action"] == "rejected-by-gate":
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
    est = duration_ms is None
    dur = int(words[-1]["end_ms"]) if est else int(duration_ms)

    warnings: list[str] = []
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
                    "\"action\" to \"proposed\" (or promote a proposed one to \"cut\") and "
                    "run: filler_cut.py apply --cutlist <this file>. That re-runs the "
                    "GATES and rewrites cuts_ms without re-running detection. cuts_ms is "
                    "what the cut and the TIME-MAP consume.",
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
    words = load_words(words_src if words_src is not None else cutlist["words_source"])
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
    return (f"[{cutlist['id']}] cutlist: removed {s['removed_ms'] / 1000:.2f}s / "
            f"{s['removed_pct']:.1f}% of {s['source_duration_ms'] / 1000:.2f}s{est} | "
            f"{s['cut_count']} cuts ({reasons}) | proposed={s['proposed_count']} "
            f"rejected={s['rejected_count']} ({gates}) -> "
            f"new {s['new_duration_ms'] / 1000:.2f}s")


def verify_cutlist(words_src: Any, cutlist: dict[str, Any]) -> list[str]:
    """Cross-check a cutlist against the words it was planned from, through the
    real TimeMap. Empty list = clean. This is the tripwire for the whole pass."""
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
    for w in words:
        ws, we = w["start_ms"], w["end_ms"]
        ov = sum(max(0, min(we, rb) - max(ws, ra)) for ra, rb in tm.removed)
        if tol < ov < (we - ws) - tol:
            problems.append(f"word {w['word']!r} @{ws}..{we}ms is PARTIALLY cut "
                            f"({ov}ms of {we - ws}ms removed)")
    payload = {"words": [{"start": timemap.ms2s(w["start_ms"]),
                          "end": timemap.ms2s(w["end_ms"]), "word": w["word"]} for w in words],
               "total_seconds": timemap.ms2s(dur)}
    new, rep = timemap.remap_words_payload(payload, tm)
    if rep["repaired"]:
        problems.append(f"{rep['repaired']} word(s) needed monotonic repair - a cut clipped "
                        f"into speech")
    nw = new["words"]
    for k in range(1, len(nw)):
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
    else:
        out = Path(args.out) if args.out else (BUILD / f"{args.id}-cutlist.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"wrote {out}")
    print(summary_line(cutlist))
    for w in cutlist["warnings"]:
        print("  " + w)
    for p in problems:
        print(f"  FAIL verify: {p}")
    return 1 if problems else 0


def cmd_apply(args: argparse.Namespace) -> int:
    path = Path(args.cutlist)
    cutlist = json.loads(path.read_text(encoding="utf-8"))
    words_src = args.words or cutlist.get("words_source")
    if not words_src or not Path(words_src).exists():
        raise SystemExit(f"FAIL: words file not found ({words_src!r}) - pass --words")
    new = replan(cutlist, words_src)
    out = Path(args.out) if args.out else path
    text = json.dumps(new, ensure_ascii=False, indent=2)
    if args.out == "-":
        print(text)
    else:
        out.write_text(text, encoding="utf-8")
        print(f"wrote {out}")
    print(summary_line(new))
    problems = verify_cutlist(words_src, new)
    for p in problems:
        print(f"  FAIL verify: {p}")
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
    _check("accepted_splices_respect_rate",
           all(b - a >= 800 for a, b in zip(splices, splices[1:])), f"splices={splices}")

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
    _check("estimated_duration_warns",
           any("estimated from the last word end" in w for w in wjp["warnings"])
           and not any("estimated" in w for w in
                       plan(wj, lang="uz", sid="wj2", duration_ms=2000)["warnings"]),
           "warns only without duration_ms")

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
