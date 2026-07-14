"""Сопоставляет ПРАВИЛЬНЫЙ (вручную сверенный) текст с таймингами whisper.

Whisper на CPU/int8 часто искажает написание узбекских слов (галлюцинации),
но акустический тайминг (где начинается/кончается каждое слово) обычно верный.
Скрипт берёт проверенный текст и распределяет его по индексам слов whisper
пропорционально — этого достаточно для группировки субтитров по 2-3 слова.

Пример:
  python scripts/align_words.py podcast/pilot01-words.json shorts/short-01-text.txt ^
    podcast/pilot01-aligned.json --start-idx 27 --end-idx 83
"""
import argparse
import json
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("whisper_json")
    ap.add_argument("correct_text")
    ap.add_argument("out_json")
    ap.add_argument("--start-idx", type=int, required=True, help="Индекс первого слова whisper (0-based), соответствующего началу correct_text")
    ap.add_argument("--end-idx", type=int, required=True, help="Индекс последнего слова whisper (0-based, включительно)")
    args = ap.parse_args()

    whisper = json.loads(Path(args.whisper_json).read_text(encoding="utf-8"))
    w_words = whisper["words"][args.start_idx : args.end_idx + 1]

    correct = Path(args.correct_text).read_text(encoding="utf-8").split()

    n_correct = len(correct)
    n_whisper = len(w_words)
    aligned = []
    for j, word in enumerate(correct):
        idx = round(j * (n_whisper - 1) / max(1, n_correct - 1))
        idx = min(idx, n_whisper - 1)
        w = w_words[idx]
        aligned.append({"start": w["start"], "end": w["end"], "word": word})

    # Растягиваем end каждого слова до start следующего, чтобы не было наложений/дыр
    for i in range(len(aligned) - 1):
        if aligned[i]["end"] > aligned[i + 1]["start"]:
            aligned[i]["end"] = aligned[i + 1]["start"]

    out = {"language": "uz", "source": "manual+whisper-timing", "words": aligned}
    Path(args.out_json).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Слов: {n_correct} (whisper-диапазон: {n_whisper}). Файл: {args.out_json}")


if __name__ == "__main__":
    main()
