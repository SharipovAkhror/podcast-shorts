#!/bin/bash
# Полная сборка шортса №01 «75 million yoki $1500» — эталонный конвейер
# для тиражирования на shorts/short-02..08. Запуск из корня проекта.
set -e

# 1. Субтитры: выверенный текст + тайминги whisper, крупный дизайн-стиль
python scripts/build_ass.py podcast/pilot01-aligned.json shorts/pilot01.ass \
  --start 10.5 --end 40.6 --lead 0.15

# 2. Тизер (холодный старт): самая сильная фраза + плашка
python scripts/build_ass.py podcast/pilot01-aligned.json shorts/pilot01-teaser.ass \
  --start 32.9 --end 34.7 --lead 0.1
python scripts/render_short.py podcast/pilot01-raw.mp4 shorts/pilot01-teaser.ass shorts/pilot01-teaser.mp4 \
  --trim-start 32.9 --trim-end 34.7 \
  --crop "608:1080:663:0" \
  --plate "\$1500 / OY" 0 1.8

# 3. Основная часть: хук-карта, плашки, B-roll (Mixkit), музыка
python scripts/render_short.py podcast/pilot01-raw.mp4 shorts/pilot01.ass shorts/pilot01-draft.mp4 \
  --trim-start 10.5 --trim-end 40.6 \
  --crop "608:1080:663:0" \
  --hook $'CALL CENTER:\n75 000 000 SOM -> $1500' --hook-end 3.5 \
  --plate "75 000 000 SOM" 7.38 9.04 \
  --plate "\$1500 / OY" 22.5 23.48 \
  --broll assets/broll/callcenter.mp4 11.30 13.28 right \
  --broll assets/broll/tech1.mp4 13.28 16.30 center \
  --broll assets/broll/datacenter.mp4 27.98 29.76 right \
  --music assets/music/tension-candidate.mp3 --music-db -20

# 4. Склейка тизер + основная часть
printf "file 'pilot01-teaser.mp4'\nfile 'pilot01-draft.mp4'\n" > shorts/concat-list.txt
./tools/ffmpeg-8.1.2-essentials_build/bin/ffmpeg.exe -y -v error \
  -f concat -safe 0 -i shorts/concat-list.txt -c copy shorts/pilot01-final.mp4

echo "Готово: shorts/pilot01-final.mp4"
