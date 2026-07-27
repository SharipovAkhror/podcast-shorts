#!/usr/bin/env python3
"""BATCH LOCAL "EARS": folder of raw clips -> word timings for filler-cut.

Owner's cost law (AGENTS): expensive models must NOT watch video.
    Gemini      = EYES   (frames, visual, on-screen text)
    THIS SCRIPT = EARS   (words + timings, local, free, offline, unlimited)
    strong model= synthesis on top of both, reading the DIGEST, not the transcript

PROJECT LAW - TIMING ONLY. Uzbek ASR text in this repo is garbage (GOTCHAS R5/S1:
hallucination loops, Azeri/Turkish/Cyrillic bleed). Every record written here
carries "text_quality": "timing-only (uz ASR text unreliable)". Captions ALWAYS
come from podcast.uz.vtt or from manually corrected text. The word strings below
exist only as DETECTOR EVIDENCE for scripts/filler_cut.py (is this token a
filler?) and must never reach a screen.

PIPELINE per clip
  1. ffmpeg  -> build/audio/<stem>.wav        mono, 16 kHz, pcm_s16le
  2. whisper -> build/words/<stem>.json       word-level timestamps + VAD
  3. digest  -> build/words/<stem>-digest.md  what a strong model reads instead

DECODE CONFIG (revised 2026-07-27 on korbor material):
beam_size=5, temperature=[0.0], condition_on_previous_text=False.

The previous default was beam_size=1 (greedy), pinned for reproducibility after
measuring that beam 5 PLUS the default temperature FALLBACK gave 56/72/106/111/116
words across five runs of the same 60 s audio. That diagnosis blamed the wrong
knob: the non-determinism comes from the temperature fallback, not from beam
search. Greedy decoding is what LOOPS - on korbor tg-82 it returned the single
token "ndashin" 53 times (3 unique tokens, avg prob 0.90, the classic repetition
signature), and tg-90 collapsed the same way. A direct beam-5 call on the very
same wav returned 46 unique tokens.
So: beam 5 for a decode that does not loop, temperature pinned at [0.0] for a
decode that is still bit-identical across runs. Both properties at once.
Override with --beam / --temperature only for text experiments.

THREE PAUSE SOURCES, AND WHY IT MATTERS (this is the load-bearing part)
  words[]      gaps between consecutive words (next.start - cur.end). Derivable,
               and DANGEROUS ALONE for two independent reasons, both measured on
               build/osonish-6uZuij/clip-A.mp4 (40 s of real Uzbek):
                 blind - 69 of 83 inter-word gaps are <= 0 ms (83%), because
                         whisper DTW-aligns words contiguously inside a segment;
                 WRONG - 4 of the 7 gaps over 400 ms are NOT pauses at all. The
                         audio there measures -10 to -14 dB mean / -0.1 dB peak
                         (ffmpeg volumedetect) i.e. full-volume speech that the
                         Uzbek ASR simply failed to transcribe. A real pause on
                         the same clip measures -46 dB.
               Consequence, verified end to end: filler_cut.py plan on gaps alone
               chose to cut 19.86-20.18 s, where the audio is -10.0 dB. That cut
               would chop 320 ms out of the middle of an audible word.
  silences[]   standalone Silero-VAD pass (599x realtime, ~6 s per hour). Speech
               absence. It correctly rejected all 4 fake gaps above.
  silences_db[] one extra ffmpeg pass, silencedetect at --silence-db (default
               -30 dB, calibrated on this clip: -35 dB fragments real pauses,
               -25 dB starts flagging loud speech as silence). True low energy,
               with exact boundaries - VAD boundaries are padded by 100 ms.
  pauses[]     the JOIN, and the field a cut planner should actually read: every
               word-gap pause with vad_overlap_ms, db_overlap_ms, confirmed_by[]
               and safe_to_cut. safe_to_cut is true only when dB-silence covers
               most of the gap - the only evidence that removing it cannot clip
               audible speech.
filler_cut.py currently derives pauses from word gaps only, so it cannot see any
of this yet; every field above is additive and ready for it (see COUPLING).

COUPLING WITH scripts/filler_cut.py (owned by another agent RIGHT NOW)
Its load_words() hard-requires "start"/"end" in SECONDS and raises SystemExit
without them (filler_cut.py:229-230), while this task's schema asks for
start_ms/end_ms/w. So each word carries BOTH spellings, exact aliases of one
number: start/end (float seconds, 3 dp) == start_ms/end_ms (int ms) and
word == w. The header also keeps "text"/"language_probability" so
filler_cut.source_shape() classifies this file as "transcribe" - the only shape
it trusts for the silence detector. Nothing here is a lossy transform: ms values
are round(seconds*1000) exactly as timemap.s2ms() computes them.

MODEL: never downloaded. Resolved offline from a local cache; if it is missing
the script prints the exact command for the owner and exits 3.

CLI
  python scripts/transcribe_batch.py inbox/clients/acme
  python scripts/transcribe_batch.py build/osonish-6uZuij --pattern "clip-*.mp4"
  python scripts/transcribe_batch.py a.mp4 b.mp4 --lang ru --force
  python scripts/transcribe_batch.py <dir> --limit 2 --words-dir build/words
Exit codes: 0 all ok / 1 at least one clip failed / 2 bad usage / 3 model missing.
"""
from __future__ import annotations

