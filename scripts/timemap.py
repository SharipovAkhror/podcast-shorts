#!/usr/bin/env python3
"""TIME-MAP: one map old_ms -> new_ms for every timing after material is removed.

Why (CLIENT-CLIPS-SPEC.md §5.6): after a filler-cut EVERY downstream timing
shifts. Without a single map, caption words / money plates / SFX / chapters
desync — the same bug class as the P0 subtitle lag (ENGINE-FIXME §3).

CLOCKS. The map's DOMAIN is whatever clock the removed intervals are written on
(SOURCE clock if you cut raw material, CUT clock if you cut an already-built
cut). This module does not know which — keep ONE clock per TimeMap and compose
two maps for two stages: `tm2.map_ms(tm1.map_ms(t))`. Everything inside is
integer MILLISECONDS; float seconds appear only at the edges (words.json and
shorts/configs store seconds) via s2ms()/ms2s().

THE SUBTLE CORE — a timestamp INSIDE a removed interval.
Removing [a, b) collapses that span to a single point on the new clock, so every
t with a <= t <= b maps to the SAME value:

    map(a) == map(b) == a - removed_before(a)      # the splice point

There is no left/right choice to make: the splice point IS the answer. What the
caller loses is the KNOWLEDGE that the value was snapped, so classify_ms()
returns ("removed"|"kept", new_ms) and every remapper records snapped/dropped
items in its report. Range rule:
  * event fully inside a cut  -> collapses to zero length -> DROPPED (None)
  * event partially cut       -> CLAMPED to the splice point (start snaps
                                 forward, end snaps back, same number)

WORDS.JSON FIELD CONTRACT (WORDS_JSON_FIELDS below is the single source of
truth — this module never guesses keys at runtime):

  language           nontime   str
  source             nontime   str
  words              objs_pair seconds, [{start,end,word}] on the cut clock
  segment_starts_ms  scalars   int ms, TOPIC splices only (index.tsx breaks a
                               caption page at each one - filler cuts must NOT
                               be added here or D-Stack pages shatter)
  total_seconds      duration  seconds, sum of kept material
  subtitle_offset_ms offset    ms, ALREADY baked into words[] -> passed through
                               unchanged; it is a record, not a timestamp
  chapters           objs_scalar seconds, [{start,label}]
  key_takeaways      objs_pair seconds, [{start,end,text}]
  style              nontime   resolved style profile (no timestamps)

Unknown keys raise UnknownTimeFieldError (strict=True, the default). Silent
pass-through of an unrecognised time field is exactly how subtitles desync.
Keys starting with "_" are treated as comments and passed through.

ORDER OF OPERATIONS (make_short integration, gen_words):
  build_cut_words() -> remap_words_payload() -> subtitle_offset_ms shift.
The cutlist is derived from real audio times; words.json values already have the
offset baked in, so mapping AFTER the shift puts boundary decisions in the wrong
interval by exactly offset_ms.

CONFIG (shorts/configs/NN.json) fields that also need the map — helpers here for
the two dangerous ones, the rest is the integrator's call:
  segments_full   SOURCE clock. NOT remapped: it is the map's DOMAIN. Use
                  refine_segments() to subtract the cutlist from it.
  overrides       CUT clock {start,end}          -> remap_overrides()
  broll_map       CUT clock {start,end}          -> remap_broll_map();
                  `inpoint` is the B-ROLL FILE's own clock for real files and
                  MUST NOT be remapped (it is ignored for FACE plans).
  chapters / key_takeaways    same shape as in words.json
  music_switch (s), music_switch_xf (duration s), icons[].at/.dur,
  viz_map[].start/.end        -> scalar/pair primitives below.

CLI (debug):
  python scripts/timemap.py --selftest
  python scripts/timemap.py <cutlist.json> <words.json> [out.json]
"""
from __future__ import annotations

import bisect
import json
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence

PROJECT = Path(__file__).resolve().parent.parent
FIXTURES = PROJECT / "scripts" / "fixtures"

# Mirrors the monotonic repair in vtt_words.build_cut_words (vtt_words.py:118-127):
# min word length 0.08s, a word start is pushed to the previous word's end.
MIN_WORD_MS = 80
# KeyTakeaway fades in 0.35s and out 0.4s (KeyTakeaway.tsx:32-44) — a mapped
# range shorter than this never reaches full opacity.
TAKEAWAY_MIN_MS = 750


class TimeMapError(Exception):
    """Bad input to the time map (overlapping/negative/reversed intervals)."""


class UnknownTimeFieldError(TimeMapError):
    """A payload key is not in the declared field contract."""


class DurationMismatchError(TimeMapError):
    """new_duration != old_duration - sum(removed)."""


def s2ms(x: float) -> int:
    return int(round(float(x) * 1000))


def ms2s(x: int) -> float:
    return round(int(x) / 1000.0, 3)


def _to_ms(value: Any, unit: str) -> int:
    return s2ms(value) if unit == "s" else int(round(float(value)))


def _from_ms(value: int, unit: str) -> float | int:
    return ms2s(value) if unit == "s" else int(value)


