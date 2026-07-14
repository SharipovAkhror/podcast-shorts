#!/bin/bash
# Проверка окружения ПЕРЕД работой. Запуск из корня проекта: bash scripts/preflight.sh
ok=0; fail=0
check() { if eval "$2" >/dev/null 2>&1; then echo "✓ $1"; ok=$((ok+1)); else echo "✗ $1 — $3"; fail=$((fail+1)); fi }

check "Python"            "python --version"                        "установи python.org"
check "yt-dlp"            "python -m yt_dlp --version"              "pip install yt-dlp"
check "faster-whisper"    "python -c 'import faster_whisper'"       "pip install faster-whisper"
check "fonttools"         "python -c 'import fontTools'"            "pip install fonttools"
check "ffmpeg"            "ls tools/ffmpeg-*/bin/ffmpeg.exe"        "gyan.dev → tools/ (см. TOOLS.md)"
check "deno"              "ls tools/deno/deno.exe"                  "github.com/denoland/deno → tools/deno/"
check ".env с ключом"     "grep -q 'GEMINI_API_KEY=..' .env"        "скопируй .env.example → .env, впиши ключ"
check "Шрифт Montserrat"  "ls assets/fonts/Montserrat-ExtraBold.ttf" "в репозитории — сделай git pull"
check "Шрифт Caveat"      "ls assets/fonts/Caveat-Bold.ttf"          "в репозитории — сделай git pull"
check "Музыка"            "ls assets/music/*.mp3"                    "mixkit.co → assets/music (README §Ассеты)"
check "SFX"               "ls assets/sfx/*.mp3"                      "mixkit.co → assets/sfx"
check "Аудио подкаста"    "ls podcast/podcast-audio.m4a"             "yt-dlp bestaudio (AGENTS.md §Конвейер)"
check "ПОЛНОЕ видео подкаста" "ls podcast/podcast-full.mp4"          "нужен закрытый Chrome + cookies (AGENTS.md §Грабли)"

echo "---"
echo "OK: $ok, проблем: $fail"
[ $fail -eq 0 ] && echo "Окружение готово к работе." || echo "Сначала почини ✗, потом работай."
