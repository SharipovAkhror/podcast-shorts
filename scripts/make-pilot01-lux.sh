#!/bin/bash
# Пилот №01 в LUX-дизайне (letterbox) — эталон v3. Запуск из корня проекта.
set -e

python scripts/build_ass.py podcast/pilot01-aligned.json shorts/pilot01-lux.ass \
  --start 10.5 --end 40.6 --lead 0.15 --font-size 80 --margin-v 150

python scripts/render_lux.py podcast/pilot01-raw.mp4 shorts/pilot01-lux.ass shorts/pilot01-lux.mp4 \
  --trim-start 10.5 --trim-end 40.6 \
  --headline "CALL CENTER XARAJATI:|*75 MLN SOM -> \$1500/OY" --headline-hold 16 \
  --iconplate assets/icons/telephone.png "75 MLN SOM / OY" 7.38 9.6 \
  --iconplate assets/icons/money-bag.png "\$1500 / OY" 22.3 24.2 \
  --broll assets/broll/callcenter.mp4 11.30 13.28 right \
  --broll assets/broll/tech1.mp4 13.28 16.30 center \
  --music assets/music/motivational-1.mp3

python scripts/build_ass.py podcast/pilot01-aligned.json shorts/pilot01-lux-teaser.ass \
  --start 32.9 --end 34.7 --lead 0.1 --font-size 80 --margin-v 150
python scripts/render_lux.py podcast/pilot01-raw.mp4 shorts/pilot01-lux-teaser.ass shorts/pilot01-lux-teaser.mp4 \
  --trim-start 32.9 --trim-end 34.7 \
  --iconplate assets/icons/money-bag.png "\$1500 / OY" 0.15 1.8

printf "file 'pilot01-lux-teaser.mp4'\nfile 'pilot01-lux.mp4'\n" > shorts/concat-lux.txt
./tools/ffmpeg-8.1.2-essentials_build/bin/ffmpeg.exe -y -v error \
  -f concat -safe 0 -i shorts/concat-lux.txt -c copy shorts/pilot01-v3.mp4

echo "Готово: shorts/pilot01-v3.mp4"