def normalize_intervals(intervals: Iterable[Sequence[float]]) -> list[tuple[int, int]]:
    """Sort + merge removed intervals into disjoint, NON-ADJACENT int-ms spans.

    Adjacent spans ([100,200] + [200,300]) are merged: they form ONE splice, and
    the rate gate / punch-in masking must see one junction, not two.
    """
    raw: list[tuple[int, int]] = []
    for item in intervals or []:
        if isinstance(item, dict):
            a, b = item.get("start_ms"), item.get("end_ms")
            if a is None or b is None:
                raise TimeMapError(f"interval dict needs start_ms/end_ms: {item!r}")
        else:
            seq = list(item)
            if len(seq) != 2:
                raise TimeMapError(f"interval must be a pair, got {item!r}")
            a, b = seq
        a, b = int(round(float(a))), int(round(float(b)))
        if a < 0:
            raise TimeMapError(f"negative interval start: {a}")
        if b <= a:
            raise TimeMapError(f"empty/reversed interval: [{a}, {b}]")
        raw.append((a, b))
    raw.sort()
    merged: list[tuple[int, int]] = []
    for a, b in raw:
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return merged


class TimeMap:
    """Piecewise-linear, monotone non-decreasing map old_ms -> new_ms."""

    def __init__(self, removed_ms: Iterable[Sequence[float]], duration_ms: float | None = None):
        self.removed = normalize_intervals(removed_ms)
        self.duration_ms = None if duration_ms is None else int(round(float(duration_ms)))
        if self.duration_ms is not None and self.removed and self.removed[-1][1] > self.duration_ms:
            raise TimeMapError(
                f"removed interval {self.removed[-1]} runs past duration {self.duration_ms}ms"
            )
        self._starts = [a for a, _ in self.removed]
        self._before: list[int] = []  # removed strictly before this interval
        self._after: list[int] = []   # removed up to and including this interval
        acc = 0
        for a, b in self.removed:
            self._before.append(acc)
            acc += b - a
            self._after.append(acc)
        self.removed_total_ms = acc

    # -- construction helpers -------------------------------------------------

    @classmethod
    def from_seconds(cls, removed_s: Iterable[Sequence[float]], duration_s: float | None = None) -> "TimeMap":
        return cls(
            [(s2ms(a), s2ms(b)) for a, b in (list(x)[:2] for x in removed_s or [])],
            None if duration_s is None else s2ms(duration_s),
        )

    @classmethod
    def from_cutlist(cls, cutlist: dict[str, Any]) -> "TimeMap":
        """Build from a filler_cut cutlist.json (`cuts_ms` + summary duration)."""
        dur = (cutlist.get("summary") or {}).get("source_duration_ms")
        return cls(cutlist.get("cuts_ms") or [], dur)

    # -- the map --------------------------------------------------------------

    def map_ms(self, t: float) -> int:
        """old_ms -> new_ms. A t inside a removed span returns the splice point."""
        t = int(round(float(t)))
        if t < 0:
            raise TimeMapError(f"negative timestamp: {t}")
        i = bisect.bisect_right(self._starts, t) - 1
        if i < 0:
            return t
        a, b = self.removed[i]
        if t < b:
            return a - self._before[i]
        return t - self._after[i]

    def classify_ms(self, t: float) -> tuple[str, int]:
        """("removed"|"kept", new_ms) — lets callers WARN instead of trusting a snap."""
        t = int(round(float(t)))
        if t < 0:
            raise TimeMapError(f"negative timestamp: {t}")
        i = bisect.bisect_right(self._starts, t) - 1
        if i >= 0:
            a, b = self.removed[i]
            if t < b:
                return "removed", a - self._before[i]
        return "kept", self.map_ms(t)

    def map_s(self, t: float) -> float:
        return ms2s(self.map_ms(s2ms(t)))

    def remap_pair_ms(self, start: float, end: float, min_len_ms: int = 1) -> tuple[int, int] | None:
        """Map an event. None = fully inside a cut (collapsed) -> caller DROPS it.

        Partially-cut events are clamped to the splice point, so the returned
        span is exactly the part of the event that survived.
        """
        a, b = int(round(float(start))), int(round(float(end)))
        if b < a:
            raise TimeMapError(f"reversed event [{a}, {b}]")
        na, nb = self.map_ms(a), self.map_ms(b)
        if nb - na < min_len_ms:
            return None
        return na, nb

    # -- accounting -----------------------------------------------------------

    def new_duration_ms(self, old_duration_ms: float | None = None) -> int:
        old = self.duration_ms if old_duration_ms is None else int(round(float(old_duration_ms)))
        if old is None:
            raise TimeMapError("no duration known (pass duration_ms to TimeMap or to this call)")
        if self.removed and self.removed[-1][1] > old:
            raise TimeMapError(f"removed {self.removed[-1]} runs past duration {old}ms")
        return old - self.removed_total_ms

    def check_duration(self, old_duration_ms: float, new_duration_ms: float, tol_ms: int = 0) -> None:
        """Raise unless new == old - sum(removed) (within tol_ms)."""
        want = self.new_duration_ms(old_duration_ms)
        got = int(round(float(new_duration_ms)))
        if abs(got - want) > tol_ms:
            raise DurationMismatchError(
                f"new duration {got}ms != {int(round(float(old_duration_ms)))}ms - "
                f"{self.removed_total_ms}ms removed = {want}ms (tol {tol_ms}ms)"
            )

    def kept_spans_ms(self, duration_ms: float | None = None) -> list[tuple[int, int]]:
        """The ffmpeg trim list on the OLD clock: what survives, in order."""
        end = self.duration_ms if duration_ms is None else int(round(float(duration_ms)))
        if end is None:
            raise TimeMapError("kept_spans_ms needs a duration")
        spans: list[tuple[int, int]] = []
        pos = 0
        for a, b in self.removed:
            if a > pos:
                spans.append((pos, min(a, end)))
            pos = max(pos, b)
            if pos >= end:
                break
        if pos < end:
            spans.append((pos, end))
        return [(a, b) for a, b in spans if b > a]

    def splice_points_new_ms(self, include_edges: bool = False) -> list[int]:
        """Junction positions on the NEW clock (punch-in masking, spec §5.5).

        A removal touching 0 or the end of the material is a trim, not a visible
        junction, so those are dropped unless include_edges=True.
        """
        out: list[int] = []
        new_end = None
        if self.duration_ms is not None:
            new_end = self.new_duration_ms()
        for a, b in self.removed:
            p = self.map_ms(a)
            if not include_edges and (p == 0 or (new_end is not None and p >= new_end)):
                continue
            if not out or out[-1] != p:
                out.append(p)
        return out

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return (f"TimeMap(cuts={len(self.removed)}, removed={self.removed_total_ms}ms, "
                f"duration={self.duration_ms})")


