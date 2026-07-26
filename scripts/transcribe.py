"""Расшифровка узбекской речи с пословными таймкодами (faster-whisper, локально на GPU).

Пример:
  python scripts/transcribe.py podcast/pilot01-raw.mp4 podcast/pilot01-words.json
"""
import json
import sys
from pathlib import Path

from faster_whisper import WhisperModel


def main() -> None:
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    model_size = sys.argv[3] if len(sys.argv) > 3 else "large-v3"
    device = sys.argv[4] if len(sys.argv) > 4 else "cuda"
    compute_type = "float16" if device == "cuda" else "int8"

    print(f"Загружаю модель {model_size} ({device}, {compute_type})...", file=sys.stderr)
    model = WhisperModel(model_size, device=device, compute_type=compute_type)

    segments, info = model.transcribe(
        str(src),
        language="uz",
        word_timestamps=True,
        vad_filter=True,
        beam_size=5,
    )

    words = []
    full_text_parts = []
    for seg in segments:
        full_text_parts.append(seg.text.strip())
        for w in seg.words or []:
            item = {"start": round(w.start, 2), "end": round(w.end, 2), "word": w.word.strip()}
            # ENGINE-FIXME §7.2/5: per-word probability is what makes a confidence
            # threshold possible in scripts/filler_cut.py. ADDITIVE and OPTIONAL:
            # the key is only present when faster-whisper reports it, and every
            # existing consumer ignores unknown word keys.
            prob = getattr(w, "probability", None)
            if prob is not None:
                item["prob"] = round(float(prob), 3)
            words.append(item)

    result = {
        "language": info.language,
        "language_probability": round(info.language_probability, 3),
        "text": " ".join(full_text_parts),
        "words": words,
    }
    dst.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Слов: {len(words)}. Язык определён как: {info.language} (уверенность {info.language_probability:.0%})", file=sys.stderr)
    print(f"Сохранено: {dst}", file=sys.stderr)


if __name__ == "__main__":
    main()
