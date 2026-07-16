"""Config-driven montage builder for all shorts (generalised from short-04).

Usage:  python scripts/make_short.py 01 [--skip-text]

Reads shorts/configs/<id>.json:
{
  "source": "podcast/podcast-full-1080.mp4",   # 1080p full podcast
  "segments_full": [[a, b], ...],               # windows in FULL-podcast seconds
  "music": "tension-candidate.mp3",
  "music_vol": 0.18,
  "face_crop_x": 460,                            # native 1080x1080 window x
  "fixups": {"ARP": "ERP"},                      # per-word literal replaces
  "drop": ["yaring"],                            # vtt words to delete
  "money": ["75", "1500"],                       # digit plates
  "overrides": [ {"start": 27.5,"end":28.7,"text":"1500","money":true} ],
  "broll_map": [ {"start":0,"end":6,"file":"FACE","inpoint":0,"label":"..."}, ... ]
}

Design (same laws as short-04):
  - captions from podcast.uz.vtt (real Uzbek + word timing), sliced to the cut.
  - FACE plans: native 1080x1080 card (no upscale) over a blurred cover of the
    same frame -> crisp face. B-roll: full-bleed lanczos.
  - alpha text webm decoded with -c:v libvpx (else black wall).
  - filter-graph concat (not concat demuxer -> preserves timing).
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
BUILD = PROJECT / "build"          # intermediates (gitignored, rebuildable)
VTT = PROJECT / "podcast" / "podcast.uz.vtt"


def run(cmd, label, cwd=PROJECT):
    print(f"=== {label} ===", flush=True)
    r = subprocess.run([str(c) for c in cmd], cwd=cwd)
    if r.returncode != 0:
        sys.exit(f"FAIL: {label}")


def check_output(path, min_bytes=10_000):
    p = Path(path)
    if not p.exists() or p.stat().st_size < min_bytes:
        sys.exit(f"FAIL: output missing/too small: {path}")


class Short:
    def __init__(self, sid):
        self.sid = sid
        self.cfg = json.loads((SHORTS / "configs" / f"{sid}.json").read_text(encoding="utf-8"))
        self.source = PROJECT / self.cfg["source"]
        self.segments = [tuple(s) for s in self.cfg["segments_full"]]
        BUILD.mkdir(exist_ok=True)
        self.cut = BUILD / f"{sid}-cut.mp4"
        self.words = BUILD / f"{sid}-words.json"
        self.music = PROJECT / "assets" / "music" / self.cfg.get("music", "tension-candidate.mp3")
        self.music_vol = self.cfg.get("music_vol", 0.18)
        self.face_x = self.cfg.get("face_crop_x", 460)
        self.total = sum(b - a for a, b in self.segments)

    def build_cut(self):
        parts, maps = [], ""
        for i, (a, b) in enumerate(self.segments):
            parts.append(f"[0:v]trim={a}:{b},setpts=PTS-STARTPTS[v{i}];"
                         f"[0:a]atrim={a}:{b},asetpts=PTS-STARTPTS[a{i}];")
            maps += f"[v{i}][a{i}]"
        fc = "".join(parts) + f"{maps}concat=n={len(self.segments)}:v=1:a=1[v][a]"
        run([FFMPEG, "-y", "-v", "error", "-i", self.source,
             "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
             "-c:v", "libx264", "-crf", "18", "-preset", "medium",
             "-c:a", "aac", "-b:a", "192k", self.cut], f"[{self.sid}] cut")
        check_output(self.cut, 300_000)

    def gen_words(self):
        out = vtt_words.build_cut_words(
            VTT, self.segments,
            fixups=self.cfg.get("fixups", {}),
            money=set(self.cfg.get("money", [])),
            drop=self.cfg.get("drop", []),
            overrides=self.cfg.get("overrides", []))
        self.words.write_text(json.dumps(
            {"language": "uz", "source": "podcast.uz.vtt sliced", "words": out},
            ensure_ascii=False, indent=2), encoding="utf-8")
        plates = [w["word"] for w in out if w["word"] in set(self.cfg.get("money", []))]
        print(f"[{self.sid}] words: {len(out)} over {self.total:.1f}s, plates={plates}")

    def render_text(self):
        pub = TEXTENGINE / "public"
        shutil.copy(self.words, pub / f"{self.sid}-words.json")
        shutil.copy(self.cut, pub / "sample-video.mp4")
        out = BUILD / f"{self.sid}-layer.webm"
        run(["npx.cmd", "remotion", "render", "CaptionedVideo", out,
             "--props", json.dumps({"subtitlesFile": f"{self.sid}-words.json"}),
             "--gl=angle", "--codec=vp8",
             "--pixel-format=yuva420p", "--image-format=png"],
            f"[{self.sid}] remotion text layer", cwd=TEXTENGINE)
        check_output(out, 30_000)

    def composite(self):
        plans = self.cfg["broll_map"]
        if abs(plans[-1]["end"] - self.total) > 0.25:
            sys.exit(f"FAIL: broll end {plans[-1]['end']} != cut total {self.total:.2f}")
        out = SHORTS / f"short-{self.sid}.mp4"
        sheet = SHORTS / f"short-{self.sid}-sheet.jpg"
        cmd = [FFMPEG, "-y", "-v", "error"]
        parts = []
        for i, p in enumerate(plans):
            dur = p["end"] - p["start"]
            if p["file"] == "FACE":
                f, inp = self.cut, p["start"]
            else:
                f, inp = PROJECT / p["file"], p.get("inpoint", 0)
                if not f.exists():
                    sys.exit(f"FAIL: broll missing: {f}")
            cmd += ["-ss", f"{inp}", "-t", f"{dur:.3f}", "-i", f]
            if p["file"] == "FACE":
                parts.append(
                    f"[{i}:v]split=2[b{i}][g{i}];"
                    f"[b{i}]scale=1080:1920:force_original_aspect_ratio=increase,"
                    f"crop=1080:1920,boxblur=24:3,eq=brightness=-0.06[bb{i}];"
                    f"[g{i}]crop=1080:1080:{self.face_x}:0[gg{i}];"
                    f"[bb{i}][gg{i}]overlay=(W-w)/2:320,fps=30,"
                    f"setpts=PTS-STARTPTS[p{i}];")
            else:
                parts.append(
                    f"[{i}:v]scale=1080:1920:force_original_aspect_ratio=increase:"
                    f"flags=lanczos,crop=1080:1920,fps=30,setpts=PTS-STARTPTS[p{i}];")
        n = len(plans)
        fc = "".join(parts)
        fc += "".join(f"[p{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[bv];"
        fc += (f"[{n}:v]setpts=PTS-STARTPTS[txt];"
               "[bv][txt]overlay=0:0:eof_action=pass[vout];"
               f"[{n+1}:a]volume=1.0[voice];"
               f"[{n+2}:a]volume={self.music_vol},"
               f"afade=t=out:st={self.total-1.2}:d=1.2[music];"
               "[voice][music]amix=inputs=2:duration=first:normalize=0[aout]")
        cmd += ["-c:v", "libvpx", "-i", BUILD / f"{self.sid}-layer.webm"]
        cmd += ["-i", self.cut, "-i", self.music]
        cmd += ["-filter_complex", fc, "-map", "[vout]", "-map", "[aout]",
                "-t", f"{self.total:.2f}",
                "-c:v", "libx264", "-crf", "18", "-preset", "medium",
                "-c:a", "aac", "-b:a", "192k", "-pix_fmt", "yuv420p", out]
        run(cmd, f"[{self.sid}] composite")
        check_output(out, 800_000)
        run([FFMPEG, "-y", "-v", "error", "-i", out,
             "-vf", "fps=0.45,scale=216:-1,tile=5x4", "-frames:v", "1", sheet],
            f"[{self.sid}] contact sheet")
        print(f"\n[{self.sid}] READY {out}\n  sheet: {sheet}  dur~{self.total:.1f}s")


def main():
    sid = sys.argv[1]
    s = Short(sid)
    if not s.cut.exists() or "--force-cut" in sys.argv:
        s.build_cut()
    s.gen_words()
    if not ("--skip-text" in sys.argv and (BUILD / f"{sid}-layer.webm").exists()):
        s.render_text()
    s.composite()


if __name__ == "__main__":
    main()
