"""Собирает ASS-субтитры (бегущая строка) из пословного JSON whisper.

Дизайн-подход (после ревью пилота, оценка 6/10 → цель выше):
- Субтитры — НЕ кино-строка, а крупный дизайн-элемент (R-SUB-01 пересмотрен)
- Группы по 2-3 слова, поп-анимация появления
- Акцентные слова (числа/деньги) — крупнее и другим шрифтом (Montserrat Black, жёлтый)
- Старт каждого burst сдвинут на --lead раньше (лечит ощущение отставания)
- Конец burst дотягивается до старта следующего (нет мигания/провалов)

Пример:
  python scripts/build_ass.py podcast/pilot01-aligned.json shorts/pilot01.ass --start 10.5 --end 40.6 --lead 0.15
"""
import argparse
import json
import re
from pathlib import Path

HEADER_TMPL = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Running,Montserrat ExtraBold,{fontsize},&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,3,2,40,40,{marginv},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

NUMBER_RE = re.compile(r"\d")
# Scale-pop с отскоком (R-MTG-01): 86% -> 105% -> 100% за ~5 кадров
POP = r"{\fscx86\fscy86\t(0,60,\fscx105\fscy105)\t(60,110,\fscx100\fscy100)}"


def fmt_time(t: float) -> str:
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h:d}:{m:02d}:{s:05.2f}"


FONTSIZE = 78  # выставляется из main()


def group_bursts(words: list[dict], burst_size: int = 3) -> list[list[dict]]:
    bursts = []
    buf = []
    for w in words:
        buf.append(w)
        text = w["word"]
        is_boundary = len(buf) >= burst_size or text.endswith((".", ",", "?", "!"))
        if is_boundary:
            bursts.append(buf)
            buf = []
    if buf:
        bursts.append(buf)
    return bursts


# Слова-акценты (дизайн-форма): деньги, ИИ, операторы — жёлтый + Black
ACCENT_RE = re.compile(
    r"(?i)(\d|million|mln|so['’]?m|dollar|token|operator|call.?center|"
    r"sun['’]?iy|intellekt|ai|elektr|xarajat|oyiga|oyda)"
)


def render_line(words: list[dict]) -> str:
    accent = round(FONTSIZE * 1.22)
    parts = []
    for w in words:
        text = w["word"]
        if NUMBER_RE.search(text) or ACCENT_RE.search(text):
            parts.append(
                rf"{{\fnMontserrat Black\fs{accent}\c&H00D4FF&}}"
                + text
                + rf"{{\fnMontserrat ExtraBold\fs{FONTSIZE}\c&HFFFFFF&}}"
            )
        else:
            parts.append(text)
    return POP + " ".join(parts)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("json_in")
    ap.add_argument("ass_out")
    ap.add_argument("--offset", type=float, default=0.0, help="Общий сдвиг таймкодов, сек")
    ap.add_argument("--start", type=float, default=None, help="Начало окна фрагмента (сек в исходном аудио)")
    ap.add_argument("--end", type=float, default=None, help="Конец окна фрагмента (сек)")
    ap.add_argument("--lead", type=float, default=0.15, help="На сколько секунд субтитр появляется РАНЬШЕ слова")
    ap.add_argument("--font-size", type=int, default=78)
    ap.add_argument("--margin-v", type=int, default=560, help="Отступ снизу (letterbox-зона: ~140)")
    args = ap.parse_args()

    global FONTSIZE
    FONTSIZE = args.font_size

    data = json.loads(Path(args.json_in).read_text(encoding="utf-8"))
    words = data["words"]

    if args.start is not None and args.end is not None:
        words = [w for w in words if args.start <= w["start"] <= args.end]

    bursts = group_bursts(words)

    # Тайминги: старт раньше на lead, конец дотягиваем до старта следующего
    times = []
    for burst in bursts:
        start = burst[0]["start"] - (args.start or 0) + args.offset - args.lead
        end = burst[-1]["end"] - (args.start or 0) + args.offset
        times.append([max(0, start), max(0, end)])
    for i in range(len(times) - 1):
        next_start = times[i + 1][0]
        if 0 < next_start - times[i][1] < 0.8:
            times[i][1] = next_start - 0.02
        elif times[i][1] > next_start:
            times[i][1] = next_start - 0.02

    lines = [HEADER_TMPL.format(fontsize=args.font_size, marginv=args.margin_v)]
    for (start, end), burst in zip(times, bursts):
        if end <= start:
            end = start + 0.3
        lines.append(
            f"Dialogue: 0,{fmt_time(start)},{fmt_time(end)},Running,,0,0,0,,{render_line(burst)}\n"
        )

    Path(args.ass_out).write_text("".join(lines), encoding="utf-8")
    print(f"Burst-ов: {len(bursts)}. Файл: {args.ass_out}")


if __name__ == "__main__":
    main()