# --------------------------------------------------------------------------- #
# words.json field contract
# --------------------------------------------------------------------------- #

# name -> (kind, unit, note). KINDS:
#   nontime      copied as-is
#   objs_pair    [{start,end,...}]  -> remap pair, drop when collapsed
#   objs_scalar  [{start,...}]      -> remap scalar, warn when snapped
#   scalars      [number]           -> remap scalar, dedupe collapsed
#   duration     total length       -> old - removed_total (asserted)
#   offset       ms record, NOT a timestamp -> copied as-is
WORDS_JSON_FIELDS: dict[str, tuple[str, str | None, str]] = {
    "language": ("nontime", None, "str"),
    "source": ("nontime", None, "str"),
    "words": ("objs_pair", "s", "[{start,end,word}] on the cut clock"),
    "segment_starts_ms": ("scalars", "ms", "topic splices only"),
    "total_seconds": ("duration", "s", "sum of kept material"),
    "subtitle_offset_ms": ("offset", "ms", "already baked into words[]"),
    "chapters": ("objs_scalar", "s", "[{start,label}]"),
    "key_takeaways": ("objs_pair", "s", "[{start,end,text}]"),
    "style": ("nontime", None, "resolved style profile"),
}


def _new_report() -> dict[str, Any]:
    return {
        "removed_total_ms": 0,
        "old_total_ms": None,
        "new_total_ms": None,
        "dropped": [],       # events that collapsed into a cut
        "snapped": [],       # scalars that landed inside a cut
        "collapsed": [],     # scalar-list entries that deduped away
        "repaired": 0,       # words the MAP forced the repair to move (a cut artefact)
        "short_in_source": [],    # words already < min_word_ms BEFORE the map (left as-is)
        "overlap_in_source": [],  # pairs already overlapping BEFORE the map (left as-is)
        "unknown_keys": [],
        "warnings": [],
    }


def repair_monotonic_words(words: list[dict[str, Any]], min_word_ms: int = MIN_WORD_MS,
                           affected: set[int] | None = None) -> dict[str, Any]:
    """In-place monotonic repair on ms-valued words. Returns a repair report:
    {"repaired": int, "short_in_source": [...], "overlap_in_source": [...]}.

    Mirror of vtt_words.build_cut_words (vtt_words.py:118-127) — a piecewise map
    can leave start[k] < end[k-1], and a clamped word can end up zero-length.
    Keep in sync with vtt_words if that repair changes.

    ENGINE-FIXME §7.2/1: ONLY words the map actually shortened (`affected`) — plus
    the cascade from them — may be moved. A word that was ALREADY shorter than
    min_word_ms in the SOURCE (transcribe.py rounds to 2 decimals, so sub-80ms and
    even zero-length words are real) is left byte-identical and reported in
    "short_in_source" instead. Flooring it counted as "repaired", which made
    filler_cut.verify_cutlist shout "a cut clipped into speech" on a perfectly
    clean plan and broke empty-map identity. Same split for a pre-existing overlap.
    `affected` = indices into `words` that the map shortened; None/empty = the map
    touched nothing, so nothing may be repaired.
    """
    aff = set() if affected is None else set(affected)
    rep: dict[str, Any] = {"repaired": 0, "short_in_source": [], "overlap_in_source": []}
    moved: set[int] = set()
    for k, w in enumerate(words):
        if w["end"] >= w["start"] + min_word_ms:
            continue
        if k in aff:
            w["end"] = w["start"] + min_word_ms
            rep["repaired"] += 1
            moved.add(k)
        else:
            rep["short_in_source"].append(
                {"index": k, "word": w.get("word"), "len_ms": w["end"] - w["start"]})
    for k in range(1, len(words)):
        if words[k]["start"] >= words[k - 1]["end"]:
            continue
        # a monotone map cannot CREATE an overlap between two words it left alone,
        # so an overlap here is the map's fault only if one of the pair was touched
        if k in aff or (k - 1) in aff or (k - 1) in moved:
            words[k]["start"] = words[k - 1]["end"]
            if words[k]["end"] < words[k]["start"] + min_word_ms:
                words[k]["end"] = words[k]["start"] + min_word_ms
            rep["repaired"] += 1
            moved.add(k)
        else:
            rep["overlap_in_source"].append(
                {"index": k, "word": words[k].get("word"),
                 "overlap_ms": words[k - 1]["end"] - words[k]["start"]})
    return rep


