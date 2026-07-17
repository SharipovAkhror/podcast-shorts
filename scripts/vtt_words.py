"""Parse YouTube word-level VTT into an accurate (time, word) stream, and slice it
into cut-clock captions for a montage.

Why: whisper-int8-cpu mangles Uzbek spelling. The podcast's own YouTube captions
(podcast/podcast.uz.vtt) carry correct spelling AND per-word timestamps. This is
the source of truth for subtitles across ALL shorts.

Public API:
  words_in_window(vtt, t0, t1) -> [(full_time, word), ...]
  build_cut_words(vtt, segments, fixups) -> [{start,end,word}, ...] on cut clock
    segments = [(full_start, full_end), ...]  (concatenated in order)

CLI (debug):
  python scripts/vtt_words.py podcast/podcast.uz.vtt 505 556
"""
import re
import sys
from pathlib import Path

CUE_RE = re.compile(
    r'(\d\d):(\d\d):(\d\d\.\d\d\d) --> (\d\d):(\d\d):(\d\d\.\d\d\d)')
TAG_RE = re.compile(r'<(\d\d):(\d\d):(\d\d\.\d\d\d)><c>\s*([^<]+)</c>')


def _t(h, m, s):
    return int(h) * 3600 + int(m) * 60 + float(s)


def parse_words(vtt_path):
    """Yield (time, word) for every word, recovering cue-initial words that
    carry no inline timestamp (they play at the cue start)."""
    lines = Path(vtt_path).read_text(encoding="utf-8").split("\n")
    out = []
    i = 0
    while i < len(lines):
        m = CUE_RE.match(lines[i])
        if not m:
            i += 1
            continue
        cue_start = _t(m.group(1), m.group(2), m.group(3))
        # the tagged line is the first following line containing <c> or <ts>
        tagged = None
        for j in range(i + 1, min(i + 4, len(lines))):
            if "<c>" in lines[j] or re.search(r'<\d\d:', lines[j]):
                tagged = lines[j]
                break
        if tagged is None:
            i += 1
            continue
        # leading words before first timestamp tag -> cue_start
        head = re.split(r'<\d\d:\d\d:\d\d\.\d\d\d>', tagged, maxsplit=1)[0]
        for w in head.split():
            out.append((round(cue_start, 3), w))
        for tm in TAG_RE.finditer(tagged):
            out.append((round(_t(tm.group(1), tm.group(2), tm.group(3)), 3),
                        tm.group(4).strip()))
        i += 1
    # drop rolling duplicates: YouTube repeats trailing words of the previous
    # cue at the head of the next. Remove a word if identical to the previous
    # emitted word AND within 0.6s of it.
    dedup = []
    for t, w in out:
        if dedup and dedup[-1][1] == w and abs(t - dedup[-1][0]) < 0.6:
            continue
        dedup.append((t, w))
    return dedup


def words_in_window(vtt_path, t0, t1):
    return [(t, w) for (t, w) in parse_words(vtt_path) if t0 <= t < t1]


def build_cut_words(vtt_path, segments, fixups=None, money=None, drop=None,
                    overrides=None):
    """segments = [(full_start, full_end), ...] concatenated on the cut clock.
    fixups: dict of literal word replacements (e.g. {'ARP':'ERP'}).
    money: set of words rendered as digit plates (kept as-is, punct stripped).
    drop: list of exact vtt words to delete (YouTube mis-hears, filler).
    overrides: [{start,end,text,money?}] on CUT clock -> replace words whose
    start falls in [start,end) with a single token (for plates the vtt garbled)."""
    fixups = fixups or {}
    money = money or set()
    dropset = set(drop or [])
    allw = parse_words(vtt_path)
    out = []
    cut_off = 0.0
    for (a, b) in segments:
        # clean + drop junk tokens (YouTube ">>" speaker markers, entities)
        seg = []
        for (t, w) in allw:
            if not (a <= t < b):
                continue
            clean = w
            for src, dst in fixups.items():
                clean = clean.replace(src, dst)
            if re.fullmatch(r'(&gt;|&lt;|&amp;|>|<|-)+', clean):
                continue
            if clean in dropset or clean.strip(".,!?:;") in dropset:
                continue
            if clean.strip(".,!?:;") in money:
                clean = clean.strip(".,!?:;")
            # drop consecutive duplicate (YouTube rolling repeats, e.g. "2 2")
            if seg and seg[-1][1] == clean:
                continue
            seg.append((t, clean))
        for k, (t, clean) in enumerate(seg):
            nxt = seg[k + 1][0] - a + cut_off if k + 1 < len(seg) else (b - a + cut_off)
            st = t - a + cut_off
            out.append({"start": round(st, 3), "end": round(min(nxt, st + 1.2), 3),
                        "word": clean})
        cut_off += (b - a)
    # overrides: replace a cut-clock range with a single token (plate fixes)
    for ov in (overrides or []):
        out = [w for w in out if not (ov["start"] <= w["start"] < ov["end"])]
        out.append({"start": round(ov["start"], 3), "end": round(ov["end"], 3),
                    "word": ov["text"]})
    out.sort(key=lambda w: w["start"])
    # monotonic repair
    for k in range(len(out)):
        if out[k]["end"] < out[k]["start"] + 0.08:
            out[k]["end"] = round(out[k]["start"] + 0.08, 3)
    for k in range(1, len(out)):
        if out[k]["start"] < out[k - 1]["end"]:
            out[k]["start"] = out[k - 1]["end"]
            if out[k]["end"] < out[k]["start"] + 0.08:
                out[k]["end"] = round(out[k]["start"] + 0.08, 3)
    return out


SPEAKER_MARK = re.compile(r'^(&gt;|&lt;|>|<)+$')


def speaker_turns(vtt_path, t0=0.0, t1=1e9, min_turn=0.6):
    """Split [t0,t1) into speaker TURNS using the '>>' change-markers YouTube
    puts in the captions at every speaker switch. Returns
    [{'start','end','turn','spk'}] where 'turn' increments at each marker and
    'spk' alternates A/B as a HINT (who is really A vs B is eye-assigned).

    Basis for multi-format (MULTI-FORMAT-PLAN.md): a free, keyless first draft
    of "who is speaking when", refined by eye / later by pyannote.
    """
    words = [(t, w) for (t, w) in parse_words(vtt_path) if t0 <= t < t1]
    turns = []
    cur_start = None
    last_t = t0
    idx = 0
    for (t, w) in words:
        if SPEAKER_MARK.match(w):
            if cur_start is not None and last_t - cur_start >= min_turn:
                turns.append({"start": round(cur_start, 2), "end": round(last_t, 2),
                              "turn": idx})
                idx += 1
            cur_start = t
        else:
            if cur_start is None:
                cur_start = t
            last_t = t
    if cur_start is not None and last_t - cur_start >= min_turn:
        turns.append({"start": round(cur_start, 2), "end": round(last_t, 2), "turn": idx})
    for k, tn in enumerate(turns):
        tn["spk"] = "A" if k % 2 == 0 else "B"  # alternation hint only
    return turns


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "turns":
        vtt = sys.argv[2]
        a = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
        b = float(sys.argv[4]) if len(sys.argv) > 4 else 1e9
        for tn in speaker_turns(vtt, a, b):
            print(f"{tn['start']:8.2f} - {tn['end']:8.2f}  turn {tn['turn']}  ~{tn['spk']}")
    else:
        vtt, t0, t1 = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
        for t, w in words_in_window(vtt, t0, t1):
            print(f"{t:7.2f}  {w}")
