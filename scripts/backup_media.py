"""Backup of non-git media/assets into one dated zip.

Git holds only the "brain" (docs/scripts). This zips the local "hands/raw"
so the owner can upload one file to Google Drive / external disk.

Usage:
  PYTHONUTF8=1 python scripts/backup_media.py            # -> build/backup/
  PYTHONUTF8=1 python scripts/backup_media.py D:/backups # custom out dir

Included (skips missing dirs silently): assets/music, assets/sfx, assets/broll,
assets/icons, assets/lottie, podcast vtt/transcripts (NOT huge mp4 - relist
those via yt-dlp per TOOLS.md), shorts/configs, style/profiles, .env.example.
Heavy sources (podcast/*.mp4, build/, tools/, node_modules) are NOT included
on purpose - see PORTABILITY.md how to restore them.
"""
import sys
import zipfile
from datetime import date
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent

INCLUDE_DIRS = [
    "assets/music",
    "assets/sfx",
    "assets/broll",
    "assets/icons",
    "assets/lottie",
    "shorts/configs",
    "style/profiles",
]
INCLUDE_GLOBS = [
    ("podcast", "*.vtt"),
    ("podcast", "*.txt"),
    ("", ".env.example"),
]


def main() -> None:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else PROJECT / "build" / "backup"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"media-backup-{date.today().isoformat()}.zip"

    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in INCLUDE_DIRS:
            root = PROJECT / rel
            if not root.exists():
                continue
            for f in root.rglob("*"):
                if f.is_file():
                    z.write(f, f.relative_to(PROJECT))
                    n += 1
        for rel, pattern in INCLUDE_GLOBS:
            root = PROJECT / rel if rel else PROJECT
            for f in root.glob(pattern):
                if f.is_file():
                    z.write(f, f.relative_to(PROJECT))
                    n += 1

    mb = out.stat().st_size / 1e6
    print(f"OK: {out} ({n} files, {mb:.1f} MB)")
    print("Upload this zip to Google Drive / external disk. Heavy sources")
    print("(podcast mp4, tools/) are re-downloadable - see PORTABILITY.md.")


if __name__ == "__main__":
    main()
