"""Спокойный F-CINEMA рендер: 16:9 полоса + тёплый чёрный верх/низ.

Без кислотных цветов. Headline: soft gold / warm white.
  python scripts/render_calm.py in.mp4 in.ass out.mp4 --trim-start S --trim-end E \\
    --headline "LINE1|*YELLOW LINE" --music assets/music/motivational-1.mp3
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
FFMPEG = PROJECT / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"
FONTS = PROJECT / "assets" / "fonts"

# 16:9 band full width
VID_H = 608
VID_Y = (1920 - VID_H) // 2  # ~656 centered; move up a bit for text room bottom
VID_Y = 420  # top-weighted: more black bottom for subs (podcast calm)


def esc(t: str) -> str:
    return t.replace("\\", "\\\\").replace(":", "\\:").replace("'", "").replace("’", "")


def rel(p) -> str:
    return os.path.relpath(Path(p), Path.cwd()).replace("\\", "/")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video_in")
    ap.add_argument("ass_in")
    ap.add_argument("video_out")
    ap.add_argument("--trim-start", type=float, required=True)
    ap.add_argument("--trim-end", type=float, required=True)
    ap.add_argument("--headline", default=None, help="lines |  *prefix = soft gold")
    ap.add_argument("--headline-hold", type=float, default=None)
    ap.add_argument("--music", default=None)
    ap.add_argument("--music-db", type=float, default=-21.0)
    ap.add_argument("--crop-y", type=int, default=0, help="vertical crop offset in source")
    args = ap.parse_args()

    dur = args.trim_end - args.trim_start
    fps = 30
    font_bl = rel(FONTS / "Montserrat-Black.ttf")
    fonts_dir = rel(FONTS)
    ass_path = rel(args.ass_in)

    cmd = [
        str(FFMPEG), "-y",
        "-ss", str(args.trim_start), "-t", str(dur), "-i", args.video_in,
    ]
    music_idx = None
    if args.music:
        cmd += ["-stream_loop", "-1", "-i", args.music]
        music_idx = 1

    # scale 16:9 band: source often 1920x1080 → scale to 1080 wide, height 608
    incr = 0.05 / max(1, round(dur * fps))
    f = []
    f.append(f"color=c=0x0C0A09:s=1080x1920:r={fps}:d={dur}[bg]")
    f.append(
        f"[0:v]scale=1080:{VID_H}:force_original_aspect_ratio=increase,"
        f"crop=1080:{VID_H}:0:{args.crop_y},"
        f"zoompan=z='min(zoom+{incr:.8f},1.05)':d=1:"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x{VID_H}:fps={fps},"
        f"eq=contrast=1.04:saturation=1.06,"
        f"vignette=PI/6,setpts=PTS-STARTPTS[band]"
    )
    f.append(f"[bg][band]overlay=0:{VID_Y}:shortest=1[base]")

    # soft gradient under text zones (top + bottom)
    # headline
    text_filters = []
    if args.headline:
        hold = args.headline_hold if args.headline_hold is not None else min(dur * 0.45, 14)
        y0 = 120
        for i, line in enumerate(args.headline.split("|")):
            is_gold = line.startswith("*")
            clean = esc(line.lstrip("*"))
            # soft gold #E8C84A ≈ 0xE8C84A → drawtext uses RRGGBB
            color = "0xE8C84A" if is_gold else "0xF2F0EB"
            text_filters.append(
                f"drawtext=text='{clean}':fontfile='{font_bl}':fontsize=58:"
                f"fontcolor={color}:borderw=2:bordercolor=0x1A1410@0.7:"
                f"x=(w-text_w)/2:y={y0 + i * 78}:enable='between(t,0,{hold})'"
            )

    chain = f"[base]ass='{ass_path}':fontsdir='{fonts_dir}'"
    if text_filters:
        chain += "," + ",".join(text_filters)
    chain += "[vout]"
    f.append(chain)

    f.append("[0:a]asetpts=PTS-STARTPTS,volume=1.0[voice]")
    if music_idx is not None:
        gain = 10 ** (args.music_db / 20)
        f.append(f"[{music_idx}:a]volume={gain:.4f}[mus]")
        f.append("[voice][mus]amix=inputs=2:duration=first:normalize=0[aout]")
        amap = "[aout]"
    else:
        amap = "[voice]"

    cmd += [
        "-filter_complex", ";".join(f),
        "-map", "[vout]", "-map", amap,
        "-t", str(dur),
        "-c:v", "libx264", "-crf", "18", "-preset", "medium",
        "-c:a", "aac", "-b:a", "192k", "-pix_fmt", "yuv420p",
        args.video_out,
    ]
    print("→ render calm F-CINEMA…", file=sys.stderr)
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-3500:], file=sys.stderr)
        sys.exit("ffmpeg failed")
    print(f"OK {args.video_out}")


if __name__ == "__main__":
    main()