# Set BEFORE faster_whisper (and therefore huggingface_hub) is imported: this is
# a hard guarantee that no code path can reach the network for a 1.6 GB model.
import os

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
import wave
from collections import Counter
from pathlib import Path
from typing import Any

PROJECT = Path(__file__).resolve().parent.parent
SCRIPTS = PROJECT / "scripts"
FFMPEG = PROJECT / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"

TEXT_QUALITY = "timing-only (uz ASR text unreliable)"
SCHEMA_VERSION = "words-v2"

DEFAULT_MODEL = "large-v3-turbo"
SAMPLE_RATE = 16000
LONG_PAUSE_MS = 400            # CLIENT-CLIPS-SPEC §5.2 threshold
LOW_PROB = 0.30                # measured p10 = 0.325 on real podcast audio
SILENCE_DB = -30.0             # calibrated on clip-A: -35 fragments, -25 over-flags
SILENCE_MIN_S = 0.2            # shortest silence worth reporting
CONFIRM_FRACTION = 0.5         # a source confirms a pause if it covers this much
MEDIA_EXT = (".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi",
             ".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus")

# Model caches searched in order. The turbo model lives inside the WhisperDesk
# app cache on this machine, NOT in the standard HF cache (measured). Passing
# the bare name "large-v3-turbo" against the default cache would try to DOWNLOAD
# 1.6 GB - which is why every root is probed explicitly and offline.
MODEL_ROOTS = [
    os.environ.get("PODCAST_WHISPER_MODELS") or "",
    str(Path.home() / ".whisperdesk" / "models"),
    str(Path.home() / ".cache" / "huggingface" / "hub"),
]

# ---------------------------------------------------------------------------- #
# filler vocabulary: borrowed from filler_cut.py so the digest counts EXACTLY
# what the detector will act on. Import is best-effort on purpose - filler_cut.py
# is being written by another agent right now and must never break this batch.
# ---------------------------------------------------------------------------- #
_FALLBACK_FILLERS: dict[str, dict[str, set[str]]] = {
    "uz": {"hard": {"e", "ee", "eee", "eh", "a", "aa", "aaa", "a-a", "m", "mm",
                    "mmm", "m-m", "hm", "hmm", "xm", "uh", "um", "b-b", "bb"},
           "soft": {"ya'ni", "yani", "xo'sh", "xosh", "demak", "shu", "anaqa",
                    "anaqasi", "mana", "endi"}},
    "ru": {"hard": {"э", "ээ", "эээ", "э-э", "мм", "ммм", "м-м", "а-а", "эм", "мда"},
           "soft": {"ну", "вот", "значит", "типа", "короче", "это", "так"}},
}
_APOSTROPHES = "ʻʼ‘’‛`´ʹʺ′"
_EDGE_PUNCT = ".,!?:;…\"«»()[]{}*–—-"


def _fallback_norm(raw: str) -> str:
    s = (raw or "").strip()
    for ch in _APOSTROPHES:
        s = s.replace(ch, "'")
    return s.strip(_EDGE_PUNCT).lower()


def load_filler_vocab() -> tuple[dict[str, dict[str, set[str]]], Any, str]:
    """(FILLERS, norm_token, source) - filler_cut's own tables when importable."""
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    try:
        import filler_cut  # type: ignore
        return filler_cut.FILLERS, filler_cut.norm_token, "filler_cut.py"
    except Exception as exc:                                  # pragma: no cover
        print(f"NOTE filler vocabulary: using built-in fallback "
              f"({type(exc).__name__}: {exc})", file=sys.stderr)
        return _FALLBACK_FILLERS, _fallback_norm, "built-in fallback"


# ---------------------------------------------------------------------------- #
# model resolution - offline only, never download
# ---------------------------------------------------------------------------- #

def _snapshot_with_weights(repo_dir: Path) -> Path | None:
    if (repo_dir / "model.bin").is_file():
        return repo_dir
    snaps = repo_dir / "snapshots"
    if not snaps.is_dir():
        return None
    for snap in sorted(snaps.iterdir(), key=lambda p: p.name):
        if (snap / "model.bin").is_file():
            return snap
    return None


def resolve_model(name_or_path: str) -> tuple[str, str]:
    """-> (ct2_model_dir, human_note). Exits 3 with an owner command if missing."""
    direct = Path(name_or_path)
    if direct.is_dir():
        snap = _snapshot_with_weights(direct)
        if snap:
            return str(snap), f"explicit path {snap}"
        _die_model(name_or_path, f"{direct} has no model.bin")

    try:
        from faster_whisper.utils import _MODELS
        repo_id = _MODELS.get(name_or_path)
    except Exception:
        repo_id = None
    if not repo_id:
        _die_model(name_or_path, f"'{name_or_path}' is not a known model name "
                                 "and not a directory")

    dir_name = "models--" + repo_id.replace("/", "--")
    tried: list[str] = []
    for root in MODEL_ROOTS:
        if not root:
            continue
        cand = Path(root) / dir_name
        tried.append(str(cand))
        if cand.is_dir():
            snap = _snapshot_with_weights(cand)
            if snap:
                return str(snap), f"{repo_id} from {root}"
    _die_model(name_or_path, "not found in any local cache:\n  - "
               + "\n  - ".join(tried), repo_id=repo_id)
    raise AssertionError("unreachable")


