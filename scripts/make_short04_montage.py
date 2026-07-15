import os
import sys
import json
import subprocess
import shutil
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
FFMPEG = PROJECT / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"
PY = sys.executable
TEXTENGINE = PROJECT / "textengine"
SHORTS = PROJECT / "shorts"
ASSETS = PROJECT / "assets"
PODCAST = PROJECT / "podcast"

def run(cmd, label, cwd=PROJECT):
    print(f"\n=== {label} ===", flush=True)
    r = subprocess.run(cmd, cwd=cwd)
    if r.returncode != 0:
        sys.exit(f"FAIL: {label}")

def main():
    SHORTS.mkdir(exist_ok=True)
    
    # 1. B-roll mapping removed
    broll_map = []

    # 2. Extract Audio
    voice_file = PODCAST / "erp-lie-raw.mp4"
    audio_wav = SHORTS / "erp-lie-audio.wav"
    if not audio_wav.exists():
        run([str(FFMPEG), "-y", "-i", str(voice_file), "-vn", "-acodec", "pcm_s16le", "-ar", "44100", "-ac", "2", str(audio_wav)], "Extract Audio for Librosa")

    import librosa
    import math
    voice_duration = librosa.get_duration(filename=str(audio_wav))

    music_file = ASSETS / "music" / "beat.webm"
    if not music_file.exists():
        music_file = ASSETS / "music" / "motivational-1.mp3"
        
    music_wav = SHORTS / "music-audio-2.wav"
    if not music_wav.exists():
        trim_dur = str(math.ceil(voice_duration + 5))
        run([str(FFMPEG), "-y", "-i", str(music_file), "-t", trim_dur, "-vn", "-acodec", "pcm_s16le", "-ar", "44100", "-ac", "2", str(music_wav)], "Extract Music for Librosa")
    
    # 3. Detect Beats (librosa)
    print("Using librosa to detect beats...")
    y, sr = librosa.load(str(music_wav), sr=None)
    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
    beat_times = librosa.frames_to_time(beat_frames, sr=sr)

    # 4. Copy subtitles for Remotion
    words_json = PODCAST / "erp-lie-words.json"
    shutil.copy(words_json, TEXTENGINE / "public" / "erp-lie-words.json")
    
    # 5. Render Remotion WebM
    shutil.copy(voice_file, TEXTENGINE / "public" / "sample-video.mp4")
    remotion_out = SHORTS / "remotion-layer.webm"
    # We must ensure npm run build or remotion cli works.
    cmd_remotion = [
        "npx.cmd", "remotion", "render", "CaptionedVideo", str(remotion_out),
        "--props", '{"subtitlesFile": "erp-lie-words.json"}',
        "--gl=angle", # for windows stability
        "--pixel-format=yuva420p",
        "--image-format=png"
    ]
    run(cmd_remotion, "Render Remotion WebM", cwd=TEXTENGINE)

    # 6. Assemble Timeline using ffmpeg concat demuxer
    concat_file = SHORTS / "broll_concat.txt"
    with open(concat_file, "w", encoding="utf-8") as f:
        current_time = 0.0
        broll_index = 0
        while current_time < voice_duration:
            if len(broll_map) > 0:
                b = broll_map[broll_index % len(broll_map)]
                if b["file"]:
                    file_path = Path(b["file"])
                else:
                    file_path = PODCAST / "erp-lie-raw.mp4"
            else:
                file_path = PODCAST / "erp-lie-raw.mp4"
            
            # Find next beat that is at least 1.0s away
            next_beat = current_time + 1.0
            for bt in beat_times:
                if bt >= next_beat:
                    next_beat = bt
                    break
            
            dur = next_beat - current_time
            if current_time >= voice_duration:
                break
                
            f.write(f"file '{file_path.absolute().as_posix()}'\n")
            f.write(f"inpoint 0\n")
            f.write(f"outpoint {dur}\n")
            current_time = next_beat
            broll_index += 1
            
    # 7. Final Composite
    out_file = SHORTS / "short-04.mp4"
    sheet = SHORTS / "short-04-sheet.jpg"
    
    fc = (
        "[0:v]setpts=PTS-STARTPTS,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920[bv];"
        "[1:v]setpts=PTS-STARTPTS,scale=1080:1920[text_overlay];"
        "[bv][text_overlay]overlay=0:0:eof_action=pass[vout];"
        "[2:a]volume=1.0[voice];"
        "[3:a]volume=0.10[music];"
        "[voice][music]amix=inputs=2:duration=first:normalize=0[aout]"
    )
    
    run([
        str(FFMPEG), "-y", "-v", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat_file), # 0
        "-i", str(remotion_out), # 1
        "-i", str(audio_wav), # 2
        "-i", str(music_wav), # 3
        "-filter_complex", fc,
        "-map", "[vout]", "-map", "[aout]",
        "-t", str(voice_duration),
        "-c:v", "libx264", "-crf", "18", "-preset", "medium",
        "-c:a", "aac", "-b:a", "192k", "-pix_fmt", "yuv420p",
        str(out_file)
    ], "Final Composite")
    
    # Create contact sheet
    run([
        str(FFMPEG), "-y", "-v", "error",
        "-i", str(out_file),
        "-vf", "fps=0.5,scale=216:-1,tile=5x4",
        "-frames:v", "1",
        str(sheet)
    ], "Contact Sheet")

    print(f"\nREADY\n  video: {out_file}\n  sheet: {sheet}\n")

if __name__ == '__main__':
    main()
