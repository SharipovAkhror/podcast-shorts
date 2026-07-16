#!/bin/bash
# Пилот №01 LUX — эталон v4 (правки владельца: короче сцены/вставки, тише SFX,
# типографика вместо OS-иконок, одна современная вставка). Запуск из корня проекта.
set -e

python scripts/build_ass.py podcast/pilot01-aligned.json shorts/pilot01-lux.ass \
  --start 10.5 --end 40.6 --lead 0.15 --font-size 80 --margin-v 150

python scripts/render_lux.py podcast/pilot01-raw.mp4 shorts/pilot01-lux.ass shorts/pilot01-lux.mp4 \
  --trim-start 10.5 --trim-end 40.6 \
  --headline "CALL CENTER XARAJATI:|*75 MLN SOM -> \$1500/OY" --headline-hold 16 \
  --iconplate none "75 MLN SOM / OY" 7.38 8.9 \
  --iconplate none "\$1500 / OY" 22.4 23.8 \
  --broll assets/broll/typing-modern.mp4 13.4 14.7 center \
  --music assets/music/motivational-1.mp3

python scripts/build_ass.py podcast/pilot01-aligned.json shorts/pilot01-lux-teaser.ass \
  --start 32.9 --end 34.7 --lead 0.1 --font-size 80 --margin-v 150
python scripts/render_lux.py podcast/pilot01-raw.mp4 shorts/pilot01-lux-teaser.ass shorts/pilot01-lux-teaser.mp4 \
  --trim-start 32.9 --trim-end 34.7 \
  --iconplate none "\$1500 / OY" 0.15 1.7

printf "file 'pilot01-lux-teaser.mp4'\nfile 'pilot01-lux.mp4'\n" > shorts/concat-lux.txt
./tools/ffmpeg-8.1.2-essentials_build/bin/ffmpeg.exe -y -v error \
  -f concat -safe 0 -i shorts/concat-lux.txt -c copy shorts/pilot01-v4.mp4
rm -f shorts/pilot01-lux.mp4 shorts/pilot01-lux-teaser.mp4 shorts/concat-lux.txt

echo "Готово: shorts/pilot01-v4.mp4"
