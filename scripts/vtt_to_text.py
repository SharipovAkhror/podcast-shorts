"""Конвертирует YouTube auto-sub VTT в чистый текст с таймкодами.

Авто-субтитры YouTube «катятся» (каждая строка показана дважды) — скрипт убирает
дубли и склеивает текст в блоки по ~15 секунд.

Пример: python scripts/vtt_to_text.py podcast/podcast.uz-orig.vtt podcast/transcript.txt
"""
import re
import sys
from pathlib import Path

TIME_RE = re.compile(r"(\d+):(\d+):(\d+)\.(\d+)\s+-->")
TAG_RE = re.compile(r"<[^>]+>")


def parse(path: Path):
    events = []  # (seconds, text)
    cur_time = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        m = TIME_RE.match(line)
        if m:
            h, mnt, s = int(m.group(1)), int(m.group(2)), int(m.group(3))
            cur_time = h * 3600 + mnt * 60 + s
            continue
        if not line or line.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")):
            continue
        if cur_time is None:
            continue
        text = TAG_RE.sub("", line).replace("&nbsp;", " ").strip()
        if text:
            events.append((cur_time, text))

    # Убираем дубли: авто-субтитры повторяют строку в следующем кадре
    seen_last: list[str] = []
    clean = []
    for t, text in events:
        if text in seen_last:
            continue
        clean.append((t, text))
        seen_last = [text] + seen_last[:3]
    return clean


def fmt(t: int) -> str:
    return f"{t // 60:02d}:{t % 60:02d}"


def main() -> None:
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    events = parse(src)
    blocks = []
    block_start, buf = None, []
    for t, text in events:
        if block_start is None:
            block_start = t
        buf.append(text)
        if t - block_start >= 15:
            blocks.append(f"[{fmt(block_start)}] " + " ".join(buf))
            block_start, buf = None, []
    if buf:
        blocks.append(f"[{fmt(block_start)}] " + " ".join(buf))
    dst.write_text("\n".join(blocks), encoding="utf-8")
    print(f"Блоков: {len(blocks)}, строк-событий: {len(events)}, файл: {dst}")


if __name__ == "__main__":
    main()
