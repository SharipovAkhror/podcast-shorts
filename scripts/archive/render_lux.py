"""LUX-рендер шортса: letterbox-лейаут по референсам Хартманна.

Дизайн-система (со скриншотов владельца, 2026-07-14):
- Чёрный холст 1080x1920, видео в квадратном окне 1080x1080 (y=420)
  -> слабые места картинки скрыты, лицо всегда целиком
- Заголовок-«липучка» сверху на чёрном (белый + жёлтые строки, CAPS)
- Субтитры — крупный дизайн-текст в нижней чёрной зоне
- Графические сцены: затемнение окна + 3D-иконка + гигантская цифра
- Лёгкий грейд (контраст/насыщенность) + виньетка внутри окна
- SFX: вуш на входе иконок-сцен
- Музыка под голосом

Пример:
  python scripts/render_lux.py podcast/pilot01-raw.mp4 shorts/pilot01-lux.ass out.mp4 \
    --trim-start 10.5 --trim-end 40.6 \
    --headline "CALL CENTER XARAJATI:|*75 MLN SOM -> $1500" --headline-hold 15 \
    --iconplate assets/icons/money-bag.png "75 000 000 SOM" 7.38 9.6 \
    --music assets/music/motivational-1.mp3
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
FFMPEG = PROJECT_DIR / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"
FONTS_DIR = PROJECT_DIR / "assets" / "fonts"

WIN_Y = 420          # верх видео-окна на холсте
WIN_H = 1080         # высота окна (квадрат)
CROP_X = 427         # x кропа квадрата из 1920x1080 (спикер по центру)


def esc(text: str) -> str:
    return text.replace("\\", "\\\\").replace(":", "\\:").replace("'", "").replace("’", "")


def rel(p) -> str:
    return os.path.relpath(Path(p), Path.cwd()).replace("\\", "/")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video_in")
    ap.add_argument("ass_in")
    ap.add_argument("video_out")
    ap.add_argument("--trim-start", type=float, required=True)
    ap.add_argument("--trim-end", type=float, required=True)
    ap.add_argument("--crop-x", type=int, default=CROP_X, help="x квадратного кропа в исходнике 1920x1080")
    ap.add_argument("--headline", default=None, help="Строки через | ; строка с префиксом * — жёлтая")
    ap.add_argument("--headline-hold", type=float, default=None, help="Сколько сек держать заголовок (по умолч. 55%% ролика)")
    ap.add_argument("--iconplate", nargs=4, action="append", default=[],
                     metavar=("ICON", "TEXT", "START", "END"),
                     help="Графическая сцена: затемнение + иконка + гигантский текст")
    ap.add_argument("--broll", nargs=4, action="append", default=[],
                     metavar=("PATH", "START", "END", "ALIGN"), help="B-roll в видео-окне")
    ap.add_argument("--music", default=None)
    ap.add_argument("--music-db", type=float, default=-19.0)
    ap.add_argument("--whoosh", default=str(PROJECT_DIR / "assets" / "sfx" / "whoosh.mp3"))
    args = ap.parse_args()

    dur = args.trim_end - args.trim_start
    fps = 30
    font_eb = rel(FONTS_DIR / "Montserrat-ExtraBold.ttf")
    font_bl = rel(FONTS_DIR / "Montserrat-Black.ttf")
    fonts_dir = rel(FONTS_DIR)

    # ---------- входы ----------
    cmd = [str(FFMPEG), "-y",
           "-ss", str(args.trim_start), "-t", str(dur), "-i", args.video_in]
    input_idx = 1
    icon_inputs = []   # (idx|None, icon, text, s, e); icon="none" -> сцена только с типографикой
    for icon, text, s, e in args.iconplate:
        if icon.lower() == "none":
            icon_inputs.append((None, None, text, float(s), float(e)))
            continue
        cmd += ["-framerate", str(fps), "-loop", "1", "-t", str(dur), "-i", icon]
        icon_inputs.append((input_idx, icon, text, float(s), float(e)))
        input_idx += 1
    broll_inputs = []  # (idx, path, s, e, align)
    for path, s, e, align in args.broll:
        cmd += ["-i", path]
        broll_inputs.append((input_idx, path, float(s), float(e), align))
        input_idx += 1
    music_idx = sfx_idx = None
    if args.music:
        cmd += ["-stream_loop", "-1", "-i", args.music]
        music_idx = input_idx
        input_idx += 1
    if icon_inputs and Path(args.whoosh).exists():
        cmd += ["-i", args.whoosh]
        sfx_idx = input_idx
        input_idx += 1

    # ---------- видео-граф ----------
    total_frames = max(1, round(dur * fps))
    incr = 0.07 / total_frames
    f = []
    f.append(
        f"color=c=black:s=1080x1920:r={fps}:d={dur}[cv]"
    )
    f.append(
        f"[0:v]crop=1080:1080:{args.crop_x}:0,"
        f"zoompan=z='min(zoom+{incr:.8f},1.07)':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1080:fps={fps},"
        f"eq=contrast=1.06:saturation=1.14,vignette=PI/5,setpts=PTS-STARTPTS[win]"
    )
    cur = "base0"
    f.append(f"[cv][win]overlay=0:{WIN_Y}:shortest=1[{cur}]")

    # B-roll внутри окна
    crop_x_map = {"left": "0", "center": "(iw-ih)/2", "right": "iw-ih"}
    n = 0
    for idx, path, s, e, align in broll_inputs:
        n += 1
        f.append(
            f"[{idx}:v]crop=ih:ih:{crop_x_map.get(align, crop_x_map['center'])}:0,scale=1080:1080,"
            f"eq=contrast=1.06:saturation=1.14,format=yuva420p,setpts=PTS-STARTPTS+{s}/TB,"
            f"fade=t=in:st={s}:d=0.12:alpha=1,fade=t=out:st={e-0.12}:d=0.12:alpha=1[brl{n}]"
        )
        f.append(f"[{cur}][brl{n}]overlay=0:{WIN_Y}:enable='between(t,{s},{e})'[b{n}]")
        cur = f"b{n}"

    # Графические сцены: затемнение окна + иконка + текст
    chain = []
    for idx, icon, text, s, e in icon_inputs:
        chain.append(
            f"drawbox=x=0:y={WIN_Y}:w=1080:h={WIN_H}:color=black@0.6:t=fill:enable='between(t,{s},{e})'"
        )
    icon_overlays = []
    for k, (idx, icon, text, s, e) in enumerate(icon_inputs, 1):
        if idx is None:
            continue
        f.append(
            f"[{idx}:v]scale=360:-1,format=yuva420p,"
            f"fade=t=in:st={s}:d=0.15:alpha=1,fade=t=out:st={e-0.15}:d=0.15:alpha=1[ic{k}]"
        )
        icon_overlays.append((f"ic{k}", s, e, text))

    if chain:
        f.append(f"[{cur}]{','.join(chain)}[dim]")
        cur = "dim"
    for k, (lbl, s, e, text) in enumerate(icon_overlays, 1):
        f.append(f"[{cur}][{lbl}]overlay=x=(W-w)/2:y=700:enable='between(t,{s},{e})'[io{k}]")
        cur = f"io{k}"

    # Текст сцен: с иконкой — цифра под ней; без иконки — крупнее и по центру окна
    text_filters = []
    for idx, icon, text, s, e in icon_inputs:
        size, y = (104, 1130) if idx is not None else (100, 910)
        text_filters.append(
            f"drawtext=text='{esc(text)}':fontfile='{font_bl}':fontsize={size}:fontcolor=#FFD400:"
            f"x=(w-text_w)/2:y={y}:enable='between(t,{s},{e})'"
        )

    # Заголовок-липучка
    if args.headline:
        hold = args.headline_hold if args.headline_hold else dur * 0.55
        lines = args.headline.split("|")
        y0 = 150
        for i, line in enumerate(lines):
            color = "#FFD400" if line.startswith("*") else "white"
            clean = esc(line.lstrip("*"))
            text_filters.append(
                f"drawtext=text='{clean}':fontfile='{font_bl}':fontsize=76:fontcolor={color}:"
                f"x=(w-text_w)/2:y={y0 + i * 105}:enable='between(t,0,{hold})'"
            )

    ass_path = rel(args.ass_in)
    f.append(f"[{cur}]ass='{ass_path}':fontsdir='{fonts_dir}'" +
             ("," + ",".join(text_filters) if text_filters else "") + "[vout]")

    # ---------- аудио-граф ----------
    a_labels = []
    f.append("[0:a]asetpts=PTS-STARTPTS,volume=1.0[voice]")
    a_labels.append("[voice]")
    if music_idx is not None:
        gain = 10 ** (args.music_db / 20)
        f.append(f"[{music_idx}:a]volume={gain:.4f}[mus]")
        a_labels.append("[mus]")
    if sfx_idx is not None:
        starts = [s for _, _, _, s, _ in icon_inputs]
        for k, s in enumerate(starts, 1):
            ms = int(s * 1000)
            # Тише (0.35) и короче (первые 0.7 с) — вуш как акцент, не как событие
            f.append(f"[{sfx_idx}:a]atrim=0:0.7,adelay={ms}|{ms},volume=0.35[sw{k}]")
            a_labels.append(f"[sw{k}]")
    f.append(f"{''.join(a_labels)}amix=inputs={len(a_labels)}:duration=first:normalize=0[aout]")

    cmd += ["-filter_complex", ";".join(f),
            "-map", "[vout]", "-map", "[aout]", "-shortest",
            "-c:v", "libx264", "-crf", "18", "-preset", "medium",
            "-c:a", "aac", "-b:a", "192k",
            args.video_out]

    print("Запускаю ffmpeg (lux)...", file=sys.stderr)
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr[-3000:], file=sys.stderr)
        sys.exit("ffmpeg упал")
    print(f"Готово: {args.video_out}")


if __name__ == "__main__":
    main()
