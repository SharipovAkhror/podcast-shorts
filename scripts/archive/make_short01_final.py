"""short-01 FINAL approach (owner feedback):

- SQUARE LUX window, face CROPPED TO CENTER (crop_x=360)
- Interactive numbers: letter-build + click/typing/whoosh SFX
- Subs: word-by-word buildup; key numbers letter-by-letter (ASS)
- Calm palette (soft gold, no acid green/orange)
- Short on-topic b-roll only
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
FFMPEG = PROJECT / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"
PY = sys.executable

TRIM_START = 10.5
TRIM_END = 40.6
DUR = TRIM_END - TRIM_START
CROP_X = 360  # speaker centered in square

# letter-build moments (trimmed timeline)
LB_75_AT = 6.6
LB_1500_AT = 21.5


def run(cmd: list[str], label: str) -> None:
    print(f"\n=== {label} ===", flush=True)
    r = subprocess.run(cmd, cwd=PROJECT)
    if r.returncode != 0:
        sys.exit(f"FAIL: {label}")


def main() -> None:
    shorts = PROJECT / "shorts"
    mocks = PROJECT / "assets" / "mocks"
    shorts.mkdir(exist_ok=True)

    ass = shorts / "short01-buildup.ass"
    base = shorts / "_s01_base.mp4"
    out = shorts / "short-01.mp4"
    sheet = shorts / "short-01-sheet.jpg"
    lb75 = mocks / "lb-75m.mov"
    lb_unit = mocks / "lb-som.mov"
    lb1500 = mocks / "lb-1500.mov"

    # 1) Word/letter buildup ASS
    run(
        [
            PY, "scripts/build_ass_buildup.py",
            "podcast/pilot01-aligned.json", str(ass),
            "--start", str(TRIM_START), "--end", str(TRIM_END),
            "--lead", "0.1", "--font-size", "78", "--margin-v", "340",
        ],
        "ASS buildup (words + letter karaoke on keys)",
    )

    # 2) Letter-build number clips (soft gold, not acid)
    run(
        [
            PY, "scripts/make_letterbuild_clip.py",
            "--text", "75 000 000", "--color", "softgold", "--size", "130",
            "--per-glyph", "0.07", "--hold", "0.55", "--out", str(lb75),
        ],
        "letter-build 75 000 000",
    )
    run(
        [
            PY, "scripts/make_letterbuild_clip.py",
            "--text", "SO'M / OY", "--color", "white", "--size", "64",
            "--per-glyph", "0.055", "--hold", "0.5", "--out", str(lb_unit),
        ],
        "letter-build SO'M",
    )
    run(
        [
            PY, "scripts/make_letterbuild_clip.py",
            "--text", "$1500", "--color", "softgold", "--size", "170",
            "--per-glyph", "0.09", "--hold", "0.7", "--out", str(lb1500),
        ],
        "letter-build $1500",
    )

    # 3) LUX square base + short b-roll + soft headline + whoosh plates window
    run(
        [
            PY, "scripts/render_lux.py",
            "podcast/pilot01-raw.mp4", str(ass), str(base),
            "--trim-start", str(TRIM_START), "--trim-end", str(TRIM_END),
            "--crop-x", str(CROP_X),
            "--headline", "CALL CENTER:|*75 MLN  ->  $1500",
            "--headline-hold", "13",
            "--broll", "assets/broll/callcenter-male.mp4", "3.0", "3.95", "center",
            "--broll", "assets/broll/typing-modern.mp4", "13.5", "14.4", "center",
            "--music", "assets/music/motivational-1.mp3",
            "--music-db", "-20",
        ],
        "LUX square base (centered crop)",
    )

    # 4) Overlay letter-builds + dim + multi SFX (click, typing, whoosh)
    click = PROJECT / "assets" / "sfx" / "click.mp3"
    typing = PROJECT / "assets" / "sfx" / "typing.mp3"
    whoosh = PROJECT / "assets" / "sfx" / "whoosh.mp3"

    inputs = [
        "-i", str(base),
        "-i", str(lb75),
        "-i", str(lb_unit),
        "-i", str(lb1500),
        "-i", str(click),
        "-i", str(typing),
        "-i", str(whoosh),
    ]
    # 0 base, 1 lb75, 2 unit, 3 lb1500, 4 click, 5 typing, 6 whoosh
    fc = (
        f"[0:v]setpts=PTS-STARTPTS[base];"
        f"[1:v]format=rgba,setpts=PTS-STARTPTS+{LB_75_AT}/TB[lb1];"
        f"[2:v]format=rgba,setpts=PTS-STARTPTS+{LB_75_AT + 0.55}/TB[lb2];"
        f"[3:v]format=rgba,setpts=PTS-STARTPTS+{LB_1500_AT}/TB[lb3];"
        # dim square window during number builds
        f"[base]drawbox=x=0:y=420:w=1080:h=1080:color=black@0.55:t=fill:"
        # 2.0s = lb75 (1.53s) и lb-unit, стартующий на +0.55 и живущий 1.4s (до +1.95)
        f"enable='between(t,{LB_75_AT},{LB_75_AT + 2.0})+between(t,{LB_1500_AT},{LB_1500_AT + 1.4})'[dim];"
        f"[dim][lb1]overlay=0:-50:eof_action=pass[v1];"
        f"[v1][lb2]overlay=0:100:eof_action=pass[v2];"
        f"[v2][lb3]overlay=0:0:eof_action=pass[vout];"
        # SFX: click at plate start, typing during build, whoosh swell
        f"[4:a]atrim=0:0.12,volume=0.5,adelay={int(LB_75_AT*1000)}|{int(LB_75_AT*1000)}[c1];"
        f"[4:a]atrim=0:0.12,volume=0.5,adelay={int(LB_1500_AT*1000)}|{int(LB_1500_AT*1000)}[c2];"
        f"[5:a]atrim=0:1.0,volume=0.22,adelay={int(LB_75_AT*1000)}|{int(LB_75_AT*1000)}[t1];"
        f"[5:a]atrim=0:0.85,volume=0.22,adelay={int(LB_1500_AT*1000)}|{int(LB_1500_AT*1000)}[t2];"
        f"[6:a]atrim=0:0.55,volume=0.28,adelay={int(LB_75_AT*1000)}|{int(LB_75_AT*1000)}[w1];"
        f"[6:a]atrim=0:0.55,volume=0.28,adelay={int(LB_1500_AT*1000)}|{int(LB_1500_AT*1000)}[w2];"
        f"[0:a][c1][c2][t1][t2][w1][w2]amix=inputs=7:duration=first:normalize=0[aout]"
    )

    run(
        [
            str(FFMPEG), "-y", "-v", "error",
            *inputs,
            "-filter_complex", fc,
            "-map", "[vout]", "-map", "[aout]",
            "-t", str(DUR),
            "-c:v", "libx264", "-crf", "17", "-preset", "medium",
            "-c:a", "aac", "-b:a", "192k", "-pix_fmt", "yuv420p",
            str(out),
        ],
        "letter-build + SFX composite",
    )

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

    if base.exists():
        base.unlink(missing_ok=True)

    print(f"\nREADY\n  video: {out}\n  sheet: {sheet}\n  crop_x={CROP_X} (face center)\n")


if __name__ == "__main__":
    main()
