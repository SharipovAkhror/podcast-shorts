"""short-01 draft: ROUNDED CARD layout + letter-build + face ending.

Run from project root:
  python scripts/make_short01_rounded.py
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PROJECT = Path(__file__).resolve().parent.parent
FFMPEG = PROJECT / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"
PY = sys.executable
FONTS = PROJECT / "assets" / "fonts"

TRIM_START = 10.5
TRIM_END = 40.6
DUR = TRIM_END - TRIM_START
FPS = 30

CARD = 920
CARD_X = (1080 - CARD) // 2  # 80
CARD_Y = 400
RADIUS = 56

LB_75_AT = 6.9
LB_1500_AT = 21.8
END_FROM = 24.5


def run(cmd: list[str], label: str) -> None:
    print(f"→ {label}", flush=True)
    r = subprocess.run(cmd, cwd=PROJECT, capture_output=True, text=True)
    if r.returncode != 0:
        print((r.stderr or r.stdout)[-3000:], file=sys.stderr)
        sys.exit(f"FAIL: {label}")


def make_pill_png(text: str, out: Path, fill: tuple[int, int, int], size: int = 48) -> None:
    font = ImageFont.truetype(str(FONTS / "Montserrat-Black.ttf"), size)
    # measure
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    bb = probe.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_x, pad_y = 40, 22
    w, h = tw + pad_x * 2, th + pad_y * 2
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=h // 2, fill=(*fill, 255))
    d.text((w // 2, h // 2), text, font=font, fill=(255, 255, 255, 255), anchor="mm")
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out)


def main() -> None:
    shorts = PROJECT / "shorts"
    mocks = PROJECT / "assets" / "mocks"
    shorts.mkdir(exist_ok=True)

    # assets
    mask = mocks / "rounded-mask-920.png"
    run([PY, "scripts/make_rounded_mask.py"], "rounded mask")

    ass = shorts / "short01-draft.ass"
    run(
        [
            PY, "scripts/build_ass.py",
            "podcast/pilot01-aligned.json", str(ass),
            "--start", str(TRIM_START), "--end", str(TRIM_END),
            "--lead", "0.12", "--font-size", "84", "--margin-v", "130",
        ],
        "ASS",
    )

    lb75 = mocks / "lb-75m.mov"
    lb_som = mocks / "lb-som.mov"
    lb1500 = mocks / "lb-1500.mov"
    run(
        [PY, "scripts/make_letterbuild_clip.py", "--text", "75 000 000", "--color", "gold",
         "--size", "110", "--per-glyph", "0.065", "--hold", "0.35", "--out", str(lb75)],
        "LB 75M",
    )
    run(
        [PY, "scripts/make_letterbuild_clip.py", "--text", "SO'M", "--color", "white",
         "--size", "70", "--per-glyph", "0.05", "--hold", "0.55", "--out", str(lb_som)],
        "LB SO'M",
    )
    run(
        [PY, "scripts/make_letterbuild_clip.py", "--text", "$1500", "--color", "green",
         "--size", "160", "--per-glyph", "0.085", "--hold", "0.65", "--out", str(lb1500)],
        "LB $1500",
    )

    pill = mocks / "pill-hook.png"
    make_pill_png("75 MLN SO'M  ->  $1500", pill, (232, 93, 4), 44)

    click = PROJECT / "assets" / "sfx" / "click.mp3"
    typing = PROJECT / "assets" / "sfx" / "typing.mp3"
    music = PROJECT / "assets" / "music" / "tension-candidate.mp3"
    broll_cc = PROJECT / "assets" / "broll" / "callcenter-male.mp4"
    broll_type = PROJECT / "assets" / "broll" / "typing-modern.mp4"
    broll_srv = PROJECT / "assets" / "broll" / "server-dark.mp4"
    broll_pwr = PROJECT / "assets" / "broll" / "power-lines.mp4"

    out = shorts / "short01-draft.mp4"
    sheet = shorts / "short01-draft-sheet.jpg"
    fonts_dir = "assets/fonts"
    ass_rel = "shorts/short01-draft.ass"

    # Inputs:
    # 0 main video, 1 mask, 2 pill, 3 lb75, 4 lbsom, 5 lb1500
    # 6 broll cc, 7 type, 8 srv, 9 pwr, 10 music, 11 click, 12 typing
    # Main: crop center 1080 square from 1920, scale to CARD
    # Face ending overlays replace main crop for last segment — built into filter with crop changes

    end_dur = DUR - END_FROM
    seg = end_dur / 3

    # enable times for b-roll (trimmed timeline)
    # face crops for ending from main source
    fc = f"""
color=c=0x0C0C0E:s=1080x1920:r={FPS}:d={DUR}[bg];
[0:v]split=4[vmain][vfl][vfr][vfl2];
[vmain]crop=1080:1080:420:0,scale={CARD}:{CARD},setsar=1,setpts=PTS-STARTPTS[main_sq];
[1:v]scale={CARD}:{CARD},format=gray,split=6[m0][m1][m2][m3][m4][m5];
[main_sq][m0]alphamerge,format=yuva420p[main_r];
[6:v]scale={CARD}:{CARD}:force_original_aspect_ratio=increase,crop={CARD}:{CARD},setsar=1,format=rgba,
  fade=t=in:st=0:d=0.12:alpha=1,fade=t=out:st=1.4:d=0.12:alpha=1,
  setpts=PTS-STARTPTS+2.8/TB[br0];
[7:v]scale={CARD}:{CARD}:force_original_aspect_ratio=increase,crop={CARD}:{CARD},setsar=1,format=rgba,
  fade=t=in:st=0:d=0.12:alpha=1,fade=t=out:st=1.25:d=0.12:alpha=1,
  setpts=PTS-STARTPTS+13.2/TB[br1];
