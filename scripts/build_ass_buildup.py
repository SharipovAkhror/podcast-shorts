"""Субтитры со СБОРКОЙ: по словам, ключевые — по буквам.

Спокойная палитра (тёплый белый + soft gold). Иерархия size/weight.

  python scripts/build_ass_buildup.py aligned.json out.ass --start S --end E
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

SOFT_GOLD = "&H004AC8E8"  # #E8C84A
SOFT_WHITE = "&H00F2F0EB"
OUTLINE = "&H001A1410"

NUMBER_RE = re.compile(r"\d")
# letter-build these fully
LETTER_RE = re.compile(
    r"(?i)^(\d|75|1500|million|mln|so['’]?m|dollar|token|"
    r"ekspert|chatgpt|pichoq|oshpaz|operator|xarajat)$"
)
KEY_RE = re.compile(
    r"(?i)(\d|million|mln|so['’]?m|dollar|token|operator|"
    r"sun['’]?iy|intellekt|\bai\b|elektr|xarajat|ekspert|"
    r"chatgpt|pichoq|oshpaz|mutaxassis|call|center|oyiga|oyda)"
)

FONTSIZE = 76


def fmt_time(t: float) -> str:
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h:d}:{m:02d}:{s:05.2f}"


def group_bursts(words: list[dict], max_words: int = 3) -> list[list[dict]]:
    bursts, buf = [], []
    for w in words:
        buf.append(w)
        if len(buf) >= max_words or w["word"].endswith((".", ",", "?", "!", "…")):
            bursts.append(buf)
            buf = []
    if buf:
        bursts.append(buf)
    return bursts


def ass_escape(t: str) -> str:
    return t.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")


def letter_karaoke(word: str, duration_s: float, fs: int, color: str) -> str:
    r"""ASS karaoke \k per character — word builds letter by letter."""
    chars = list(word)
    if not chars:
        return ""
    # total centiseconds
    total_cs = max(len(chars) * 4, int(duration_s * 100))
    per = max(3, total_cs // len(chars))
    parts = []
    for ch in chars:
        if ch == " ":
            parts.append(rf"{{\k{per}}} ")
        else:
            parts.append(rf"{{\k{per}}}{ass_escape(ch)}")
    return rf"{{\fnMontserrat Black\fs{fs}\c{color}&}}" + "".join(parts)


HOST_SILVER = "&H00D6CFC9"  # прохладное серебро для голоса ведущего


def word_factor(text: str) -> float:
    """Множитель кегля слова (для расчёта ширины строки)."""
    if text.startswith("~"):
        return 0.86
    if LETTER_RE.search(text) or NUMBER_RE.search(text):
        return 1.35
    if KEY_RE.search(text):
        return 1.18
    return 1.0


def burst_scale(words: list[dict]) -> float:
    """Единый масштаб пачки: строка ОБЯЗАНА влезть в 960px одной строкой."""
    width = sum((len(w["word"].lstrip("~")) + 1) * word_factor(w["word"]) * 0.58 * FONTSIZE
                for w in words)
    return min(1.0, 960.0 / max(1.0, width))


def style_word(text: str, is_new: bool, duration_s: float = 0.25, scale: float = 1.0) -> str:
    """Style one word; if is_new and KEY/LETTER → letter build or strong."""
    fs = round(FONTSIZE * scale)
    body_reset = rf"{{\fnMontserrat ExtraBold\fs{fs}\c{SOFT_WHITE}&\i0}}"
    if text.startswith("~"):
        # реплика ВЕДУЩЕГО: мельче, курсив, серебро — другой голос виден глазами
        clean = text.lstrip("~")
        small = round(fs * 0.86)
        pop = r"\fscx90\fscy90\t(0,70,\fscx100\fscy100)" if is_new else ""
        return (
            rf"{{\fnMontserrat ExtraBold\i1\fs{small}\c{HOST_SILVER}&{pop}}}"
            + ass_escape(clean)
            + body_reset
        )
    clean = text
    if LETTER_RE.search(clean) or NUMBER_RE.search(clean):
        big = round(fs * 1.35)
        if is_new:
            return letter_karaoke(clean, max(0.2, duration_s), big, SOFT_GOLD) + body_reset
        return rf"{{\fnMontserrat Black\fs{big}\c{SOFT_GOLD}&}}{ass_escape(clean)}" + body_reset
    if KEY_RE.search(clean):
        mid = round(fs * 1.18)
        if is_new:
            # word pop scale
            return (
                rf"{{\fnMontserrat Black\fs{mid}\c{SOFT_GOLD}&"
                rf"\fscx80\fscy80\t(0,80,\fscx105\fscy105)\t(80,120,\fscx100\fscy100)}}"
                + ass_escape(clean)
                + body_reset
            )
        return rf"{{\fnMontserrat Black\fs{mid}\c{SOFT_GOLD}&}}{ass_escape(clean)}" + body_reset
    # body word: soft pop when new
    if is_new:
        return (
            rf"{{\fnMontserrat ExtraBold\fs{fs}\c{SOFT_WHITE}&"
            rf"\fscx88\fscy88\t(0,70,\fscx100\fscy100)}}"
            + ass_escape(clean)
            + body_reset
        )
    return ass_escape(clean)


def render_partial(words: list[dict], new_idx: int) -> str:
    """Одна строка (без переносов!), слова 0..new_idx; последнее — «новое»."""
    sc = burst_scale(words)
    parts = []
    for i, w in enumerate(words[: new_idx + 1]):
        is_new = i == new_idx
        dur = max(0.12, w["end"] - w["start"])
        parts.append(style_word(w["word"], is_new, dur, sc))
    return r"{\q2}" + " ".join(parts)


HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Running,Montserrat ExtraBold,{fontsize},{primary},{secondary},{outline},&H64000000,-1,0,0,0,100,100,0,0,1,3,2,2,48,48,{marginv},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def main() -> None:
    global FONTSIZE
    ap = argparse.ArgumentParser()
    ap.add_argument("json_in")
    ap.add_argument("ass_out")
    ap.add_argument("--start", type=float, default=None)
    ap.add_argument("--end", type=float, default=None)
    ap.add_argument("--offset", type=float, default=0.0)
    ap.add_argument("--lead", type=float, default=0.08)
    ap.add_argument("--font-size", type=int, default=76)
    ap.add_argument("--margin-v", type=int, default=340)
    ap.add_argument("--keys-file", default=None,
                    help="Файл: строки 'LETTER: слова' и 'KEY: слова' — ключи эпизода")
    args = ap.parse_args()
    FONTSIZE = args.font_size

    if args.keys_file:
        global LETTER_RE, KEY_RE
        letters, keys = [], []
        for line in Path(args.keys_file).read_text(encoding="utf-8").splitlines():
            if line.upper().startswith("LETTER:"):
                letters += line.split(":", 1)[1].split()
            elif line.upper().startswith("KEY:"):
                keys += line.split(":", 1)[1].split()
        if letters:
            LETTER_RE = re.compile(r"(?i)^(\d|" + "|".join(map(re.escape, letters)) + r")")
        if keys:
            KEY_RE = re.compile(r"(?i)(\d|" + "|".join(map(re.escape, keys + letters)) + r")")

    data = json.loads(Path(args.json_in).read_text(encoding="utf-8"))
    words = data["words"]
    if args.start is not None and args.end is not None:
        words = [w for w in words if args.start <= w["start"] <= args.end]

    base = args.start or 0.0
    bursts = group_bursts(words)

    lines = [
        HEADER.format(
            fontsize=args.font_size,
            primary=SOFT_WHITE,
            secondary=SOFT_GOLD,  # karaoke fill (not red!)
            outline=OUTLINE,
            marginv=args.margin_v,
        )
    ]

    n_events = 0
    for burst in bursts:
        for i, w in enumerate(burst):
            t0 = w["start"] - base + args.offset - (args.lead if i == 0 else 0)
            if i + 1 < len(burst):
                t1 = burst[i + 1]["start"] - base + args.offset
            else:
                t1 = burst[-1]["end"] - base + args.offset + 0.12
            t0 = max(0.0, t0)
            t1 = max(t0 + 0.08, t1)
            text = render_partial(burst, i)
            lines.append(
                f"Dialogue: 0,{fmt_time(t0)},{fmt_time(t1)},Running,,0,0,0,,{text}\n"
            )
            n_events += 1

    Path(args.ass_out).write_text("".join(lines), encoding="utf-8")
    print(f"Buildup ASS: {n_events} events, {len(bursts)} bursts → {args.ass_out}")


if __name__ == "__main__":
    main()