def _die_model(name: str, why: str, repo_id: str | None = None) -> None:
    root = MODEL_ROOTS[1]
    print(f"FAIL model '{name}': {why}", file=sys.stderr)
    print("\nThis script NEVER downloads (project law: no silent 1.6 GB "
          "fetches, offline by design).", file=sys.stderr)
    print("If you want it, owner runs this ONCE (~1.6 GB for large-v3-turbo):",
          file=sys.stderr)
    print(f'\n  set HF_HUB_OFFLINE=0\n'
          f'  python -c "from faster_whisper.utils import download_model; '
          f"download_model('{name}', cache_dir=r'{root}')\"\n", file=sys.stderr)
    if repo_id:
        print(f"(that fills {root}\\models--{repo_id.replace('/', '--')})",
              file=sys.stderr)
    print("Already have it elsewhere? Point at it instead - no download:\n"
          "  --model <full path to the CT2 snapshot folder with model.bin>\n"
          "  or set PODCAST_WHISPER_MODELS=<cache root>", file=sys.stderr)
    sys.exit(3)


# ---------------------------------------------------------------------------- #
# audio
# ---------------------------------------------------------------------------- #

def wav_duration_s(wav: Path) -> float:
    """Exact duration from the WAV header. No ffprobe (GOTCHAS X3)."""
    with wave.open(str(wav), "rb") as fh:
        return fh.getnframes() / float(fh.getframerate())


def extract_wav(src: Path, dst: Path, *, force: bool) -> tuple[float, bool]:
    """-> (duration_s, reused). mono 16 kHz pcm_s16le, metadata stripped."""
    if dst.is_file() and not force and dst.stat().st_mtime >= src.stat().st_mtime:
        try:
            return wav_duration_s(dst), True
        except Exception:
            pass                                   # truncated cache -> re-extract
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = [str(FFMPEG), "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
           "-i", str(src), "-vn", "-map_metadata", "-1",
           "-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le", str(dst)]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                         errors="replace")
    if res.returncode != 0 or not dst.is_file():
        raise RuntimeError(f"ffmpeg failed ({res.returncode}): "
                           f"{(res.stderr or '').strip()[:400]}")
    dur = wav_duration_s(dst)
    if dur <= 0:                    # GOTCHAS X7: exit 0 is not success
        raise RuntimeError(f"extracted wav has zero duration: {dst}")
    return dur, False


def vad_silences(wav: Path) -> tuple[list[dict[str, float]], float, str]:
    """Standalone Silero pass -> (silences, speech_seconds, note).

    Returns the SILENCES between speech chunks (what filler-cut needs), plus
    total speech time. VadOptions defaults are wrong for filler work
    (min_silence_duration_ms=2000, speech_pad_ms=400 -> 2 chunks on 5 min of
    audio); 200/100 is what was measured as usable.
    """
    try:
        from faster_whisper.audio import decode_audio
        from faster_whisper.vad import VadOptions, get_speech_timestamps
        audio = decode_audio(str(wav), sampling_rate=SAMPLE_RATE)
        chunks = get_speech_timestamps(
            audio, VadOptions(min_silence_duration_ms=200, speech_pad_ms=100))
    except Exception as exc:
        return [], 0.0, f"VAD pass unavailable ({type(exc).__name__}: {exc})"

    raw: list[tuple[float, float]] = []
    for ch in chunks:
        a = ch["start"] if isinstance(ch, dict) else ch[0]
        b = ch["end"] if isinstance(ch, dict) else ch[1]
        raw.append((float(a), float(b)))
    # UNIT IS DECIDED ONCE FOR THE WHOLE LIST, not per chunk. The old per-chunk
    # test (`if b > 10_000`) left EARLY chunks — the ones ending inside the
    # first 0.625 s of audio — in samples while converting the rest, so a single
    # such chunk added ~7 800 "seconds" of speech to a 32-second clip. Measured
    # on korbor tg-82/83/86: speech (VAD) 7829 s = 24162% (2026-07-26).
    dur_s = len(audio) / float(SAMPLE_RATE) if len(audio) else 0.0
    max_end = max((b for _, b in raw), default=0.0)
    in_samples = bool(dur_s) and max_end > dur_s * 1.5
    spans: list[tuple[float, float]] = []
    for a, b in raw:
        if in_samples:
            a, b = a / SAMPLE_RATE, b / SAMPLE_RATE
        spans.append((round(a, 3), round(b, 3)))
    spans.sort()
    speech = round(sum(b - a for a, b in spans), 3)
    sil = [{"start": spans[k][1], "end": spans[k + 1][0],
            "start_ms": int(round(spans[k][1] * 1000)),
            "end_ms": int(round(spans[k + 1][0] * 1000))}
           for k in range(len(spans) - 1) if spans[k + 1][0] > spans[k][1]]
    return sil, speech, f"silero-vad min_silence=200ms pad=100ms ({len(spans)} chunks)"


_SIL_START = re.compile(r"silence_start:\s*(-?[0-9.]+)")
_SIL_END = re.compile(r"silence_end:\s*(-?[0-9.]+)")


