"""Спокойные субтитры: тёплый подкаст, жёлтый акцент, разный size/weight.

Без кислотных цветов. Ключевые слова — Montserrat Black + soft gold.
Остальные — ExtraBold, мягкий off-white.

  python scripts/build_ass_calm.py aligned.json out.ass --start S --end E
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

# ASS BGR: soft gold #E8C84A → B=4A G=C8 R=E8
SOFT_GOLD = "&H004AC8E8"
SOFT_WHITE = "&H00F2F0EB"  # warm off-white
DIM_WHITE = "&H00C8C4BC"
OUTLINE = "&H001A1410"  # warm dark, not pure black

# Soft pop (not cartoon bounce)
POP = r"{\fscx92\fscy92\t(0,90,\fscx100\fscy100)}"

NUMBER_RE = re.compile(r"\d")
# strong emphasis
KEY_RE = re.compile(
    r"(?i)(\d|million|mln|so['’]?m|dollar|token|operator|"
    r"sun['’]?iy|intellekt|\bai\b|elektr|xarajat|"
    r"ekspert|chatgpt|pichoq|oshpaz|marketolog|mutaxassis|"
    r"call.?center|oyiga|oyda|1500|75)"
)
# medium emphasis (weight up, same color white)
MED_RE = re.compile(
    r"(?i)(yechim|javob|foydalan|oshxona|biznes|egasi|"
    r"noto['’]?g['’]?ri|hamma|hozir|oldin)"
)

FONTSIZE = 72


def fmt_time(t: float) -> str:
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h:d}:{m:02d}:{s:05.2f}"


def group_bursts(words: list[dict], burst_size: int = 3) -> list[list[dict]]:
    bursts = []
    buf = []
    for w in words:
        buf.append(w)
        text = w["word"]
        is_boundary = len(buf) >= burst_size or text.endswith((".", ",", "?", "!", "…"))
        if is_boundary:
            bursts.append(buf)
            buf = []
    if buf:
        bursts.append(buf)
    return bursts


def style_word(text: str) -> str:
    """Return ASS override fragment + text + reset toward body."""
    body = rf"{{\fnMontserrat ExtraBold\fs{FONTSIZE}\c{SOFT_WHITE}&}}"
    if NUMBER_RE.search(text) or KEY_RE.search(text):
        big = round(FONTSIZE * 1.28)
        return (
            rf"{{\fnMontserrat Black\fs{big}\c{SOFT_GOLD}&}}"
            + text
            + body
        )
    if MED_RE.search(text):
        med = round(FONTSIZE * 1.1)
        return (
            rf"{{\fnMontserrat Black\fs{med}\c{SOFT_WHITE}&}}"
            + text
            + body
        )
    return text


def render_line(words: list[dict]) -> str:
    parts = [style_word(w["word"]) for w in words]
    return POP + " ".join(parts)


HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Running,Montserrat ExtraBold,{fontsize},{primary},&H000000FF,{outline},&H80000000,-1,0,0,0,100,100,0,0,1,3,2,2,50,50,{marginv},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def main() -> None:
    global FONTSIZE
    ap = argparse.ArgumentParser()
    ap.add_argument("json_in")
    ap.add_argument("ass_out")
    ap.add_argument("--offset", type=float, default=0.0)
    ap.add_argument("--start", type=float, default=None)
    ap.add_argument("--end", type=float, default=None)
    ap.add_argument("--lead", type=float, default=0.12)
    ap.add_argument("--font-size", type=int, default=72)
    ap.add_argument("--margin-v", type=int, default=300)
    args = ap.parse_args()
    FONTSIZE = args.font_size

    data = json.loads(Path(args.json_in).read_text(encoding="utf-8"))
    words = data["words"]
    if args.start is not None and args.end is not None:
        words = [w for w in words if args.start <= w["start"] <= args.end]

    bursts = group_bursts(words)
    times = []
    for burst in bursts:
        start = burst[0]["start"] - (args.start or 0) + args.offset - args.lead
        end = burst[-1]["end"] - (args.start or 0) + args.offset
        times.append([max(0.0, start), max(0.0, end)])
    for i in range(len(times) - 1):
        ns = times[i + 1][0]
        if times[i][1] > ns or (0 < ns - times[i][1] < 0.8):
            times[i][1] = max(times[i][0] + 0.15, ns - 0.02)

    lines = [
        HEADER.format(
            fontsize=args.font_size,
            primary=SOFT_WHITE,
            outline=OUTLINE,
            marginv=args.margin_v,
        )
    ]
    for (start, end), burst in zip(times, bursts):
        if end <= start:
            end = start + 0.35
        lines.append(
            f"Dialogue: 0,{fmt_time(start)},{fmt_time(end)},Running,,0,0,0,,{render_line(burst)}\n"
        )
    Path(args.ass_out).write_text("".join(lines), encoding="utf-8")
    print(f"Calm ASS: {len(bursts)} bursts → {args.ass_out}")


if __name__ == "__main__":
    main()
