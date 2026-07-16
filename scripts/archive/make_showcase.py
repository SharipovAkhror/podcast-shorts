"""ШОУКЕЙС «2 недели -> 3 минуты» — все приёмы сразу (решение владельца 2026-07-15).

Тайминги плашек берутся ИЗ aligned.json по словам-триггерам (не хардкод!).
  python scripts/make_showcase.py
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
FFMPEG = PROJECT / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"
PY = sys.executable

TRIM_START, TRIM_END, CROP_X = 6.5, 45.6, 350  # 350: лицо в центре квадрата
DUR = TRIM_END - TRIM_START


def run(cmd: list[str], label: str) -> None:
    print(f"=== {label} ===", flush=True)
    if subprocess.run(cmd, cwd=PROJECT).returncode != 0:
        sys.exit(f"FAIL: {label}")


def word_time(words: list[dict], token: str) -> float:
    for w in words:
        if w["word"].lower().lstrip("~").startswith(token):
            return w["start"] - TRIM_START
    sys.exit(f"триггер не найден: {token}")


def main() -> None:
    sh, mocks = PROJECT / "shorts", PROJECT / "assets" / "mocks"
    ass = sh / "showcase.ass"
    base, out, sheet = sh / "_sc_base.mp4", sh / "showcase.mp4", sh / "showcase-sheet.jpg"

    run([PY, "scripts/align_words.py", "podcast/showcase-words.json",
         "shorts/showcase-text.txt", "podcast/showcase-aligned.json",
         "--start-idx", "18", "--end-idx", "112"], "align")

    words = json.loads((PROJECT / "podcast/showcase-aligned.json").read_text(encoding="utf-8"))["words"]
    t_hafta = word_time(words, "ikki")      # плашка «2 HAFTA»
    t_daq = word_time(words, "uch")         # счётчик «3 DAQIQA»
    t_heart = DUR * 0.65
    lb1_dur = 7 * 3 / 30 + 0.6              # «2 HAFTA»: 7 глифов x 3 кадра + hold
    cnt_dur = (6 * 2 + 3) / 30 + 0.8        # счётчик 9->3 + hold
    print(f"триггеры: 2HAFTA={t_hafta:.2f} 3DAQIQA={t_daq:.2f} heart={t_heart:.2f}")

    run([PY, "scripts/build_ass_buildup.py", "podcast/showcase-aligned.json", str(ass),
         "--start", str(TRIM_START), "--end", str(TRIM_END), "--lead", "0.1",
         "--font-size", "76", "--margin-v", "340",
         "--keys-file", "shorts/showcase-keys.txt"], "ASS (spk-стили + ключи)")

    run([PY, "scripts/make_letterbuild_clip.py", "--text", "2 HAFTA", "--color", "white",
         "--size", "120", "--per-glyph", "0.07", "--hold", "0.6", "--cy", "720",
         "--out", str(mocks / "sc-hafta.mov")], "плашка 2 HAFTA")
    run([PY, "scripts/make_overlay_fx.py", "--mode", "counter", "--target", "3",
         "--suffix", "DAQIQA", "--size", "170", "--hold", "0.8",
         "--out", str(mocks / "sc-counter.mov")], "счётчик 3 DAQIQA")
    run([PY, "scripts/make_overlay_fx.py", "--mode", "heart", "--dur", "2.0",
         "--out", str(mocks / "sc-heart.mov")], "CTA сердечко")
    run([PY, "scripts/make_overlay_fx.py", "--mode", "logoshine", "--dur", "7.0",
         "--out", str(mocks / "sc-logo.mov")], "логотип с бликом")

    run([PY, "scripts/render_lux.py", "podcast/showcase-raw.mp4", str(ass), str(base),
         "--trim-start", str(TRIM_START), "--trim-end", str(TRIM_END),
         "--crop-x", str(CROP_X),
         "--headline", "SKLAD LOYIHASI:|*2 HAFTA -> 3 DAQIQA", "--headline-hold", "6",
         "--music", "assets/music/motivational-1.mp3", "--music-db", "-20"], "LUX база")

    click, typing, whoosh = (str(PROJECT / "assets" / "sfx" / s) for s in
                             ("click.mp3", "typing.mp3", "whoosh.mp3"))
    d1a, d1b = t_hafta, t_hafta + lb1_dur + 0.1
    d2a, d2b = t_daq - 0.15, t_daq + cnt_dur + 0.1
    sil_a, sil_b = t_daq - 1.25, t_daq - 0.12   # full-stop тишина перед цифрой
    ms1, ms2 = int(t_hafta * 1000), int(t_daq * 1000)
    fc = (
        f"[0:v]setpts=PTS-STARTPTS[b0];"
        f"[1:v]format=rgba,setpts=PTS-STARTPTS+{t_hafta}/TB[p1];"
        f"[2:v]format=rgba,setpts=PTS-STARTPTS+{t_daq}/TB[p2];"
        f"[3:v]format=rgba,setpts=PTS-STARTPTS+{t_heart}/TB[ht];"
        f"[4:v]format=rgba,setpts=PTS-STARTPTS[lg];"
        f"[b0]drawbox=x=0:y=420:w=1080:h=1080:color=black@0.55:t=fill:"
        f"enable='between(t,{d1a},{d1b})+between(t,{d2a},{d2b})'[dim];"
        f"[dim][p1]overlay=0:0:eof_action=pass[v1];"
        f"[v1][p2]overlay=0:0:eof_action=pass[v2];"
        f"[v2][ht]overlay=0:0:eof_action=pass[v3];"
        f"[v3][lg]overlay=0:0:shortest=1[vout];"
        # плавный дакинг перед цифрой: трапеция с рампами 0.2с, дно 35% (не тишина-обрыв)
        f"[0:a]volume='1-0.65*min(1,max(0,(t-{sil_a})/0.2))*min(1,max(0,({sil_b}-t)/0.2))'"
        f":eval=frame[a0];"
        f"[5:a]atrim=0:0.12,volume=0.5,adelay={ms1}|{ms1}[c1];"
        f"[5:a]atrim=0:0.12,volume=0.5,adelay={ms2}|{ms2}[c2];"
        f"[6:a]atrim=0:0.9,volume=0.22,adelay={ms1}|{ms1}[t1];"
        f"[6:a]atrim=0:0.6,volume=0.25,adelay={ms2}|{ms2}[t2];"
        f"[7:a]atrim=0:0.55,volume=0.28,adelay={ms2}|{ms2}[w2];"
        f"[a0][c1][c2][t1][t2][w2]amix=inputs=6:duration=first:normalize=0,"
        f"alimiter=limit=0.95[aout]"
    )
    run([str(FFMPEG), "-y", "-v", "error",
         "-i", str(base), "-i", str(mocks / "sc-hafta.mov"), "-i", str(mocks / "sc-counter.mov"),
         "-i", str(mocks / "sc-heart.mov"), "-stream_loop", "-1", "-i", str(mocks / "sc-logo.mov"),
         "-i", click, "-i", typing, "-i", whoosh,
         "-filter_complex", fc, "-map", "[vout]", "-map", "[aout]", "-t", str(DUR),
         "-c:v", "libx264", "-crf", "17", "-preset", "medium",
         "-c:a", "aac", "-b:a", "192k", "-pix_fmt", "yuv420p", str(out)], "композит")

    run([str(FFMPEG), "-y", "-v", "error", "-i", str(out),
         "-vf", "fps=0.55,scale=216:-1,tile=5x5", "-frames:v", "1", str(sheet)], "лист")
    base.unlink(missing_ok=True)

    ok = out.exists() and out.stat().st_size > 1_000_000
    print(f"\n{'READY' if ok else 'BROKEN'}\n  {out}\n  {sheet}\n"
          f"  плашки: 2HAFTA@{t_hafta:.2f}s  3DAQIQA@{t_daq:.2f}s  heart@{t_heart:.1f}s")
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