def db_silences(wav: Path, *, noise_db: float,
                min_s: float) -> tuple[list[dict[str, float]], str]:
    """ffmpeg silencedetect -> true LOW-ENERGY spans. One extra pass, no deps.

    This is the only source that can prove a cut will not clip audible speech:
    whisper word gaps invent pauses where the audio is at -10 dB (measured), and
    Silero answers "is there speech", not "is there sound".
    """
    cmd = [str(FFMPEG), "-nostdin", "-hide_banner", "-i", str(wav),
           "-af", f"silencedetect=noise={noise_db}dB:d={min_s}", "-f", "null", "-"]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                         errors="replace")
    if res.returncode != 0:
        return [], f"silencedetect failed ({res.returncode})"
    log = (res.stderr or "") + (res.stdout or "")
    starts = [float(m) for m in _SIL_START.findall(log)]
    ends = [float(m) for m in _SIL_END.findall(log)]
    out: list[dict[str, float]] = []
    for k, a in enumerate(starts):
        b = ends[k] if k < len(ends) else None      # unterminated = runs to EOF
        if b is None or b <= a:
            continue
        out.append({"start": round(a, 3), "end": round(b, 3),
                    "start_ms": int(round(a * 1000)),
                    "end_ms": int(round(b * 1000))})
    out.sort(key=lambda s: s["start_ms"])
    return out, f"ffmpeg silencedetect noise={noise_db}dB d={min_s}s ({len(out)} spans)"


def _overlap_ms(a: int, b: int, spans: list[dict[str, float]]) -> int:
    return sum(max(0, min(b, int(s["end_ms"])) - max(a, int(s["start_ms"])))
               for s in spans)


def join_pauses(words: list[dict[str, Any]], sil_vad: list[dict[str, float]],
                sil_db: list[dict[str, float]], *,
                threshold_ms: int) -> list[dict[str, Any]]:
    """Word-gap pauses cross-checked against both silence sources.

    safe_to_cut = dB-silence covers >= CONFIRM_FRACTION of the gap. A planner
    that ignores this WILL cut into speech: measured on clip-A, 4 of 7 gaps over
    400 ms had no silence under them at all.
    """
    out: list[dict[str, Any]] = []
    for k in range(len(words) - 1):
        a, b = int(words[k]["end_ms"]), int(words[k + 1]["start_ms"])
        if b - a <= threshold_ms:
            continue
        span = b - a
        vad = _overlap_ms(a, b, sil_vad)
        dbo = _overlap_ms(a, b, sil_db)
        need = span * CONFIRM_FRACTION
        by = [n for n, v in (("vad", vad), ("db", dbo)) if v >= need]
        # The provably safe range: the largest dB-silent stretch INSIDE the gap.
        # A planner should cut this, not the whole gap - on clip-A the gap
        # 14.94-16.58 is 1640 ms but only 800 ms of it is actually silent, so
        # removing the gap would clip 840 ms of audible content.
        inter = sorted(((max(a, int(s["start_ms"])), min(b, int(s["end_ms"])))
                        for s in sil_db
                        if min(b, int(s["end_ms"])) > max(a, int(s["start_ms"]))),
                       key=lambda x: x[1] - x[0], reverse=True)
        cut = ({"start_ms": inter[0][0], "end_ms": inter[0][1],
                "dur_ms": inter[0][1] - inter[0][0],
                "start": round(inter[0][0] / 1000.0, 3),
                "end": round(inter[0][1] / 1000.0, 3)} if inter else None)
        out.append({
            "start": round(a / 1000.0, 3), "end": round(b / 1000.0, 3),
            "start_ms": a, "end_ms": b, "dur_ms": span,
            "after_word": words[k]["w"], "before_word": words[k + 1]["w"],
            "vad_overlap_ms": vad, "db_overlap_ms": dbo,
            "confirmed_by": by,
            "safe_to_cut": "db" in by,
            "cuttable": cut,
        })
    return out


# ---------------------------------------------------------------------------- #
# transcribe one clip
# ---------------------------------------------------------------------------- #

