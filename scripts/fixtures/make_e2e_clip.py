"""Build the synthetic client clip used by the client-clip END-TO-END check.

Why this exists: `_mode: client-clip` was only ever proven at guard level and
filter level — no finished mp4 had come out of the whole pipeline. Real client
footage (korbor) had not arrived yet, so the path was exercised with a clip we
can regenerate byte-for-byte on any machine, from ffmpeg alone.

    PYTHONUTF8=1 python scripts/fixtures/make_e2e_clip.py <out.mp4> [seconds] [channels]

Output: 1080x1920 (already vertical -> the `PASS` b-roll plan), 30 fps, H.264 +
AAC 44.1 kHz, burned-in timecode (lets you verify caption sync on a frame grab),
a moving lime block (motion, so a still frame is not mistaken for a freeze) and
a speech-cadence tone whose peak is exactly -6.0 dBFS — the level a real phone
voice track sits at, so the master's headroom is tested honestly. `channels`
defaults to 1: mono is what most phone/voice-memo clips are, and the whole
master inherits it (measured).

Write the mp4 OUTSIDE the repo (scratchpad): media never goes into git.
Nothing here is korbor material — colours are the brand's public lime/near-black
only so the frames look like the real target.

HOW TO RE-RUN THE WHOLE END-TO-END CHECK (≈65 s on this machine)
  1. python scripts/fixtures/make_e2e_clip.py <TMP>/e2e-source.mp4 20
  2. throwaway profile style/profiles/_e2e.json — copy style/profiles/
     korbor.draft.json, set "id": "_e2e", DELETE IT AFTERWARDS (an activated
     profile without owner-approved style probes breaks STYLE-PROFILES.md §1.3)
  3. throwaway config shorts/configs/e2e-test.json:
       {"_mode": "client-clip", "client_id": "e2e-test", "style_profile": "_e2e",
        "source": "<TMP>/e2e-source.mp4", "segments_full": [[0, 20.0]],
        "captions": {"words_file": "scripts/fixtures/e2e-clip-words.json"},
        "music": "beds/science-169.mp3", "music_vol": 0.11,
        "outro_style": "none", "money": ["1500", "40"]}
  4. PYTHONUTF8=1 python scripts/make_short.py e2e-test
  5. grab frames, THEN delete the profile, the config and shorts/short-e2e-test.*
"""
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent.parent
FFMPEG = PROJECT / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"
# Relative on purpose: a Windows absolute path inside a filter string needs
# `C\:/...` escaping, and ffmpeg runs with cwd=PROJECT below.
FONT = "textengine/public/Montserrat-ExtraBold.ttf"
BG = "0x141420"      # korbor near-black
FG = "0xCEFD55"      # korbor lime


def build(out: Path, seconds: float = 20.0, channels: int = 1) -> Path:
    vf = (
        # moving block: horizontal sine sweep, so motion is unmistakable
        f"drawbox=x='(iw-260)/2+330*sin(2*PI*t/6)':y=620:w=260:h=260:"
        f"color={FG}@0.85:t=fill,"
        # counter-moving thin bar (second, slower motion cue)
        f"drawbox=x=0:y='980+260*sin(2*PI*t/9)':w=iw:h=8:color=white@0.35:t=fill,"
        # burned-in timecode: proves the composite did not shift the clock
        f"drawtext=fontfile={FONT}:text='%{{pts\\:hms}}':x=(w-text_w)/2:y=90:"
        f"fontsize=64:fontcolor=white@0.9:box=1:boxcolor=black@0.5:boxborderw=18,"
        f"drawtext=fontfile={FONT}:text='E2E SYNTHETIC CLIP':x=(w-text_w)/2:y=190:"
        f"fontsize=34:fontcolor={FG}@0.8,"
        "format=yuv420p"
    )
    # 190 Hz carrier under a ~4.5 syllable/s envelope; the 0.5 factor puts the
    # peak at exactly -6.0 dBFS. (`tremolo` was tried first and lands ~17 dB
    # lower than its `volume` suggests — the mix would have been tested with an
    # unrealistically quiet voice and every headroom claim would be worthless.)
    expr = "0.5*(0.25+0.75*abs(sin(2*PI*t*4.5)))*sin(2*PI*190*t)"
    layout = "stereo" if channels == 2 else "mono"
    cmd = [
        str(FFMPEG), "-y", "-v", "error",
        "-f", "lavfi", "-i", f"color=c={BG}:s=1080x1920:r=30:d={seconds}",
        "-f", "lavfi", "-i",
        f"aevalsrc={'|'.join([expr] * channels)}:s=44100:c={layout}:d={seconds}",
        "-filter_complex",
        f"[0:v]{vf}[v];[1:a]anull[a]",
        "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-crf", "20", "-preset", "medium",
        "-c:a", "aac", "-b:a", "192k",
        "-t", f"{seconds}", str(out),
    ]
    r = subprocess.run(cmd, cwd=PROJECT)
    if r.returncode != 0:
        sys.exit("FAIL: ffmpeg could not build the synthetic clip")
    if not out.exists() or out.stat().st_size < 100_000:
        sys.exit(f"FAIL: output missing/too small: {out}")
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    dst = Path(sys.argv[1]).resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)
    secs = float(sys.argv[2]) if len(sys.argv) > 2 else 20.0
    ch = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    print(f"OK {build(dst, secs, ch)}  ({dst.stat().st_size/1e6:.1f} MB, "
          f"{secs}s, {ch}ch)")