[8:v]scale={CARD}:{CARD}:force_original_aspect_ratio=increase,crop={CARD}:{CARD},setsar=1,format=rgba,
  fade=t=in:st=0:d=0.12:alpha=1,fade=t=out:st=1.25:d=0.12:alpha=1,
  setpts=PTS-STARTPTS+18.5/TB[br2];
[9:v]scale={CARD}:{CARD}:force_original_aspect_ratio=increase,crop={CARD}:{CARD},setsar=1,format=rgba,
  fade=t=in:st=0:d=0.12:alpha=1,fade=t=out:st=1.25:d=0.12:alpha=1,
  setpts=PTS-STARTPTS+26.8/TB[br3];
[br0][m1]alphamerge,format=yuva420p[br0r];
[br1][m2]alphamerge,format=yuva420p[br1r];
[br2][m3]alphamerge,format=yuva420p[br2r];
[br3][m4]alphamerge,format=yuva420p[br3r];
[vfl]trim=start={END_FROM}:duration={seg},setpts=PTS-STARTPTS,crop=900:900:40:100,scale={CARD}:{CARD}[fl];
[vfr]trim=start={END_FROM+seg}:duration={seg},setpts=PTS-STARTPTS,crop=900:900:1020:100,scale={CARD}:{CARD}[fr];
[vfl2]trim=start={END_FROM+2*seg}:duration={seg},setpts=PTS-STARTPTS,crop=900:900:40:100,scale={CARD}:{CARD}[fl2];
[fl][fr][fl2]concat=n=3:v=1:a=0,setpts=PTS-STARTPTS+{END_FROM}/TB[faces];
[faces][m5]alphamerge,format=yuva420p[faces_r];
[bg][main_r]overlay={CARD_X}:{CARD_Y}:eof_action=pass[v0];
[v0][br0r]overlay={CARD_X}:{CARD_Y}:eof_action=pass[v1];
[v1][br1r]overlay={CARD_X}:{CARD_Y}:eof_action=pass[v2];
[v2][br2r]overlay={CARD_X}:{CARD_Y}:eof_action=pass[v3];
[v3][br3r]overlay={CARD_X}:{CARD_Y}:eof_action=pass[v4];
[v4][faces_r]overlay={CARD_X}:{CARD_Y}:enable='gte(t,{END_FROM})':eof_action=pass[v5];
[2:v]format=rgba[pill];
[v5][pill]overlay=(W-w)/2:150:enable='between(t,0,12)':eof_action=pass[v6];
[3:v]format=rgba,setpts=PTS-STARTPTS+{LB_75_AT}/TB[lb1];
[4:v]format=rgba,setpts=PTS-STARTPTS+{LB_75_AT+0.5}/TB[lb2];
[5:v]format=rgba,setpts=PTS-STARTPTS+{LB_1500_AT}/TB[lb3];
[v6]drawbox=x={CARD_X}:y={CARD_Y}:w={CARD}:h={CARD}:color=black@0.55:t=fill:enable='between(t,{LB_75_AT},{LB_75_AT+1.5})+between(t,{LB_1500_AT},{LB_1500_AT+1.3})'[vdim];
[vdim][lb1]overlay=0:-30:eof_action=pass[v7];
[v7][lb2]overlay=0:100:eof_action=pass[v8];
[v8][lb3]overlay=0:0:eof_action=pass[v9];
[v9]ass={ass_rel}:fontsdir={fonts_dir}[vout];
[0:a]volume=1.0[voice];
[10:a]volume=0.09[mus];
[11:a]atrim=0:0.1,volume=0.4,adelay={int(LB_75_AT*1000)}|{int(LB_75_AT*1000)}[c1];
[11:a]atrim=0:0.1,volume=0.4,adelay={int(LB_1500_AT*1000)}|{int(LB_1500_AT*1000)}[c2];
[12:a]atrim=0:0.8,volume=0.16,adelay={int(LB_75_AT*1000)}|{int(LB_75_AT*1000)}[t1];
[12:a]atrim=0:0.7,volume=0.16,adelay={int(LB_1500_AT*1000)}|{int(LB_1500_AT*1000)}[t2];
[voice][mus][c1][c2][t1][t2]amix=inputs=6:duration=first:normalize=0[aout]
""".replace("\n", "")

    cmd = [
        str(FFMPEG), "-y", "-v", "error",
        "-ss", str(TRIM_START), "-t", str(DUR), "-i", "podcast/pilot01-raw.mp4",
        "-loop", "1", "-t", str(DUR), "-i", str(mask),
        "-loop", "1", "-t", str(DUR), "-i", str(pill),
        "-i", str(lb75),
        "-i", str(lb_som),
        "-i", str(lb1500),
        "-i", str(broll_cc),
        "-i", str(broll_type),
        "-i", str(broll_srv),
        "-i", str(broll_pwr),
        "-stream_loop", "-1", "-i", str(music),
        "-i", str(click),
        "-i", str(typing),
        "-filter_complex", fc,
        "-map", "[vout]", "-map", "[aout]",
        "-t", str(DUR),
        "-c:v", "libx264", "-crf", "18", "-preset", "medium",
        "-c:a", "aac", "-b:a", "192k", "-pix_fmt", "yuv420p",
        str(out),
    ]
    run(cmd, "render rounded card")

    run(
        [
            str(FFMPEG), "-y", "-v", "error",
            "-i", str(out),
            "-vf", "fps=0.55,scale=216:-1,tile=5x4",
            "-frames:v", "1",
            str(sheet),
        ],
        "contact sheet",
    )
    print(f"\nDONE\n  video: {out}\n  sheet: {sheet}")


if __name__ == "__main__":
    main()