def transcribe_clip(model: Any, wav: Path, *, lang: str, duration_s: float,
                    beam: int, temperature: list[float], cond_prev: bool,
                    noise_db: float = SILENCE_DB) -> tuple[dict[str, Any], float]:
    t0 = time.perf_counter()
    segments, info = model.transcribe(
        str(wav),
        language=lang,
        word_timestamps=True,
        vad_filter=True,
        beam_size=beam,
        temperature=temperature,
        condition_on_previous_text=cond_prev,
    )
    words: list[dict[str, Any]] = []
    segs: list[dict[str, Any]] = []
    text_parts: list[str] = []
    for seg in segments:                      # generator: this is the real work
        text_parts.append((seg.text or "").strip())
        segs.append({
            "id": seg.id,
            "start": round(seg.start, 3), "end": round(seg.end, 3),
            "start_ms": int(round(seg.start * 1000)),
            "end_ms": int(round(seg.end * 1000)),
            "no_speech_prob": round(float(seg.no_speech_prob), 4),
            "avg_logprob": round(float(seg.avg_logprob), 4),
            "compression_ratio": round(float(seg.compression_ratio), 4),
            "temperature": seg.temperature,
        })
        for w in seg.words or []:
            a, b = round(float(w.start), 3), round(float(w.end), 3)
            tok = (w.word or "").strip()
            p = round(float(w.probability), 4)
            words.append({
                # aliases, not transforms: filler_cut.load_words() needs
                # start/end in SECONDS, this task's schema needs *_ms and w.
                "w": tok, "word": tok,
                "start": a, "end": b,
                "start_ms": int(round(a * 1000)), "end_ms": int(round(b * 1000)),
                "prob": p, "probability": p,
            })
    wall = time.perf_counter() - t0
    words.sort(key=lambda x: (x["start_ms"], x["end_ms"]))

    sil, speech_vad, vad_note = vad_silences(wav)
    sil_db, db_note = db_silences(wav, noise_db=noise_db, min_s=SILENCE_MIN_S)
    pauses = join_pauses(words, sil, sil_db, threshold_ms=LONG_PAUSE_MS)
    gaps = [words[k + 1]["start_ms"] - words[k]["end_ms"]
            for k in range(len(words) - 1)]
    dur_ms = int(round(duration_s * 1000))

    rec: dict[str, Any] = {
        # ---- header: read this before touching anything below ----
        "text_quality": TEXT_QUALITY,
        "schema": SCHEMA_VERSION,
        "produced_by": "scripts/transcribe_batch.py",
        "caption_source_law": "captions come from podcast.uz.vtt / manual text, "
                              "NEVER from words[].w (GOTCHAS R5)",
        "source_audio": wav.name,
        "duration": round(duration_s, 3),
        "duration_ms": dur_ms,
        "language": info.language,
        "language_probability": round(float(info.language_probability), 3),
        "duration_after_vad": round(float(getattr(info, "duration_after_vad",
                                                  0.0) or 0.0), 3),
        "decode": {"model": getattr(model, "_ps_model_note", "?"),
                   "beam_size": beam, "temperature": temperature,
                   "condition_on_previous_text": cond_prev,
                   "vad_filter": True, "word_timestamps": True,
                   "deterministic": beam == 1 and temperature == [0.0]
                                    and not cond_prev},
        "text": " ".join(p for p in text_parts if p),   # DO NOT DISPLAY
        "words": words,
        "segments": segs,
        # Pause evidence. Word gaps alone are 83% zeros AND invent pauses on loud
        # audio - read pauses[] / safe_to_cut, not raw gaps (module docstring).
        "silences": sil,
        "silences_db": sil_db,
        "pauses": pauses,
        "pause_sources": {"vad": vad_note, "db": db_note,
                          "gap_threshold_ms": LONG_PAUSE_MS,
                          "confirm_fraction": CONFIRM_FRACTION},
        "stats": {
            "words": len(words),
            "speech_seconds_vad": speech_vad,
            "silence_seconds_vad": round(max(0.0, duration_s - speech_vad), 3),
            "gaps_total": len(gaps),
            "gaps_zero": sum(1 for g in gaps if g <= 0),
            "gaps_over_400ms": sum(1 for g in gaps if g > LONG_PAUSE_MS),
            "gap_max_ms": max(gaps) if gaps else 0,
            "long_pauses_vad": sum(1 for s in sil
                                   if s["end_ms"] - s["start_ms"] > LONG_PAUSE_MS),
            "long_pauses_db": sum(1 for s in sil_db
                                  if s["end_ms"] - s["start_ms"] > LONG_PAUSE_MS),
            "pauses_from_gaps": len(pauses),
            "pauses_safe_to_cut": sum(1 for p in pauses if p["safe_to_cut"]),
            "pauses_unconfirmed": sum(1 for p in pauses if not p["confirmed_by"]),
            "wpm": round(len(words) / (duration_s / 60.0), 1) if duration_s else 0.0,
            "wpm_speech": (round(len(words) / (speech_vad / 60.0), 1)
                           if speech_vad else None),
            "low_confidence_words": sum(1 for w in words if w["prob"] < LOW_PROB),
            "realtime_factor": round(duration_s / wall, 2) if wall else None,
            "transcribe_wall_s": round(wall, 2),
        },
    }
    return rec, wall


# ---------------------------------------------------------------------------- #
# digest - the file a strong model is allowed to read (cost law)
# ---------------------------------------------------------------------------- #

def repetition_loops(words: list[dict[str, Any]], norm: Any) -> list[tuple[str, int]]:
    """Runs of >2 identical adjacent tokens = whisper hallucination loop
    ("nechpul da" x4, measured). These are FAKE repetitions with fake timings and
    would false-trigger filler_cut's stutter detector."""
    loops: list[tuple[str, int]] = []
    run, prev = 1, None
    for w in words:
        t = norm(w["w"])
        if t and t == prev:
            run += 1
        else:
            if prev and run > 2:
                loops.append((prev, run))
            run, prev = 1, t
    if prev and run > 2:
        loops.append((prev, run))
    return sorted(loops, key=lambda x: -x[1])