def remap_objs_pair(items: list[dict[str, Any]], tm: TimeMap, *, unit: str = "s",
                    field: str = "items", min_len_ms: int = 1,
                    report: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Remap [{start,end,...}]; collapsed events are DROPPED (see module docstring)."""
    rep = report if report is not None else _new_report()
    out: list[dict[str, Any]] = []
    for i, it in enumerate(items or []):
        if not isinstance(it, dict) or "start" not in it or "end" not in it:
            raise TimeMapError(f"{field}[{i}]: need dict with start/end, got {it!r}")
        a, b = _to_ms(it["start"], unit), _to_ms(it["end"], unit)
        res = tm.remap_pair_ms(a, b, min_len_ms=min_len_ms)
        if res is None:
            rep["dropped"].append({"field": field, "index": i, "old": [a, b],
                                   "why": "fully inside a cut", "item": it})
            continue
        na, nb = res
        new_it = dict(it)
        new_it["start"] = _from_ms(na, unit)
        new_it["end"] = _from_ms(nb, unit)
        if tm.classify_ms(a)[0] == "removed" or tm.classify_ms(b)[0] == "removed":
            rep["snapped"].append({"field": field, "index": i, "old": [a, b],
                                   "new": [na, nb], "why": "clamped to splice point"})
        out.append(new_it)
    return out


def remap_objs_scalar(items: list[dict[str, Any]], tm: TimeMap, *, unit: str = "s",
                      field: str = "items", key: str = "start",
                      dedupe: bool = True,
                      report: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Remap [{start,...}] markers. Entries snapped onto an already-used instant
    are dropped when dedupe=True (two chapters cannot start at the same frame)."""
    rep = report if report is not None else _new_report()
    out: list[dict[str, Any]] = []
    used: set[int] = set()
    for i, it in enumerate(items or []):
        if not isinstance(it, dict) or key not in it:
            raise TimeMapError(f"{field}[{i}]: need dict with {key}, got {it!r}")
        a = _to_ms(it[key], unit)
        state, na = tm.classify_ms(a)
        if state == "removed":
            rep["snapped"].append({"field": field, "index": i, "old": a, "new": na,
                                   "why": "marker was inside a cut, snapped to splice"})
        if dedupe and na in used:
            rep["dropped"].append({"field": field, "index": i, "old": a, "new": na,
                                   "why": "collides with an earlier marker after the cut",
                                   "item": it})
            continue
        used.add(na)
        new_it = dict(it)
        new_it[key] = _from_ms(na, unit)
        out.append(new_it)
    return out


def remap_scalars(values: list[float], tm: TimeMap, *, unit: str = "ms",
                  field: str = "values", dedupe: bool = True,
                  report: dict[str, Any] | None = None) -> list[Any]:
    """Remap a list of instants (segment_starts_ms). Collapsed duplicates are
    deduped — two topic splices that end up on the same frame are one splice."""
    rep = report if report is not None else _new_report()
    out: list[Any] = []
    seen: set[int] = set()
    for i, v in enumerate(values or []):
        a = _to_ms(v, unit)
        state, na = tm.classify_ms(a)
        if state == "removed":
            rep["snapped"].append({"field": field, "index": i, "old": a, "new": na,
                                   "why": "instant was inside a cut, snapped to splice"})
        if dedupe and na in seen:
            rep["collapsed"].append({"field": field, "index": i, "old": a, "new": na})
            continue
        seen.add(na)
        out.append(_from_ms(na, unit))
    return out


def remap_words_payload(data: dict[str, Any], tm: TimeMap, *, strict: bool = True,
                        min_word_ms: int = MIN_WORD_MS,
                        repair: bool = True) -> tuple[dict[str, Any], dict[str, Any]]:
    """Remap a whole words.json payload. Returns (new_payload, report).

    Driven by WORDS_JSON_FIELDS — never by sniffing keys. An unknown key raises
    UnknownTimeFieldError when strict (default); with strict=False it is copied
    and listed in report["unknown_keys"] plus a loud warning.
    """
    if not isinstance(data, dict):
        raise TimeMapError(f"payload must be a dict, got {type(data).__name__}")
    rep = _new_report()
    rep["removed_total_ms"] = tm.removed_total_ms

    unknown = [k for k in data if not k.startswith("_") and k not in WORDS_JSON_FIELDS]
    if unknown:
        if strict:
            raise UnknownTimeFieldError(
                "unknown words.json key(s) " + ", ".join(sorted(unknown))
                + " - declare them in timemap.WORDS_JSON_FIELDS (with a unit) "
                  "instead of letting them pass through unmapped"
            )
        rep["unknown_keys"] = sorted(unknown)
        rep["warnings"].append("WARN unmapped key(s): " + ", ".join(sorted(unknown)))

    out: dict[str, Any] = {}
    for key, value in data.items():
        if key.startswith("_") or key in rep["unknown_keys"]:
            out[key] = value
            continue
        kind, unit, _note = WORDS_JSON_FIELDS[key]
        if kind == "nontime" or kind == "offset":
            out[key] = value
            if kind == "offset" and value and tm.removed_total_ms:
                # ORDER-OF-OPERATIONS trap: this payload's words already carry the
                # shift, so the cutlist boundaries were interpreted on the shifted
                # clock - every boundary decision is off by exactly offset_ms.
                rep["warnings"].append(
                    f"WARN {key}={value} is already baked into words[]: this map ran on "
                    f"SHIFTED times. In gen_words apply the map right after "
                    f"build_cut_words() and subtract the offset AFTER it")
        elif kind == "objs_pair":
            if key == "words":
                ms_words = []
                affected: set[int] = set()
                for i, w in enumerate(value or []):
                    if not isinstance(w, dict) or "start" not in w or "end" not in w:
                        raise TimeMapError(f"words[{i}]: need start/end, got {w!r}")
                    a, b = s2ms(w["start"]), s2ms(w["end"])
                    res = tm.remap_pair_ms(a, b, min_len_ms=1)
                    if res is None:
                        # ENGINE-FIXME §7.2/2: a word that was ALREADY zero-length in
                        # the source (transcribe.py rounds to 2 decimals, so start==end
                        # really happens) was NOT collapsed by the map - dropping it
                        # broke empty-map identity. Only drop what a cut swallowed.
                        if b <= a and tm.classify_ms(a)[0] == "kept":
                            na = nb = tm.map_ms(a)
                        else:
                            rep["dropped"].append({"field": "words", "index": i,
                                                   "old": [a, b],
                                                   "why": "word fully inside a cut",
                                                   "item": w})
                            continue
                    else:
                        na, nb = res
                    if (nb - na) < (b - a):
                        # the map removed material from INSIDE this word: this word,
                        # and only this word, may be repaired below
                        affected.add(len(ms_words))
                    if tm.classify_ms(a)[0] == "removed" or tm.classify_ms(b)[0] == "removed":
                        rep["snapped"].append({"field": "words", "index": i,
                                               "old": [a, b], "new": [na, nb],
                                               "why": "word clamped to splice point"})
                    nw = dict(w)
                    nw["start"], nw["end"] = na, nb
                    ms_words.append(nw)
                if repair:
                    rrep = repair_monotonic_words(ms_words, min_word_ms, affected=affected)
                    rep["repaired"] = rrep["repaired"]
                    rep["short_in_source"] = rrep["short_in_source"]
                    rep["overlap_in_source"] = rrep["overlap_in_source"]
                out[key] = [
                    {**w, "start": ms2s(w["start"]), "end": ms2s(w["end"])} for w in ms_words
                ]
            else:
                mapped = remap_objs_pair(value or [], tm, unit=unit or "s", field=key, report=rep)
                if key == "key_takeaways":
                    for it in mapped:
                        span = s2ms(it["end"]) - s2ms(it["start"])
                        if span < TAKEAWAY_MIN_MS:
                            rep["warnings"].append(
                                f"WARN key_takeaways {it.get('text', '')!r} is {span}ms after the "
                                f"cut (< {TAKEAWAY_MIN_MS}ms fade window) - it will never reach "
                                f"full opacity"
                            )
                out[key] = mapped
        elif kind == "objs_scalar":
            out[key] = remap_objs_scalar(value or [], tm, unit=unit or "s", field=key, report=rep)
        elif kind == "scalars":
            out[key] = remap_scalars(value or [], tm, unit=unit or "ms", field=key, report=rep)
        elif kind == "duration":
            old_ms = _to_ms(value, unit or "s")
            new_ms = tm.new_duration_ms(old_ms)
            # ENGINE-FIXME §7.2/5: this used to be check_duration(old, new_duration_ms(old))
            # - a value compared with itself, i.e. no assertion at all. Cross-check
            # against the INDEPENDENT kept-span sum (different code path).
            kept_ms = sum(b - a for a, b in tm.kept_spans_ms(old_ms))
            tm.check_duration(old_ms, kept_ms)
            rep["old_total_ms"], rep["new_total_ms"] = old_ms, new_ms
            out[key] = _from_ms(new_ms, unit or "s")
        else:  # pragma: no cover - guarded by the table itself
            raise TimeMapError(f"field {key}: unhandled kind {kind!r}")

    if rep["old_total_ms"] is None:
        rep["warnings"].append(
            "WARN payload has no total_seconds - duration accounting was NOT checked"
        )
    if rep["short_in_source"]:
        rep["warnings"].append(
            f"WARN {len(rep['short_in_source'])} word(s) were already shorter than "
            f"{min_word_ms}ms in the SOURCE (left untouched, NOT a cut artefact): "
            + ", ".join(f"{s['word']!r} {s['len_ms']}ms" for s in rep["short_in_source"][:5]))
    if rep["overlap_in_source"]:
        rep["warnings"].append(
            f"WARN {len(rep['overlap_in_source'])} adjacent word pair(s) already OVERLAP in "
            f"the source (left untouched, NOT a cut artefact) - fix the transcript: "
            + ", ".join(f"{s['word']!r} by {s['overlap_ms']}ms"
                        for s in rep["overlap_in_source"][:5]))
    if rep["new_total_ms"] is not None:
        for w in out.get("words") or []:
            if s2ms(w["end"]) > rep["new_total_ms"]:
                rep["warnings"].append(
                    f"WARN word {w.get('word')!r} ends at {s2ms(w['end'])}ms past the new "
                    f"total {rep['new_total_ms']}ms"
                )
                break
    if rep["collapsed"]:
        rep["warnings"].append(
            f"WARN {len(rep['collapsed'])} segment_starts_ms entr(y/ies) collapsed onto an "
            f"earlier splice - fewer topic page breaks than before"
        )
    return out, rep


# --------------------------------------------------------------------------- #
# config-side helpers (the two the integrator must not re-derive by hand)
# --------------------------------------------------------------------------- #

def refine_segments(segments_s: Sequence[Sequence[float]], tm: TimeMap) -> list[list[float]]:
    """SOURCE-clock segments_full minus the cutlist -> a finer kept-span list.

    segments_full is the map's DOMAIN, so it is never remapped: it is REFINED.
    Feed the result to build_cut()/build_cut_words() and word timings come out
    right for free. NOTE for the integrator: each extra span here is also an
    extra segment_starts_ms entry unless that list is built separately from the
    TOPIC splices only (index.tsx breaks a caption page at every entry).
    """
    out: list[list[float]] = []
    for a, b in segments_s:
        a_ms, b_ms = s2ms(a), s2ms(b)
        pos = a_ms
        for ra, rb in tm.removed:
            if rb <= pos or ra >= b_ms:
                continue
            if ra > pos:
                out.append([ms2s(pos), ms2s(min(ra, b_ms))])
            pos = max(pos, rb)
            if pos >= b_ms:
                break
        if pos < b_ms:
            out.append([ms2s(pos), ms2s(b_ms)])
    return [[a, b] for a, b in out if b > a]


def remap_overrides(overrides: list[dict[str, Any]], tm: TimeMap,
                    report: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """cfg overrides[] are CUT-clock {start,end,text} windows (vtt_words.py:112-116).
    Unmapped they delete the wrong words."""
    return remap_objs_pair(overrides or [], tm, unit="s", field="overrides", report=report)


def remap_broll_map(plans: list[dict[str, Any]], tm: TimeMap,
                    report: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """cfg broll_map[]: start/end are CUT clock -> remapped.

    `inpoint` is NOT touched: for real b-roll files it is that file's own clock
    (make_short.py:239-247), and for FACE plans make_short overrides it with
    plan["start"] anyway. A plan whose whole window falls inside cuts is dropped.
    """
    rep = report if report is not None else _new_report()
    out: list[dict[str, Any]] = []
    for i, p in enumerate(plans or []):
        if not isinstance(p, dict) or "start" not in p or "end" not in p:
            raise TimeMapError(f"broll_map[{i}]: need start/end, got {p!r}")
        res = tm.remap_pair_ms(s2ms(p["start"]), s2ms(p["end"]), min_len_ms=1)
        if res is None:
            rep["dropped"].append({"field": "broll_map", "index": i,
                                   "why": "plan window fully inside a cut", "item": p})
            continue
        na, nb = res
        np_ = dict(p)
        np_["start"], np_["end"] = ms2s(na), ms2s(nb)
        out.append(np_)
    return out


def remap_duration_field(value_s: float, tm: TimeMap, start_s: float) -> float:
    """A DURATION anchored at start_s (music_switch_xf, icons[].dur): shrink it by
    whatever was removed inside [start, start+dur), never below 0."""
    a = s2ms(start_s)
    b = a + s2ms(value_s)
    na, nb = tm.map_ms(a), tm.map_ms(b)
    return ms2s(max(0, nb - na))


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


def selftest() -> int:
    global _T_PASS, _T_FAIL
    print("=== timemap --selftest ===")

    # 1. timestamp INSIDE a removed interval -> splice point, both edges equal
    tm = TimeMap([(900, 1500)], duration_ms=3600)
    _check("inside_cut_snaps_to_splice",
           tm.map_ms(1200) == 900 and tm.map_ms(900) == 900 and tm.map_ms(1500) == 900,
           f"900/1200/1500 -> {tm.map_ms(900)}/{tm.map_ms(1200)}/{tm.map_ms(1500)}")
    _check("classify_reports_removed",
           tm.classify_ms(1200) == ("removed", 900) and tm.classify_ms(1600) == ("kept", 1000),
           f"{tm.classify_ms(1200)} / {tm.classify_ms(1600)}")

    # 2. event spanning a cut boundary -> clamped, shortened by the overlap
    span = tm.remap_pair_ms(1450, 1900)
    _check("event_spanning_boundary_clamped", span == (900, 1300), f"1450..1900 -> {span}")
    inside = tm.remap_pair_ms(1000, 1400)
    _check("event_fully_inside_dropped", inside is None, f"1000..1400 -> {inside}")
    across = tm.remap_pair_ms(800, 1600)
    _check("event_across_whole_cut_shortened",
           across == (800, 1000) and (across[1] - across[0]) == (1600 - 800) - 600,
           f"800..1600 -> {across}")

    # 3. duration accounting + kept spans + splice points
    _check("duration_accounting", tm.new_duration_ms() == 3000 and tm.removed_total_ms == 600,
           f"3600 - 600 = {tm.new_duration_ms()}")
    try:
        tm.check_duration(3600, 2999)
        _check("duration_mismatch_raises", False, "no raise on 2999")
    except DurationMismatchError as e:
        _check("duration_mismatch_raises", True, str(e)[:44] + "...")
    _check("kept_spans", tm.kept_spans_ms() == [(0, 900), (1500, 3600)], str(tm.kept_spans_ms()))
    _check("splice_points_new", tm.splice_points_new_ms() == [900], str(tm.splice_points_new_ms()))

    # 4. adjacent + overlapping removals merge into one splice
    tm2 = TimeMap([(300, 400), (400, 500), (450, 700), (2000, 2100)], duration_ms=3000)
    _check("adjacent_intervals_merge", tm2.removed == [(300, 700), (2000, 2100)], str(tm2.removed))
    _check("merged_splice_count", tm2.splice_points_new_ms() == [300, 1600],
           str(tm2.splice_points_new_ms()))
    for bad, why in ([(500, 500)], "empty"), ([(500, 400)], "reversed"), ([(-5, 100)], "negative"):
        try:
            TimeMap(bad)
            _check(f"reject_{why}_interval", False, "no raise")
        except TimeMapError:
            _check(f"reject_{why}_interval", True, str(bad))

    # 5. monotonicity of the whole mapped timeline (dense scan)
    tm3 = TimeMap([(100, 250), (400, 402), (900, 1500), (2600, 2601)], duration_ms=3000)
    prev = -1
    mono = True
    for t in range(0, 3001):
        v = tm3.map_ms(t)
        if v < prev:
            mono = False
            break
        prev = v
    _check("map_is_monotone_non_decreasing", mono, "scanned 0..3000ms")
    _check("kept_spans_sum_equals_new_duration",
           sum(b - a for a, b in tm3.kept_spans_ms()) == tm3.new_duration_ms(),
           f"{sum(b - a for a, b in tm3.kept_spans_ms())} == {tm3.new_duration_ms()}")

    # 6. words.json payload remap from the fixture ON DISK
    fx = FIXTURES / "timemap-payload.json"
    if not fx.exists():
        _check("payload_fixture_present", False, f"missing {fx}")
        return 1
    data = json.loads(fx.read_text(encoding="utf-8"))
    new, rep = remap_words_payload(data, TimeMap([(900, 1500)], duration_ms=3600))
    words = new["words"]
    _check("payload_word_dropped",
           [w["word"] for w in words] == ["Salom", "chekka", "yarim", "keyin", "oxir"],
           str([w["word"] for w in words]))
    _check("payload_clamped_word_repaired",
           words[1] == {"start": 0.85, "end": 0.93, "word": "chekka"}, str(words[1]))
    _check("payload_spanning_word_pushed_by_repair",
           words[2] == {"start": 0.93, "end": 1.3, "word": "yarim"}, str(words[2]))
    _check("payload_words_monotonic",
           all(words[k]["start"] >= words[k - 1]["end"] for k in range(1, len(words)))
           and all(w["end"] > w["start"] for w in words), "no overlap, no zero length")
    _check("payload_total_seconds", new["total_seconds"] == 3.0, str(new["total_seconds"]))
    _check("payload_duration_accounting",
           s2ms(new["total_seconds"]) == s2ms(data["total_seconds"]) - 600,
           f"{rep['old_total_ms']} - {rep['removed_total_ms']} = {rep['new_total_ms']}")
    _check("payload_segment_starts_deduped", new["segment_starts_ms"] == [0, 900, 1400],
           str(new["segment_starts_ms"]) + f" collapsed={len(rep['collapsed'])}")
    _check("payload_offset_not_remapped", new["subtitle_offset_ms"] == 200,
           str(new["subtitle_offset_ms"]))
    _check("payload_offset_ordering_warns",
           any("already baked into words[]" in w for w in rep["warnings"]),
           "loud about the map-before-shift order")
    _check("payload_chapter_snapped",
           [c["start"] for c in new["chapters"]] == [0.0, 0.9]
           and any(s["field"] == "chapters" for s in rep["snapped"]),
           str([c["start"] for c in new["chapters"]]))
    _check("payload_takeaway_collapsed_dropped",
           len(new["key_takeaways"]) == 1 and new["key_takeaways"][0]["start"] == 1.4,
           str(new["key_takeaways"]))
    _check("payload_nontime_untouched",
           new["style"] == data["style"] and new["language"] == "uz" and "_comment" in new,
           "style/language/_comment passed through")

    # 7. unknown key must be LOUD, not silent
    try:
        remap_words_payload({**data, "icons": [{"at": 1.0, "dur": 0.5}]},
                            TimeMap([(900, 1500)], duration_ms=3600))
        _check("unknown_key_raises", False, "no raise for 'icons'")
    except UnknownTimeFieldError as e:
        _check("unknown_key_raises", "icons" in str(e), str(e)[:52] + "...")
    _, rep2 = remap_words_payload({**data, "icons": [{"at": 1.0}]},
                                  TimeMap([(900, 1500)], duration_ms=3600), strict=False)
    _check("unknown_key_warns_when_not_strict",
           rep2["unknown_keys"] == ["icons"] and any("unmapped" in w for w in rep2["warnings"]),
           str(rep2["unknown_keys"]))

    # 8. empty map is an identity (no cuts planned -> nothing must move)
    same, rep3 = remap_words_payload(data, TimeMap([], duration_ms=3600))
    _check("empty_map_is_identity",
           same["words"] == data["words"] and same["total_seconds"] == data["total_seconds"]
           and same["segment_starts_ms"] == data["segment_starts_ms"]
           and not rep3["dropped"] and not rep3["snapped"],
           "words/total/segment_starts byte-identical")

    # 8b. ENGINE-FIXME §7.2/1+2 REGRESSION: a word that was already shorter than
    # MIN_WORD_MS in the SOURCE (or zero-length - transcribe.py rounds to 2
    # decimals) must never be counted as "repaired" and must never be dropped.
    # The false repair made filler_cut.verify_cutlist diagnose "a cut clipped into
    # speech" on a clean plan, so `plan` exited 1 on 352 of 400 fuzz transcripts.
    short_src = {"language": "uz", "total_seconds": 2.4, "words": [
        {"start": 0.0, "end": 0.45, "word": "Bizning"},
        {"start": 0.5, "end": 1.05, "word": "kompaniya"},
        {"start": 1.2, "end": 1.35, "word": "e"},
        {"start": 1.5, "end": 1.55, "word": "juda"},     # 50ms < MIN_WORD_MS
        {"start": 1.75, "end": 1.75, "word": "nol"},     # zero length
        {"start": 1.8, "end": 2.4, "word": "ishlaydi"}]}
    ident, repi = remap_words_payload(short_src, TimeMap([], duration_ms=2400))
    _check("empty_map_identity_with_short_and_zero_words",
           ident["words"] == short_src["words"]
           and ident["total_seconds"] == short_src["total_seconds"]
           and repi["repaired"] == 0 and not repi["dropped"] and not repi["snapped"],
           f"repaired={repi['repaired']} dropped={len(repi['dropped'])} "
           f"words_identical={ident['words'] == short_src['words']}")
    _check("short_source_words_reported_not_repaired",
           [s["word"] for s in repi["short_in_source"]] == ["juda", "nol"]
           and any("already shorter than" in w for w in repi["warnings"]),
           str([(s["word"], s["len_ms"]) for s in repi["short_in_source"]]))
    cutn, repn = remap_words_payload(short_src, TimeMap([(1200, 1350)], duration_ms=2400))
    _check("real_cut_does_not_repair_short_source_words",
           repn["repaired"] == 0
           and [d["item"]["word"] for d in repn["dropped"]] == ["e"]
           and [w["word"] for w in cutn["words"]]
               == ["Bizning", "kompaniya", "juda", "nol", "ishlaydi"]
           and cutn["words"][2] == {"start": 1.35, "end": 1.4, "word": "juda"},
           f"repaired={repn['repaired']} dropped="
           f"{[d['item']['word'] for d in repn['dropped']]} juda={cutn['words'][2]}")
    _check("map_clamped_word_IS_repaired",
           rep["repaired"] == 2 and not rep["short_in_source"],
           f"fixture: repaired={rep['repaired']} (chekka clamped + yarim cascade)")

    # 9. config-side helpers
    tmc = TimeMap([(900, 1500)], duration_ms=3600)
    _check("refine_segments_source_clock",
           refine_segments([[0, 3.6]], tmc) == [[0.0, 0.9], [1.5, 3.6]],
           str(refine_segments([[0, 3.6]], tmc)))
    _check("refine_segments_skips_untouched",
           refine_segments([[2.0, 3.0]], tmc) == [[2.0, 3.0]],
           str(refine_segments([[2.0, 3.0]], tmc)))
    # the surviving y.mp4 plan is what makes the inpoint check non-vacuous: the
    # only plan carrying an inpoint used to be the one the cut DROPPED, so
    # "inpoint never remapped" compared None with None and proved nothing.
    plans = [{"start": 0, "end": 0.9, "file": "FACE"},
             {"start": 1.0, "end": 1.4, "file": "assets/broll/x.mp4", "inpoint": 12.5},
             {"start": 1.6, "end": 2.4, "file": "assets/broll/y.mp4", "inpoint": 7.25},
             {"start": 2.5, "end": 3.6, "file": "FACE"}]
    rp = remap_broll_map(plans, tmc)
    _check("broll_plan_inside_cut_dropped",
           len(rp) == 3 and all(p["file"] != "assets/broll/x.mp4" for p in rp),
           str([[p["start"], p["end"]] for p in rp]))
    _check("broll_last_end_equals_new_total", rp[-1]["end"] == 3.0, str(rp[-1]))
    _check("broll_inpoint_never_remapped",
           [p.get("inpoint") for p in rp] == [None, 7.25, None]
           and (rp[1]["start"], rp[1]["end"]) == (1.0, 1.8),
           f"y.mp4 window {rp[1]['start']}..{rp[1]['end']} remapped, "
           f"inpoint={rp[1].get('inpoint')} untouched")
    ov = remap_overrides([{"start": 1.0, "end": 1.4, "text": "gone"},
                          {"start": 2.0, "end": 2.4, "text": "kept"}], tmc)
    _check("overrides_remapped_and_dropped",
           len(ov) == 1 and ov[0]["start"] == 1.4 and ov[0]["end"] == 1.8, str(ov))
    _check("duration_field_shrinks",
           remap_duration_field(0.8, tmc, start_s=0.8) == 0.2,
           str(remap_duration_field(0.8, tmc, start_s=0.8)))

    print(f"\n=== timemap selftest PASS={_T_PASS} FAIL={_T_FAIL} ===")
    return 1 if _T_FAIL else 0


def _cli() -> int:
    if "--selftest" in sys.argv:
        return selftest()
    if len(sys.argv) < 3:
        print("usage:")
        print("  python scripts/timemap.py --selftest")
        print("  python scripts/timemap.py <cutlist.json> <words.json> [out.json]")
        return 2
    # ENGINE-FIXME §7.2/5: a missing file / malformed JSON used to be a raw traceback
    loaded = []
    for arg in (sys.argv[1], sys.argv[2]):
        p = Path(arg)
        if not p.exists():
            print(f"FAIL: file not found: {p}")
            return 2
        try:
            loaded.append(json.loads(p.read_text(encoding="utf-8")))
        except json.JSONDecodeError as e:
            print(f"FAIL: {p} is not valid JSON: {e}")
            return 2
        except OSError as e:
            print(f"FAIL: cannot read {p}: {e}")
            return 2
    cutlist, payload = loaded
    if not isinstance(cutlist, dict):
        print(f"FAIL: {sys.argv[1]} must be a cutlist object, got "
              f"{type(cutlist).__name__}")
        return 2
    try:
        tm = TimeMap.from_cutlist(cutlist)
        new, rep = remap_words_payload(payload, tm)
    except TimeMapError as e:
        print(f"FAIL: {e}")
        return 1
    print(f"cuts={len(tm.removed)} removed={tm.removed_total_ms}ms "
          f"total {rep['old_total_ms']} -> {rep['new_total_ms']}ms "
          f"words {len(payload.get('words') or [])} -> {len(new.get('words') or [])} "
          f"dropped={len(rep['dropped'])} snapped={len(rep['snapped'])} "
          f"repaired={rep['repaired']}")
    for w in rep["warnings"]:
        print("  " + w)
    if len(sys.argv) > 3:
        Path(sys.argv[3]).write_text(
            json.dumps(new, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"wrote {sys.argv[3]}")
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
