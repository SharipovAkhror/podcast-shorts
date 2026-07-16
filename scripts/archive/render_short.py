"""Собирает финальный шортс: кроп в 9:16, вшивка ASS-субтитров, хук-плашка, key-плашки.

Пример:
  python scripts/render_short.py podcast/pilot01-raw.mp4 shorts/pilot01.ass shorts/pilot01-draft.mp4 ^
    --crop "608:1080:236:0" ^
    --hook "CALL CENTER:\\n75 000 000 SO'M -> $1 500" --hook-end 3.5 ^
    --plate "75 000 000 SO'M" 1.0 4.0 --plate "$1500 / OY" 21.0 24.0
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
FFMPEG = PROJECT_DIR / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"
FONTS_DIR = PROJECT_DIR / "assets" / "fonts"


def esc(text: str) -> str:
    # Апостроф (узбекский tutuq belgisi) убираем: у большинства системных
    # шрифтов в drawtext нет глифа для типографской кавычки, выходит "тофу".
    return text.replace("\\", "\\\\").replace(":", "\\:").replace("'", "").replace("’", "")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video_in")
    ap.add_argument("ass_in")
    ap.add_argument("video_out")
    ap.add_argument("--trim-start", type=float, default=None, help="Начало окна в исходном файле, сек (точная обрезка при кодировании)")
    ap.add_argument("--trim-end", type=float, default=None, help="Конец окна в исходном файле, сек")
    ap.add_argument("--crop", default=None, help="ffmpeg crop w:h:x:y (для 9:16 из 16:9)")
    ap.add_argument("--hook", default=None, help="Текст хук-карты (первые сек)")
    ap.add_argument("--hook-end", type=float, default=3.5)
    ap.add_argument("--plate", nargs=3, action="append", default=[], metavar=("TEXT", "START", "END"))
    ap.add_argument("--no-zoom", action="store_true", help="Отключить плавный push-in по всему ролику")
    ap.add_argument("--music", default=None, help="Путь к фоновому треку (mp3/wav), подмешивается тише голоса (R-SND-01)")
    ap.add_argument("--music-db", type=float, default=-20.0, help="Громкость музыки относительно голоса, дБ")
    ap.add_argument("--broll", nargs=4, action="append", default=[], metavar=("PATH", "START", "END", "ALIGN"),
                     help="B-roll поверх спикера в окне [START,END]; ALIGN=left|center|right — где объект в 16:9 кадре (R-BROLL-05)")
    args = ap.parse_args()

    base_chain = ["setpts=PTS-STARTPTS"]
    if args.crop:
        base_chain.append(f"crop={args.crop}")
    base_chain.append("scale=1080:1920")

    duration = (args.trim_end - args.trim_start) if (args.trim_start is not None and args.trim_end is not None) else None
    if duration and not args.no_zoom:
        # Плавный push-in 1.00->1.07 за весь ролик (R-CAM-01).
        # crop не умеет анимировать w/h по времени в этой версии ffmpeg —
        # используем zoompan (стандартный инструмент для Ken Burns-эффекта).
        fps = 30
        max_zoom = 1.07
        total_frames = max(1, round(duration * fps))
        incr = (max_zoom - 1) / total_frames
        base_chain.append(
            f"zoompan=z='min(zoom+{incr:.8f},{max_zoom})':d=1:"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps={fps}"
        )

    drawtext_filters = []
    font_file = FONTS_DIR / "Montserrat-ExtraBold.ttf"
    # Относительный путь (от cwd) — абсолютный путь на Windows содержит
    # букву диска с двоеточием (C:), которое ломает разбор фильтр-графа
    # ffmpeg даже в кавычках, стоит цепочке фильтров усложниться.
    font = os.path.relpath(font_file, Path.cwd()).replace("\\", "/") if font_file.exists() else None
    font_opt = f":fontfile='{font}'" if font else ""

    if args.hook:
        # Разбиваем по реальному переносу строки на отдельные drawtext-слои —
        # у drawtext нет надёжной поддержки \n внутри одного text=.
        lines = [ln for ln in args.hook.splitlines() if ln.strip()]
        line_h = 84
        total_h = line_h * len(lines)
        for i, line in enumerate(lines):
            y = f"(h*0.18)+{i * line_h}"
            drawtext_filters.append(
                f"drawtext=text='{esc(line)}'{font_opt}:fontsize=68:fontcolor=white:"
                f"box=1:boxcolor=black@0.55:boxborderw=18:x=(w-text_w)/2:y={y}:"
                f"enable='between(t,0,{args.hook_end})'"
            )

    for text, start, end in args.plate:
        t = esc(text)
        drawtext_filters.append(
            f"drawtext=text='{t}'{font_opt}:fontsize=88:fontcolor=yellow:"
            f"box=1:boxcolor=black@0.6:boxborderw=24:x=(w-text_w)/2:y=(h-text_h)/2:"
            f"enable='between(t,{start},{end})'"
        )

    ass_path = os.path.relpath(Path(args.ass_in), Path.cwd()).replace("\\", "/")
    fonts_dir = os.path.relpath(FONTS_DIR, Path.cwd()).replace("\\", "/")
    # fontsdir обязателен: без него libass не находит Montserrat и молча
    # подставляет системный шрифт — субтитры выглядят «как в кино», а не как у Оскара
    text_chain = [f"ass='{ass_path}':fontsdir='{fonts_dir}'"] + drawtext_filters

    cmd = [str(FFMPEG), "-y"]
    if args.trim_start is not None:
        cmd += ["-ss", str(args.trim_start)]
    if args.trim_start is not None and args.trim_end is not None:
        # -t должен идти ДО "-i" этого же входа: ffmpeg привязывает входные
        # опции к СЛЕДУЮЩЕМУ -i, а не к предыдущему (иначе при наличии
        # других -i дальше -t случайно уедет на чужой вход).
        cmd += ["-t", str(args.trim_end - args.trim_start)]
    cmd += ["-i", args.video_in]

    use_complex = bool(args.music or args.broll)

    if use_complex:
        filters = [f"[0:v]{','.join(base_chain)}[base]"]
        cur = "base"
        broll_idx = 1  # индекс входа -i (0 — основное видео)
        crop_x = {
            "left": "0",
            "center": "(iw-ih*9/16)/2",
            "right": "iw-ih*9/16",
        }
        for path, start, end, align in args.broll:
            cmd += ["-i", path]
            lbl = f"br{broll_idx}"
            s, e = float(start), float(end)
            fade_d = 0.12  # быстрый «шустрый» вход/выход вставки
            # cover-crop 16:9 в 9:16 с учётом, где в кадре объект (ALIGN),
            # сдвиг по времени в окно показа + альфа-фейды на входе и выходе
            filters.append(
                f"[{broll_idx}:v]crop=ih*9/16:ih:{crop_x.get(align, crop_x['center'])}:0,"
                f"scale=1080:1920,format=yuva420p,"
                f"setpts=PTS-STARTPTS+{s}/TB,"
                f"fade=t=in:st={s}:d={fade_d}:alpha=1,"
                f"fade=t=out:st={e - fade_d}:d={fade_d}:alpha=1[{lbl}]"
            )
            filters.append(f"[{cur}][{lbl}]overlay=enable='between(t,{s},{e})'[ov{broll_idx}]")
            cur = f"ov{broll_idx}"
            broll_idx += 1
        filters.append(f"[{cur}]{','.join(text_chain)}[vout]")

        if args.music:
            cmd += ["-stream_loop", "-1", "-i", args.music]
            music_idx = broll_idx
            gain = 10 ** (args.music_db / 20)
            filters.append(f"[0:a]asetpts=PTS-STARTPTS[voice]")
            filters.append(f"[{music_idx}:a]volume={gain:.4f}[music]")
            filters.append("[voice][music]amix=inputs=2:duration=first:dropout_transition=0[aout]")
            audio_map = ["-map", "[aout]"]
        else:
            audio_map = ["-map", "0:a"]

        cmd += ["-filter_complex", ";".join(filters), "-map", "[vout]", *audio_map, "-shortest"]
    else:
        cmd += ["-vf", ",".join(base_chain + text_chain), "-af", "asetpts=PTS-STARTPTS"]

    cmd += [
        "-c:v", "libx264", "-crf", "18", "-preset", "medium",
        "-c:a", "aac", "-b:a", "192k",
        args.video_out,
    ]
    print("Запускаю ffmpeg...", file=sys.stderr)
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr[-3000:], file=sys.stderr)
        sys.exit("ffmpeg упал")
    print(f"Готово: {args.video_out}")


if __name__ == "__main__":
    main()