def write_digest(rec: dict[str, Any], dst: Path, *, clip: str, lang: str,
                 fillers: dict[str, dict[str, set[str]]], norm: Any,
                 vocab_src: str) -> dict[str, Any]:
    st = rec["stats"]
    words = rec["words"]
    pack = fillers.get(lang) or {}
    hard = {norm(x) for x in (pack.get("hard") or set())}
    soft = {norm(x) for x in (pack.get("soft") or set())}

    counts: Counter[str] = Counter()
    seconds: dict[str, float] = {}
    for w in words:
        t = norm(w["w"])
        if t and (t in hard or t in soft):
            counts[t] += 1
            seconds[t] = seconds.get(t, 0.0) + (w["end_ms"] - w["start_ms"]) / 1000.0
    top = counts.most_common(12)
    loops = repetition_loops(words, norm)

    dur = rec["duration"]
    speech = st["speech_seconds_vad"]
    pct = (100.0 * speech / dur) if dur else 0.0
    hard_n = sum(n for t, n in counts.items() if t in hard)
    soft_n = sum(n for t, n in counts.items() if t in soft)
    hard_s = sum(v for t, v in seconds.items() if t in hard)

    L: list[str] = []
    L.append(f"# {clip} - ASR digest (TIMINGS ONLY)")
    L.append("")
    L.append(f"> **text_quality: {TEXT_QUALITY}**")
    L.append("> Do NOT put any word from this pass on screen. Captions come from")
    L.append("> `podcast.uz.vtt` / corrected text (GOTCHAS R5, S1). This digest")
    L.append("> exists so a strong model never reads the full transcript.")
    L.append("")
    L.append("## Timeline")
    L.append("")
    L.append("| metric | value |")
    L.append("|---|---|")
    L.append(f"| duration | {dur:.2f} s |")
    L.append(f"| speech (VAD) | {speech:.2f} s ({pct:.0f}%) |")
    L.append(f"| silence (VAD) | {st['silence_seconds_vad']:.2f} s "
             f"({100.0 - pct:.0f}%) |")
    L.append(f"| long pauses > {LONG_PAUSE_MS} ms (whisper word gaps) | "
             f"{st['pauses_from_gaps']} |")
    L.append(f"| ... of those SAFE to cut (dB-silence confirms) | "
             f"**{st['pauses_safe_to_cut']}** |")
    L.append(f"| ... of those with NO silence under them at all | "
             f"{st['pauses_unconfirmed']} |")
    L.append(f"| long pauses > {LONG_PAUSE_MS} ms (Silero VAD) | "
             f"{st['long_pauses_vad']} |")
    L.append(f"| long pauses > {LONG_PAUSE_MS} ms (dB silence) | "
             f"{st['long_pauses_db']} |")
    L.append(f"| words | {st['words']} |")
    L.append(f"| words / min (wall) | {st['wpm']} |")
    L.append(f"| words / min (speech only) | {st['wpm_speech']} |")
    L.append(f"| language | {rec['language']} (p={rec['language_probability']}) |")
    L.append(f"| realtime factor | {st['realtime_factor']}x "
             f"({st['transcribe_wall_s']} s wall) |")
    L.append("")
    if st["gaps_total"]:
        L.append(f"Word-gap blindness check: {st['gaps_zero']}/{st['gaps_total']} "
                 f"inter-word gaps are <= 0 ms "
                 f"({100.0 * st['gaps_zero'] / st['gaps_total']:.0f}%), "
                 f"max gap {st['gap_max_ms']} ms - whisper aligns words "
                 "contiguously inside a segment.")
        L.append("")
    bad = [p for p in rec["pauses"] if not p["safe_to_cut"]]
    if bad:
        L.append(f"## PAUSE TRUST - {len(bad)} of {st['pauses_from_gaps']} "
                 "gap-pauses are NOT safe to cut")
        L.append("")
        L.append("A word gap is not a pause. Uzbek ASR drops words, leaving a gap "
                 "on top of full-volume speech; cutting one clips a word in half.")
        L.append("")
        L.append("| gap | ms | VAD | dB | confirmed_by | safe | cuttable range |")
        L.append("|---|---|---|---|---|---|---|")
        for p in rec["pauses"]:
            c = p["cuttable"]
            rng = (f"{c['start']:.2f}-{c['end']:.2f} ({c['dur_ms']} ms)"
                   if c else "-")
            L.append(f"| {p['start']:.2f}-{p['end']:.2f} | {p['dur_ms']} "
                     f"| {p['vad_overlap_ms']} | {p['db_overlap_ms']} "
                     f"| {','.join(p['confirmed_by']) or '-'} "
                     f"| {'YES' if p['safe_to_cut'] else 'NO'} | {rng} |")
        L.append("")
        L.append("Cut the **cuttable range**, never the whole gap - that column is "
                 "the largest dB-silent stretch inside the gap, the only part "
                 "provably free of audible speech. `pauses[]` in the json carries "
                 "the same fields; `silences_db[]` has every boundary.")
        L.append("")
    L.append(f"## Filler candidates (vocabulary from {vocab_src})")
    L.append("")
    if top:
        L.append("| token | count | tier | total s |")
        L.append("|---|---|---|---|")
        for t, n in top:
            L.append(f"| `{t}` | {n} | {'HARD' if t in hard else 'soft'} "
                     f"| {seconds.get(t, 0.0):.2f} |")
        L.append("")
        L.append(f"HARD (non-lexical, auto-cuttable): {hard_n} hits, "
                 f"~{hard_s:.2f} s. soft (discourse markers, PROPOSED only - "
                 f"cutting every one deletes meaning): {soft_n} hits.")
    else:
        L.append("None of the stop-list tokens appeared. On non-speech or "
                 "non-Uzbek input this is expected.")
    L.append("")
    L.append("## Honesty flags")
    L.append("")
    L.append(f"- low-confidence words (prob < {LOW_PROB}): "
             f"{st['low_confidence_words']} / {st['words']}")
    if loops:
        L.append(f"- **hallucination loops: {len(loops)}** "
                 + ", ".join(f"`{t}` x{n}" for t, n in loops[:5])
                 + " - fake adjacent repetitions with fake timings; do NOT let "
                   "the stutter detector cut these.")
    else:
        L.append("- hallucination loops (>2 identical adjacent tokens): none")
    if not rec["decode"]["deterministic"]:
        L.append("- **decode was NOT deterministic** (beam/temperature "
                 "overridden) - this cutlist cannot be re-derived.")
    temps = sorted({s["temperature"] for s in rec["segments"]})
    if temps and any(t and t > 0 for t in temps):
        L.append(f"- temperature fallback fired: {temps} - sampling was random, "
                 "output is not reproducible.")
    L.append("")
    L.append("## Next step")
    L.append("")
    L.append(f"    python scripts/filler_cut.py plan --words "
             f"build/words/{clip}.json --lang {lang} --id {clip} \\")
    L.append(f"        --duration-ms {rec['duration_ms']}")
    L.append("")
    L.append("`--duration-ms` matters: without it the planner estimates the clip "
             f"from the last word end ({words[-1]['end'] if words else 0:.2f} s "
             f"vs the real {rec['duration']:.2f} s) and its removed-percentage is "
             "wrong. No ffprobe in this ffmpeg build (GOTCHAS X3) - the number "
             "above comes from the WAV header.")
    L.append("")
    dst.write_text("\n".join(L), encoding="utf-8")
    return {"top_fillers": top, "hard_hits": hard_n, "soft_hits": soft_n,
            "loops": len(loops)}


