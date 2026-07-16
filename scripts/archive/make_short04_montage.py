"""short-04 "ERP lie" montage-first build (v3).

Owner feedback 2026-07-16 (Opus session):
  1. 15s too short -> restore the full promise->lie->counter arc (~43s).
  2. Start on Eldor's face.
  3. Podcast face quality bad -> ROOT CAUSE: full-bleed 1080x1920 crop upscales
     the soft 1080p source 1.78x -> mush. FIX: FACE plans use a NATIVE 1080x1080
     crop (zero upscale, sharp) as a foreground card over a blurred cover of the
     same frame. B-roll stays full-bleed (lanczos). Face never upscaled again.

Pipeline:
  1. Cut VO video: SEG_A (raw 0.0-31.2, promise + "biggest lie") + SEG_B
     (raw 39.0-51.0, 50->100->2). Glued -> podcast/erp-lie-cut.mp4 (master clock).
  2. gen_cut_words: distribute hand-verified clean Uzbek over the existing whisper
     timings (erp-lie-words.json), offset to the cut clock, snap money words.
  3. Remotion renders alpha text layer (vp8 webm, yuva420p).
  4. Composite: per-plan sub-graph (FACE=card+blur, b-roll=full-bleed lanczos)
     concatenated, text overlaid (decoded -c:v libvpx to keep alpha!), audio mixed
     with music ducked -15 dB.

NOTE: SEG_A setup subtitles are reconstructed from garbled whisper + the clean
quotes in shorts/short-04-erp-lie.md. A native Uzbek speaker (owner) should
sanity-check the wording glasses-on. SEG_B (50->100->2) is verified.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vtt_words

PROJECT = Path(__file__).resolve().parent.parent
FFMPEG = PROJECT / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"
TEXTENGINE = PROJECT / "textengine"
SHORTS = PROJECT / "shorts"
PODCAST = PROJECT / "podcast"

RAW = PODCAST / "erp-lie-raw.mp4"
CUT = PODCAST / "erp-lie-cut.mp4"
VTT = PODCAST / "podcast.uz.vtt"                # podcast's own captions (truth)
WORDS = PODCAST / "erp-lie-cut-words.json"      # generated, cut-clock
MAP = PROJECT / "assets" / "broll_map.json"
MUSIC = PROJECT / "assets" / "music" / "tension-candidate.mp3"

MUSIC_VOL = 0.18  # ~ -15 dB under voice (DNA duck -12..-15 dB)
FACE_CROP_X = 460  # native 1080x1080 window x-offset that frames Eldor

# erp-lie-raw.mp4 was cut from the full podcast starting here (pinned by matching
# vtt "mana"/"yolg'on"/"50" to whisper acoustic anchors, drift < 0.1s).
RAW_TO_FULL = 504.96
# cut = two raw spans concatenated; captions come from the vtt on the same clock.
SEGMENTS = [(0.0, 31.2), (39.0, 51.0)]          # raw-clock spans for the cut
VTT_FIXUPS = {"ARP": "ERP", "2xga": "2", "2x": "2"}
MONEY = {"50", "100", "2"}


def total_dur():
    return sum(b - a for a, b in SEGMENTS)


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
    parts, maps_v, maps_a = [], "", ""
    for i, (a, b) in enumerate(SEGMENTS):
        parts.append(f"[0:v]trim={a}:{b},setpts=PTS-STARTPTS[v{i}];"
                     f"[0:a]atrim={a}:{b},asetpts=PTS-STARTPTS[a{i}];")
        maps_v += f"[v{i}][a{i}]"
    fc = "".join(parts) + f"{maps_v}concat=n={len(SEGMENTS)}:v=1:a=1[v][a]"
    run([FFMPEG, "-y", "-v", "error", "-i", RAW,
         "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
         "-c:v", "libx264", "-crf", "18", "-preset", "medium",
         "-c:a", "aac", "-b:a", "192k", CUT], "Cut VO video")
    check_output(CUT, 500_000)


def gen_cut_words():
    # captions straight from the podcast's own YouTube captions (correct Uzbek
    # spelling + real per-word timing), sliced to the cut's raw spans mapped to
    # full-podcast time. No whisper guesswork.
    segs_full = [(a + RAW_TO_FULL, b + RAW_TO_FULL) for (a, b) in SEGMENTS]
    out = vtt_words.build_cut_words(VTT, segs_full, fixups=VTT_FIXUPS, money=MONEY)
    WORDS.write_text(json.dumps(
        {"language": "uz", "source": "podcast.uz.vtt (real captions) sliced to cut",
         "words": out}, ensure_ascii=False, indent=2), encoding="utf-8")
    plates = [w["word"] for w in out if w["word"] in MONEY]
    print(f"cut words: {len(out)} over {total_dur():.1f}s, plates={plates} -> {WORDS.name}")


def render_text_layer():
    shutil.copy(WORDS, TEXTENGINE / "public" / "erp-lie-cut-words.json")
    shutil.copy(CUT, TEXTENGINE / "public" / "sample-video.mp4")
    out = SHORTS / "remotion-layer.webm"
    run(["npx.cmd", "remotion", "render", "CaptionedVideo", out,
         "--props", '{"subtitlesFile": "erp-lie-cut-words.json"}',
         "--gl=angle", "--codec=vp8",
         "--pixel-format=yuva420p", "--image-format=png"],
        "Render Remotion text layer (alpha webm)", cwd=TEXTENGINE)
    check_output(out, 50_000)
    return out


def composite():
    plans = json.loads(MAP.read_text(encoding="utf-8"))["plans"]
    T = total_dur()
    if abs(plans[-1]["end"] - T) > 0.2:
        sys.exit(f"FAIL: broll_map end {plans[-1]['end']} != cut total {T:.2f}")

    out = SHORTS / "short-04.mp4"
    sheet = SHORTS / "short-04-sheet.jpg"
    cmd = [FFMPEG, "-y", "-v", "error"]
    parts = []
    for i, p in enumerate(plans):
        dur = p["end"] - p["start"]
        if p["file"] == "FACE":
            f, inp = CUT, p["start"]  # cut clock -> lipsync
        else:
            f, inp = PROJECT / p["file"], p.get("inpoint", 0)
            if not f.exists():
                sys.exit(f"FAIL: broll missing: {f}")
        cmd += ["-ss", f"{inp}", "-t", f"{dur:.3f}", "-i", f]
        if p["file"] == "FACE":
            # native square card (sharp) over blurred cover of same frame
            parts.append(
                f"[{i}:v]split=2[b{i}][g{i}];"
                f"[b{i}]scale=1080:1920:force_original_aspect_ratio=increase,"
                f"crop=1080:1920,boxblur=24:3,eq=brightness=-0.06[bb{i}];"
                f"[g{i}]crop=1080:1080:{FACE_CROP_X}:0[gg{i}];"
                f"[bb{i}][gg{i}]overlay=(W-w)/2:320,fps=30,"
                f"setpts=PTS-STARTPTS[p{i}];")
        else:
            parts.append(
                f"[{i}:v]scale=1080:1920:force_original_aspect_ratio=increase:"
                f"flags=lanczos,crop=1080:1920,fps=30,setpts=PTS-STARTPTS[p{i}];")
    n = len(plans)
    fc = "".join(parts)
    fc += "".join(f"[p{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[bv];"
    fc += (
        f"[{n}:v]setpts=PTS-STARTPTS[txt];"
        "[bv][txt]overlay=0:0:eof_action=pass[vout];"
        f"[{n+1}:a]volume=1.0[voice];"
        f"[{n+2}:a]volume={MUSIC_VOL},afade=t=out:st={T-1.2}:d=1.2[music];"
        "[voice][music]amix=inputs=2:duration=first:normalize=0[aout]"
    )
    cmd += ["-c:v", "libvpx", "-i", SHORTS / "remotion-layer.webm"]  # alpha!
    cmd += ["-i", CUT, "-i", MUSIC]
    cmd += ["-filter_complex", fc, "-map", "[vout]", "-map", "[aout]",
            "-t", f"{T:.2f}",
            "-c:v", "libx264", "-crf", "18", "-preset", "medium",
            "-c:a", "aac", "-b:a", "192k", "-pix_fmt", "yuv420p", out]
    run(cmd, "Final composite (face cards + b-roll)")
    check_output(out, 1_000_000)
    run([FFMPEG, "-y", "-v", "error", "-i", out,
         "-vf", "fps=0.45,scale=216:-1,tile=5x4",
         "-frames:v", "1", sheet], "Contact sheet")
    print(f"\nREADY  {out}\n  sheet: {sheet}  (LOOK)  dur~{T:.1f}s")


def main():
    SHORTS.mkdir(exist_ok=True)
    if not CUT.exists() or "--force-cut" in sys.argv:
        build_cut()
    gen_cut_words()
    if not ("--skip-text" in sys.argv and (SHORTS / "remotion-layer.webm").exists()):
        render_text_layer()
    composite()


if __name__ == "__main__":
    main()
