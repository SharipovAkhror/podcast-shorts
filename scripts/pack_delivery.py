"""Pack a finished short into delivery/short-NN/ + ZIP for Telegram.

Usage:
  PYTHONUTF8=1 python scripts/pack_delivery.py 01
"""
from __future__ import annotations

import json
import shutil
import sys
import zipfile
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
SHORTS = PROJECT / "shorts"
DELIVERY = PROJECT / "delivery"


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("usage: python scripts/pack_delivery.py NN")
    sid = sys.argv[1].zfill(2)
    video = SHORTS / f"short-{sid}.mp4"
    cover = SHORTS / f"short-{sid}-cover.jpg"
    publish = SHORTS / f"short-{sid}-publish.md"
    cfg_path = PROJECT / "shorts" / "configs" / f"{sid}.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
    if not video.exists():
        sys.exit(f"missing {video}")

    out_dir = DELIVERY / f"short-{sid}"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)

    # 01 video
    shutil.copy2(video, out_dir / "01-video.mp4")
    # 02 cover
    if cover.exists():
        shutil.copy2(cover, out_dir / "02-cover.jpg")
    else:
        # fallback: try sheet
        sheet = SHORTS / f"short-{sid}-sheet.jpg"
        if sheet.exists():
            shutil.copy2(sheet, out_dir / "02-cover.jpg")

    # Parse publish.md into split txts if present
    post = ""
    music = ""
    how = ""
    links = ""
    if publish.exists():
        raw = publish.read_text(encoding="utf-8")
        post = raw
    else:
        post = f"short-{sid}\n(добавь описание)\n"

    (out_dir / "03-POST.txt").write_text(
        _extract_post(post) if publish.exists() else post,
        encoding="utf-8",
    )
    (out_dir / "04-MUSIC.txt").write_text(
        _extract_music(post) if publish.exists() else "See publish card.\n",
        encoding="utf-8",
    )
    (out_dir / "05-HOW-TO.txt").write_text(_howto(), encoding="utf-8")
    (out_dir / "06-LINKS.txt").write_text(
        _links_default(cfg),
        encoding="utf-8",
    )
    (out_dir / "README.txt").write_text(
        _readme(sid),
        encoding="utf-8",
    )

    zip_path = DELIVERY / f"short-{sid}.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(out_dir.iterdir()):
            zf.write(f, arcname=f"short-{sid}/{f.name}")

    size_mb = zip_path.stat().st_size / 1e6
    print(f"OK folder: {out_dir}")
    print(f"OK zip:    {zip_path}  ({size_mb:.1f} MB)")
    print("Telegram: send ZIP or send 01-video.mp4 + 02-cover.jpg + 03-POST.txt")


def _extract_post(md: str) -> str:
    """Clean, paste-ready IG caption ONLY (owner 2026-07-17: the copy field
    must contain the description and nothing else — no labels/instructions).

    Pulls the fenced ``` blocks inside the '## Описание' section of publish.md
    (hook / body / hashtags) and joins them with blank lines. Labels like
    '**Хук:**' live outside the fences and are dropped.
    """
    lines = md.splitlines()
    # isolate the Описание section (until the next '## ' heading)
    start = next((i for i, l in enumerate(lines)
                  if l.strip().lower().startswith("## опис")), None)
    if start is None:
        section = lines
    else:
        end = next((i for i in range(start + 1, len(lines))
                    if lines[i].startswith("## ")), len(lines))
        section = lines[start + 1:end]

    blocks, cur, inside = [], [], False
    for l in section:
        if l.strip().startswith("```"):
            if inside:
                blocks.append("\n".join(cur).strip())
                cur = []
            inside = not inside
            continue
        if inside:
            cur.append(l)
    caption = "\n\n".join(b for b in blocks if b)
    return (caption + "\n") if caption else md.strip() + "\n"


def _extract_music(md: str) -> str:
    """Pull the '## Музыка' section verbatim (real track per ролик, not hardcoded)."""
    lines = md.splitlines()
    start = next((i for i, l in enumerate(lines)
                  if l.strip().lower().startswith("## муз")), None)
    out = ["=== MUSIC ===\n\n"]
    if start is not None:
        end = next((i for i in range(start + 1, len(lines))
                    if lines[i].startswith("## ")), len(lines))
        out.append("\n".join(lines[start + 1:end]).strip() + "\n")
    else:
        out.append(md)
    out.append("\nRule: free bed stays in mp4. Non-free -> strip bed + write IG track name here.\n")
    return "".join(out)


def _howto() -> str:
    return """=== КАК ЗАЛИТЬ В INSTAGRAM (телефон) ===

1. Открой Telegram → сохрани 01-video.mp4 в Галерею (и 02-cover.jpg).
2. Instagram → + → Reels → выбери 01-video.mp4.
3. Обложка: выбери из галереи 02-cover.jpg (или кадр из ролика).
4. Описание: скопируй из 03-POST.txt (сначала hook, пустая строка, body, hashtags).
5. Музыка:
   - если в 04-MUSIC написано «In file: YES» — можно оставить как есть;
   - если хочешь тренд: Нота → В тренде → calm track → Camera 100 / Music 1–5.
6. Проверь safe-zone (текст не под кнопками).
7. Время: Вт–Чт 12–14 или 20–22 (Ташкент).
8. Опубликуй.

Полный гайд проекта: PUBLISH-GUIDE.md (в репо).
"""


def _links_default(cfg: dict | None = None) -> str:
    cfg = cfg or {}
    yt = cfg.get("yt_url") or "(вставь youtu.be/… эпизода)"
    chan = cfg.get("yt_channel", "")
    tail = f"  ({chan})" if chan else ""
    return f"""=== LINKS ===

YouTube full episode: {yt}{tail}
Brand: O·TIZIM — Direct Instagram for questions
Site: (если нужен — вставь)
"""


def _readme(sid: str) -> str:
    return f"""DELIVERY PACK · short-{sid}
O·TIZIM Reels factory

Содержимое:
  01-video.mp4   — ролик
  02-cover.jpg   — обложка
  03-POST.txt    — текст поста (копировать)
  04-MUSIC.txt   — музыка / права / IG
  05-HOW-TO.txt  — как залить
  06-LINKS.txt   — ссылки

Как отправить в Telegram:
  • Один файл: short-{sid}.zip (если < 2 GB)
  • Или по отдельности: video + cover + 03-POST.txt

Не публикуй sheet/preview — только 01 + 02 + тексты.
"""


if __name__ == "__main__":
    main()