# ---------------------------------------------------------------------------- #
# batch
# ---------------------------------------------------------------------------- #

def collect_inputs(targets: list[str], pattern: str | None) -> list[Path]:
    out: list[Path] = []
    for t in targets:
        p = Path(t)
        if not p.is_absolute():
            p = (Path.cwd() / p) if (Path.cwd() / p).exists() else (PROJECT / p)
        if p.is_file():
            out.append(p)
        elif p.is_dir():
            found = (sorted(p.glob(pattern)) if pattern
                     else sorted(q for q in p.iterdir()
                                 if q.is_file() and q.suffix.lower() in MEDIA_EXT))
            if not found:
                print(f"WARN no media in {p} (pattern={pattern or 'default'})",
                      file=sys.stderr)
            out.extend(found)
        else:
            print(f"WARN not found: {t}", file=sys.stderr)
    seen: set[str] = set()
    uniq: list[Path] = []
    for p in out:
        k = str(p.resolve()).lower()
        if k not in seen and p.suffix.lower() in MEDIA_EXT:
            seen.add(k)
            uniq.append(p)
    return uniq


def fmt_table(rows: list[list[str]], head: list[str]) -> str:
    cols = len(head)
    w = [len(h) for h in head]
    for r in rows:
        for i in range(cols):
            w[i] = max(w[i], len(r[i]))
    line = "  ".join(h.ljust(w[i]) for i, h in enumerate(head))
    sep = "  ".join("-" * w[i] for i in range(cols))
    body = ["  ".join(r[i].ljust(w[i]) for i in range(cols)) for r in rows]
    return "\n".join([line, sep, *body])


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Batch local whisper EARS: clips -> word timings + digest.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="ASR text is TIMING-ONLY. Captions never come from this output.")
    ap.add_argument("targets", nargs="+", help="folders and/or media files")
    ap.add_argument("--pattern", default=None,
                    help='glob inside a folder, e.g. "clip-*.mp4"')
    ap.add_argument("--lang", default="uz", choices=["uz", "ru"],
                    help="ASR language (default uz)")
    ap.add_argument("--model", default=DEFAULT_MODEL,
                    help=f"model name or CT2 folder (default {DEFAULT_MODEL})")
    ap.add_argument("--device", default="cpu", choices=["cpu", "cuda"],
                    help="default cpu: cuda needs cublas64_12.dll which is "
                         "absent on this machine (measured)")
    ap.add_argument("--compute-type", default=None,
                    help="default int8 on cpu / float16 on cuda")
    ap.add_argument("--audio-dir", default="build/audio")
    ap.add_argument("--words-dir", default="build/words")
    ap.add_argument("--force", action="store_true",
                    help="re-transcribe clips that already have a words json")
    ap.add_argument("--limit", type=int, default=0, help="first N clips only")
    ap.add_argument("--beam", type=int, default=5,
                    help="5 by default: greedy (beam=1) LOOPS on this material - "
                         "tg-82 came back as 'ndashin' x53. Set 1 for bit-exact reruns.")
    ap.add_argument("--temperature", type=float, nargs="*",
                    default=[0.0, 0.2, 0.4, 0.6, 0.8, 1.0],
                    help="temperature FALLBACK is whisper's own anti-degeneracy net. "
                         "Pinning it to a single 0.0 disabled the net: korbor tg-82 "
                         "came back as 51 Tibetan glyphs. Pass a single value only "
                         "for bit-exact reruns, and check the text afterwards.")
    ap.add_argument("--condition-on-previous-text", action="store_true",
                    help="off by default (leaks hallucinations across segments)")
    ap.add_argument("--silence-db", type=float, default=SILENCE_DB,
                    help=f"silencedetect threshold (default {SILENCE_DB} dB; "
                         "-35 fragments real pauses, -25 flags loud speech)")
    ap.add_argument("--audio-only", action="store_true",
                    help="extract wavs and stop (no ASR)")
    args = ap.parse_args()

    if not FFMPEG.is_file():
        print(f"FAIL ffmpeg not found: {FFMPEG}", file=sys.stderr)
        return 2
    clips = collect_inputs(args.targets, args.pattern)
    if not clips:
        print("FAIL no input clips resolved", file=sys.stderr)
        return 2
    if args.limit:
        clips = clips[:args.limit]

    audio_dir = Path(args.audio_dir)
    words_dir = Path(args.words_dir)
    if not audio_dir.is_absolute():
        audio_dir = PROJECT / audio_dir
    if not words_dir.is_absolute():
        words_dir = PROJECT / words_dir
    audio_dir.mkdir(parents=True, exist_ok=True)
    words_dir.mkdir(parents=True, exist_ok=True)

    todo = [c for c in clips
            if args.force or not (words_dir / f"{c.stem}.json").is_file()]
    skipped = [c for c in clips if c not in todo]
    print(f"EARS batch: {len(clips)} clip(s), {len(todo)} to do, "
          f"{len(skipped)} already transcribed (--force to redo)",
          file=sys.stderr)
    for c in skipped:
        print(f"  skip {c.stem} -> {words_dir / (c.stem + '.json')} exists",
              file=sys.stderr)

    model = None
    model_note = ""
    fillers, norm, vocab_src = load_filler_vocab()
    rows: list[list[str]] = []
    failed = 0
    t_batch = time.perf_counter()
    total_audio = 0.0
    total_asr = 0.0

    for n, clip in enumerate(todo, 1):
        stem = clip.stem
        print(f"\n[{n}/{len(todo)}] {clip.name}", file=sys.stderr)
        try:
            wav = audio_dir / f"{stem}.wav"
            t0 = time.perf_counter()
            dur, reused = extract_wav(clip, wav, force=args.force)
            print(f"  wav {'reused' if reused else 'extracted'} {dur:.2f}s "
                  f"({time.perf_counter() - t0:.2f}s) -> {wav.name}",
                  file=sys.stderr)
            if args.audio_only:
                rows.append([stem, f"{dur:.1f}", "-", "-", "-", "-", "audio-only"])
                total_audio += dur
                continue

            if model is None:                       # lazy: --audio-only needs none
                path, model_note = resolve_model(args.model)
                ctype = args.compute_type or ("float16" if args.device == "cuda"
                                              else "int8")
                print(f"  loading model ({model_note}, {args.device}/{ctype})",
                      file=sys.stderr)
                t1 = time.perf_counter()
                from faster_whisper import WhisperModel
                model = WhisperModel(path, device=args.device,
                                     compute_type=ctype, local_files_only=True)
                model._ps_model_note = f"{args.model} [{ctype}/{args.device}]"
                print(f"  model ready in {time.perf_counter() - t1:.2f}s",
                      file=sys.stderr)

            rec, wall = transcribe_clip(
                model, wav, lang=args.lang, duration_s=dur, beam=args.beam,
                temperature=list(args.temperature),
                cond_prev=args.condition_on_previous_text,
                noise_db=args.silence_db)
            rec["source_clip"] = clip.name
            st = rec["stats"]
            out_json = words_dir / f"{stem}.json"
            out_json.write_text(json.dumps(rec, ensure_ascii=False, indent=1),
                                encoding="utf-8")
            dig = write_digest(rec, words_dir / f"{stem}-digest.md", clip=stem,
                               lang=args.lang, fillers=fillers, norm=norm,
                               vocab_src=vocab_src)
            print(f"  {st['words']} words, {st['wpm']} wpm, "
                  f"{st['pauses_from_gaps']} gap-pauses "
                  f"({st['pauses_safe_to_cut']} safe to cut), "
                  f"{dig['hard_hits']} hard fillers, RTF {st['realtime_factor']}x",
                  file=sys.stderr)
            if st["pauses_from_gaps"] and not st["pauses_safe_to_cut"]:
                print("  WARN no gap-pause is confirmed by silence - on this clip "
                      "a gap-based silence cut would clip speech", file=sys.stderr)
            print(f"  -> {out_json.name} + {stem}-digest.md", file=sys.stderr)
            total_audio += dur
            total_asr += wall
            rows.append([stem, f"{dur:.1f}", str(st["words"]), str(st["wpm"]),
                         f"{st['pauses_safe_to_cut']}/{st['pauses_from_gaps']}",
                         f"{st['realtime_factor']}x",
                         "ok" if st["words"] else "ok (no speech)"])
        except SystemExit:
            raise
        except Exception as exc:
            failed += 1
            print(f"  FAIL {type(exc).__name__}: {exc}", file=sys.stderr)
            if args.device == "cuda" and "cublas" in str(exc).lower():
                print("  HINT: GPU has no CUDA 12 runtime on this machine. "
                      "Re-run with --device cpu (default).", file=sys.stderr)
            rows.append([stem, "-", "-", "-", "-", "-",
                         f"FAIL {type(exc).__name__}"])

    wall = time.perf_counter() - t_batch
    head = ["clip", "dur_s", "words", "wpm", f"safe/gap-pauses>{LONG_PAUSE_MS}ms",
            "rtf", "status"]
    print("\n=== SUMMARY ===")
    if rows:
        print(fmt_table(rows, head))
    print(f"\ntext_quality: {TEXT_QUALITY} - timings only, never captions.")
    print(f"audio processed {total_audio:.1f}s in {wall:.1f}s wall "
          f"(ASR {total_asr:.1f}s, batch RTF "
          f"{total_audio / total_asr:.2f}x)" if total_asr else
          f"audio processed {total_audio:.1f}s in {wall:.1f}s wall")
    print(f"words: {words_dir}   audio: {audio_dir}")
    if model_note:
        print(f"model: {model_note} (offline, nothing downloaded)")
    if failed:
        print(f"{failed} clip(s) FAILED", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
