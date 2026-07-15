"""short-01 draft v3 (owner notes):
- NO rounded corners
- Instagram-safe: bottom subs higher (above Reels description/UI)
- B-roll shorter (~0.9s) and fewer inserts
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

# Instagram Reels: bottom ~280–340px UI (caption/description).
# ASS Alignment=2 → MarginV = px from bottom. Higher = text higher on screen.
# Target baseline roughly y≈1550 → MarginV ≈ 280–320 for 80–90px font.
IG_MARGIN_V = 300

LB_75_AT = 6.9
LB_1500_AT = 21.8
END_FROM = 24.5

# B-roll: short, minimal
BROLL = [
    # path, start, end (trimmed timeline) — duration ~0.9s
    ("assets/broll/callcenter-male.mp4", 3.0, 3.9),
    ("assets/broll/typing-modern.mp4", 13.5, 14.35),
]


def run(cmd: list[str], label: str) -> None:
    print(f"→ {label}", flush=True)
    r = subprocess.run(cmd, cwd=PROJECT, capture_output=True, text=True)
    if r.returncode != 0:
        print((r.stderr or r.stdout or "")[-3000:], file=sys.stderr)
        sys.exit(f"FAIL: {label}")


def main() -> None:
    shorts = PROJECT / "shorts"
    mocks = PROJECT / "assets" / "mocks"
    shorts.mkdir(exist_ok=True)

    ass = shorts / "short01-draft.ass"
    base = shorts / "short01-body.mp4"
    with_lb = shorts / "short01-body-lb.mp4"
    face = shorts / "short01-faces.mp4"
    out = shorts / "short01-draft.mp4"
    sheet = shorts / "short01-draft-sheet.jpg"
    lb75 = mocks / "lb-75m.mov"
    lb_som = mocks / "lb-som.mov"
    lb1500 = mocks / "lb-1500.mov"
    click = PROJECT / "assets" / "sfx" / "click.mp3"
    typing = PROJECT / "assets" / "sfx" / "typing.mp3"

    # 1) ASS — designer + IG-safe height
    run(
        [
            PY, "scripts/build_ass.py",
            "podcast/pilot01-aligned.json", str(ass),
            "--start", str(TRIM_START), "--end", str(TRIM_END),
            "--lead", "0.12", "--font-size", "82",
            "--margin-v", str(IG_MARGIN_V),
        ],
        "ASS (IG margin)",
    )

    # 2) Letter-build
    run(
        [
            PY, "scripts/make_letterbuild_clip.py",
            "--text", "75 000 000", "--color", "gold", "--size", "118",
            "--per-glyph", "0.065", "--hold", "0.35", "--out", str(lb75),
        ],
        "LB 75M",
    )
    run(
        [
            PY, "scripts/make_letterbuild_clip.py",
            "--text", "SO'M", "--color", "white", "--size", "72",
            "--per-glyph", "0.05", "--hold", "0.5", "--out", str(lb_som),
        ],
        "LB SO'M",
    )
    run(
        [
            PY, "scripts/make_letterbuild_clip.py",
            "--text", "$1500", "--color", "green", "--size", "160",
            "--per-glyph", "0.085", "--hold", "0.6", "--out", str(lb1500),
        ],
        "LB $1500",
    )

    # 3) LUX sharp (no rounded) + short b-roll
    lux = [
        PY, "scripts/render_lux.py",
        "podcast/pilot01-raw.mp4", str(ass), str(base),
        "--trim-start", str(TRIM_START), "--trim-end", str(TRIM_END),
        "--headline", "CALL CENTER:|*75 MLN SO'M  ->  $1500",
        "--headline-hold", "11",
        "--music", "assets/music/tension-candidate.mp3",
        "--music-db", "-21",
    ]
    for path, s, e in BROLL:
        lux += ["--broll", path, str(s), str(e), "center"]
    run(lux, "LUX sharp + short b-roll")

    # 4) Letter-build + micro SFX
    inputs = ["-i", str(base), "-i", str(lb75), "-i", str(lb_som), "-i", str(lb1500)]
    idx = 4
    click_i = type_i = None
    if click.exists():
        inputs += ["-i", str(click)]
        click_i = idx
        idx += 1
    if typing.exists():
        inputs += ["-i", str(typing)]
        type_i = idx

    vfc = (
        f"[0:v]setpts=PTS-STARTPTS[base];"
        f"[1:v]format=rgba,setpts=PTS-STARTPTS+{LB_75_AT}/TB[lb1];"
        f"[2:v]format=rgba,setpts=PTS-STARTPTS+{LB_75_AT + 0.5}/TB[lb2];"
        f"[3:v]format=rgba,setpts=PTS-STARTPTS+{LB_1500_AT}/TB[lb3];"
        f"[base]drawbox=x=0:y=420:w=1080:h=1080:color=black@0.55:t=fill:"
        f"enable='between(t,{LB_75_AT},{LB_75_AT + 1.45})+between(t,{LB_1500_AT},{LB_1500_AT + 1.25})'[dim];"
        f"[dim][lb1]overlay=0:-40:eof_action=pass[v1];"
        f"[v1][lb2]overlay=0:90:eof_action=pass[v2];"
        f"[v2][lb3]overlay=0:0:eof_action=pass[vout];"
    )
    a_parts = ["[0:a]"]
    afc = ""
    n_a = 1
    if click_i is not None:
        afc += (
            f"[{click_i}:a]atrim=0:0.1,volume=0.42,"
            f"adelay={int(LB_75_AT * 1000)}|{int(LB_75_AT * 1000)}[c1];"
            f"[{click_i}:a]atrim=0:0.1,volume=0.42,"
            f"adelay={int(LB_1500_AT * 1000)}|{int(LB_1500_AT * 1000)}[c2];"
        )
        a_parts += ["[c1]", "[c2]"]
        n_a += 2
    if type_i is not None:
        afc += (
            f"[{type_i}:a]atrim=0:0.75,volume=0.15,"
            f"adelay={int(LB_75_AT * 1000)}|{int(LB_75_AT * 1000)}[t1];"
            f"[{type_i}:a]atrim=0:0.65,volume=0.15,"
            f"adelay={int(LB_1500_AT * 1000)}|{int(LB_1500_AT * 1000)}[t2];"
        )
        a_parts += ["[t1]", "[t2]"]
        n_a += 2
    afc += f"{''.join(a_parts)}amix=inputs={n_a}:duration=first:normalize=0[aout]"

    run(
        [
            str(FFMPEG), "-y", "-v", "error",
            *inputs,
            "-filter_complex", vfc + afc,
            "-map", "[vout]", "-map", "[aout]",
            "-t", str(DUR),
            "-c:v", "libx264", "-crf", "18", "-preset", "medium",
            "-c:a", "aac", "-b:a", "192k", "-pix_fmt", "yuv420p",
            str(with_lb),
        ],
        "letter-build overlay",
    )

    # 5) Face ending (sharp square window)
    end_dur = DUR - END_FROM
    seg = end_dur / 3
    src_end_ss = TRIM_START + END_FROM
    face_fc = (
        f"[0:v]trim=start=0:duration={seg},setpts=PTS-STARTPTS,"
        f"crop=900:900:40:100,scale=1080:1080,"
        f"eq=contrast=1.06:saturation=1.14,vignette=PI/5[fl];"
        f"[0:v]trim=start={seg}:duration={seg},setpts=PTS-STARTPTS,"
        f"crop=900:900:1020:100,scale=1080:1080,"
        f"eq=contrast=1.06:saturation=1.14,vignette=PI/5[fr];"
        f"[0:v]trim=start={2 * seg}:duration={seg},setpts=PTS-STARTPTS,"
        f"crop=900:900:40:100,scale=1080:1080,"
        f"eq=contrast=1.06:saturation=1.14,vignette=PI/5[fl2];"
        f"[fl][fr][fl2]concat=n=3:v=1:a=0[vout]"
    )
    run(
        [
            str(FFMPEG), "-y", "-v", "error",
            "-ss", str(src_end_ss), "-t", str(end_dur),
            "-i", "podcast/pilot01-raw.mp4",
            "-filter_complex", face_fc,
            "-map", "[vout]", "-an",
            "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
            str(face),
        ],
        "face ending",
    )

    final_fc = (
        f"[0:v]setpts=PTS-STARTPTS[base];"
        f"[1:v]setpts=PTS-STARTPTS+{END_FROM}/TB,scale=1080:1080[fc];"
        f"[base][fc]overlay=0:420:enable='gte(t,{END_FROM})':eof_action=pass[vout]"
    )
    run(
        [
            str(FFMPEG), "-y", "-v", "error",
            "-i", str(with_lb),
            "-i", str(face),
            "-filter_complex", final_fc,
            "-map", "[vout]", "-map", "0:a",
            "-t", str(DUR),
            "-c:v", "libx264", "-crf", "18", "-preset", "medium",
            "-c:a", "aac", "-b:a", "192k", "-pix_fmt", "yuv420p",
            str(out),
        ],
        "composite ending",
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

    for p in (base, with_lb, face):
        if p.exists():
            p.unlink(missing_ok=True)

    print(
        f"\nDONE\n  video: {out}\n  sheet: {sheet}\n"
        f"  IG: MarginV={IG_MARGIN_V} (subs above Reels description zone)\n"
        f"  b-roll: {len(BROLL)} inserts x ~0.9s"
    )


if __name__ == "__main__":
    main()
