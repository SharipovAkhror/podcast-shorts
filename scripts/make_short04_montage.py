"""short-04 "ERP lie" montage-first build (v2, rewritten after black-screen bug).

Pipeline:
  1. Cut VO video from erp-lie-raw.mp4: two segments glued (dead middle removed)
     -> podcast/erp-lie-cut.mp4 (15.71s, this is the master clock).
  2. Copy corrected+shifted words json + cut video into textengine/public.
  3. Remotion renders TEXT-ONLY layer with alpha (vp8 webm, yuva420p).
  4. ffmpeg concat of b-roll plans from assets/broll_map.json (FACE = cut video
     at matching inpoint, so lipsync holds).
  5. Composite: broll + text layer (decoded with -c:v libvpx to keep alpha!)
     + VO + music ducked to -15 dB. Contact sheet for eye check.

Known traps handled here:
  - native vp8 decoder DROPS alpha -> must pass `-c:v libvpx` before the webm
    input, otherwise the text layer becomes an opaque black wall (the v1 bug).
  - concat demuxer inpoints are decode-accurate only because we re-encode.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
FFMPEG = PROJECT / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"
TEXTENGINE = PROJECT / "textengine"
SHORTS = PROJECT / "shorts"
ASSETS = PROJECT / "assets"
PODCAST = PROJECT / "podcast"

RAW = PODCAST / "erp-lie-raw.mp4"
CUT = PODCAST / "erp-lie-cut.mp4"
WORDS = PODCAST / "erp-lie-cut-words.json"
MAP = ASSETS / "broll_map.json"
MUSIC = ASSETS / "music" / "tension-candidate.mp3"

# two VO segments in raw-clip time (approved text = exactly these spans)
SEG_A = (27.06, 31.20)
SEG_B = (39.38, 50.95)
TOTAL = (SEG_A[1] - SEG_A[0]) + (SEG_B[1] - SEG_B[0])  # 15.71

MUSIC_VOL = 0.18  # ~ -15 dB under voice (DNA: duck -12..-15 dB)


def run(cmd, label, cwd=PROJECT):
    print(f"=== {label} ===", flush=True)
    r = subprocess.run([str(c) for c in cmd], cwd=cwd)
    if r.returncode != 0:
        sys.exit(f"FAIL: {label}")


def check_output(path, min_bytes=10_000):
    p = Path(path)
    if not p.exists() or p.stat().st_size < min_bytes:
        sys.exit(f"FAIL: output missing/too small: {path}")


def build_cut():
    fc = (
        f"[0:v]trim={SEG_A[0]}:{SEG_A[1]},setpts=PTS-STARTPTS[v0];"
        f"[0:a]atrim={SEG_A[0]}:{SEG_A[1]},asetpts=PTS-STARTPTS[a0];"
        f"[0:v]trim={SEG_B[0]}:{SEG_B[1]},setpts=PTS-STARTPTS[v1];"
        f"[0:a]atrim={SEG_B[0]}:{SEG_B[1]},asetpts=PTS-STARTPTS[a1];"
        f"[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]"
    )
    run([FFMPEG, "-y", "-v", "error", "-i", RAW,
         "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
         "-c:v", "libx264", "-crf", "18", "-preset", "medium",
         "-c:a", "aac", "-b:a", "192k", CUT], "Cut VO video (2 segments)")
    check_output(CUT, 500_000)


def render_text_layer():
    shutil.copy(WORDS, TEXTENGINE / "public" / "erp-lie-cut-words.json")
    shutil.copy(CUT, TEXTENGINE / "public" / "sample-video.mp4")
    out = SHORTS / "remotion-layer.webm"
    run(["npx.cmd", "remotion", "render", "CaptionedVideo", out,
         "--props", '{"subtitlesFile": "erp-lie-cut-words.json"}',
         "--gl=angle",
         "--codec=vp8",
         "--pixel-format=yuva420p",
         "--image-format=png"],
        "Render Remotion text layer (alpha webm)", cwd=TEXTENGINE)
    check_output(out, 50_000)
    return out


def composite(text_layer):
    """Filter-graph concat (NOT the concat demuxer: mixed fps/timebases of
    stock clips corrupt timestamps there -> video compressed, text desynced)."""
    plans = json.loads(MAP.read_text(encoding="utf-8"))["plans"]
    if abs(plans[-1]["end"] - TOTAL) > 0.15:
        sys.exit(f"FAIL: broll_map end {plans[-1]['end']} != cut total {TOTAL:.2f}")

    out = SHORTS / "short-04.mp4"
    sheet = SHORTS / "short-04-sheet.jpg"

    cmd = [FFMPEG, "-y", "-v", "error"]
    parts = []
    for i, p in enumerate(plans):
        dur = p["end"] - p["start"]
        if p["file"] == "FACE":
            f, inp = CUT, p["start"]  # same clock -> lipsync
        else:
            f, inp = PROJECT / p["file"], p.get("inpoint", 0)
            if not f.exists():
                sys.exit(f"FAIL: broll missing: {f}")
        cmd += ["-ss", f"{inp}", "-t", f"{dur:.3f}", "-i", f]
        parts.append(
            f"[{i}:v]scale=1080:1920:force_original_aspect_ratio=increase,"
            f"crop=1080:1920,fps=30,setpts=PTS-STARTPTS[p{i}];")
    n = len(plans)
    fc = "".join(parts)
    fc += "".join(f"[p{i}]" for i in range(n))
    fc += f"concat=n={n}:v=1:a=0[bv];"
    fc += (
        f"[{n}:v]setpts=PTS-STARTPTS[txt];"
        "[bv][txt]overlay=0:0:eof_action=pass[vout];"
        f"[{n+1}:a]volume=1.0[voice];"
        f"[{n+2}:a]volume={MUSIC_VOL},afade=t=out:st={TOTAL-1.2}:d=1.2[music];"
        "[voice][music]amix=inputs=2:duration=first:normalize=0[aout]"
    )
    cmd += ["-c:v", "libvpx", "-i", SHORTS / "remotion-layer.webm"]  # alpha!
    cmd += ["-i", CUT, "-i", MUSIC]
    cmd += ["-filter_complex", fc,
            "-map", "[vout]", "-map", "[aout]",
            "-t", f"{TOTAL:.2f}",
            "-c:v", "libx264", "-crf", "18", "-preset", "medium",
            "-c:a", "aac", "-b:a", "192k", "-pix_fmt", "yuv420p",
            out]
    run(cmd, "Final composite (filter concat)")
    check_output(out, 1_000_000)
    run([FFMPEG, "-y", "-v", "error", "-i", out,
         "-vf", "fps=1,scale=216:-1,tile=4x4",
         "-frames:v", "1", sheet], "Contact sheet")
    print(f"\nREADY\n  video: {out}\n  sheet: {sheet}\n  LOOK AT THE SHEET.")


def main():
    SHORTS.mkdir(exist_ok=True)
    if not CUT.exists() or "--force-cut" in sys.argv:
        build_cut()
    if "--skip-text" in sys.argv and (SHORTS / "remotion-layer.webm").exists():
        text_layer = SHORTS / "remotion-layer.webm"
    else:
        text_layer = render_text_layer()
    composite(text_layer)


if __name__ == "__main__":
    main()
