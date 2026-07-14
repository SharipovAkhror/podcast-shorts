#!/bin/bash
# «Кинул ссылку — получил покадровый разбор». Запуск: bash scripts/analyze-url.sh <youtube-url>
# Gemini смотрит видео ПО ССЫЛКЕ (кадры + звук) — скачивание не требуется.
set -e
URL="$1"
[ -z "$URL" ] && { echo "Использование: bash scripts/analyze-url.sh <youtube-url>"; exit 1; }
ID=$(echo "$URL" | grep -oE '[A-Za-z0-9_-]{11}' | tail -1)
OUT="style/references/deep-$ID.md"
python scripts/ask_gemini.py --url "$URL" --prompt-file "style/references/analysis-prompt-v2.txt" --out "$OUT"
echo "Разбор: $OUT"
