"""make_proxy.py - ДВА РАЗНЫХ инструмента в одном: прокси для Gemini и мастер для транспорта.

Ответ на вопрос владельца «какой инструмент снизит вес роликов без потери
качества»: честный ответ - таких задач ДВЕ, и путать их дорого.

  --for gemini   ОДНОРАЗОВЫЙ прокси для анализа (Gemini = ГЛАЗА).
                 Агрессивно: длинная сторона 720 px, 2 fps, моно 16 кГц 32 кбит/с.
                 Потеря качества здесь НЕ ВАЖНА: Gemini по умолчанию сэмплирует
                 ~1 кадр/с и внутри всё равно жмёт кадр до ~71 токена.
                 Цель = самый маленький файл, который ещё отвечает на визуальные
                 вопросы (кто в кадре, план, свет, что на экране).
                 Такой файл НЕЛЬЗЯ монтировать. Это мусор для выброса.

  --for master   Транспортный мастер (перегнать через Telegram-документ, диск,
                 отдать монтажёру). Визуально прозрачный CRF-18, разрешение,
                 fps и качество звука СОХРАНЯЮТСЯ.
                 ВАЖНО: для финального монтажа мастером остаётся ОРИГИНАЛ.
                 Это перекодировка - она НЕ бесплатна, просто незаметна глазом.
                 Оригинал никогда не перезаписывается.

Закон разделения труда (стоимость): Gemini = глаза, локальный faster-whisper
large-v3-turbo = уши (слова и тайминги), сильная модель = только синтез поверх
их выводов. Поэтому прокси для Gemini можно резать по звуку без сожаления:
слова и тайминги берёт whisper с ОРИГИНАЛА, а не с прокси.

ЧЕСТНО О ТОКЕНАХ (измерено 2026-07-26 на реальном ключе проекта): вес файла
НЕ влияет на квоту Gemini. Токены считаются от ДЛИТЕЛЬНОСТИ:
  видео = 71 токен x кадр (кадров = длительность x fps сэмплинга, по умолч. 1.0)
  звук  = 32 токена/с - берётся с длительности ДАЖЕ если дорожки звука нет.
Прокси экономит байты и время загрузки, а НЕ квоту. Квоту экономят два рычага:
  1) один запрос на ЭПИЗОД, а не на клип (1 запрос = 1 RPD, хоть 6 с, хоть 3 ч);
  2) video_metadata.fps = 0.2 в самом запросе (измерено: -4.7x видео-токенов).

Примеры:
  PYTHONUTF8=1 python scripts/make_proxy.py --for gemini inbox/clients/acme/raw
  PYTHONUTF8=1 python scripts/make_proxy.py --for gemini clip.mov --box 1080 --crf 26
  PYTHONUTF8=1 python scripts/make_proxy.py --for master "D:/iphone/IMG_0042.MOV"
  PYTHONUTF8=1 python scripts/make_proxy.py --for gemini inbox -r --dry-run
  PYTHONUTF8=1 python scripts/make_proxy.py --selftest

Длительность/разрешение читаются из stderr `ffmpeg -i` (ffprobe в проекте
считается недоступным - GOTCHAS X3; тот же приём документирован в
scripts/make_short.py:124-125 и применён в scripts/factory_sfx_durations.py:15,
scripts/factory_pull2.py:357).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
FFMPEG = PROJECT / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"
OUT_DEFAULT = PROJECT / "build" / "proxies"
INDEX_NAME = "_index.json"

# --- измеренная модель токенов Gemini (RECON 2026-07-26, gemini-3-flash-preview)
TOK_FRAME_DEFAULT = 71   # default == MEDIA_RESOLUTION_LOW == MEDIUM
TOK_FRAME_HIGH = 269     # только HIGH дороже, x3.79
TOK_AUDIO_SEC = 32       # берётся с длительности даже без аудио-дорожки
CTX_LIMIT = 1_048_576    # окно обеих моделей-кандидатов
COUNTTOKENS_OVERESTIMATE = 1.12  # countTokens завышает ~12% против биллинга

VIDEO_EXT = {
    ".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm", ".mts", ".m2ts",
    ".mpg", ".mpeg", ".3gp", ".wmv", ".flv", ".ts", ".insv",
}
# Папки, куда прокси писать ЗАПРЕЩЕНО (это витрина и сырьё владельца).
FORBIDDEN_OUT = ("shorts", "inbox", "podcast", "assets", "clients", "style",
                 "textengine", "tools", "research", "archive")

RE_DUR = re.compile(r"Duration: (\d+):(\d+):([\d.]+)")
RE_VLINE = re.compile(r"^\s*Stream #\d+:\d+.*?: Video: .*$", re.M)
RE_ALINE = re.compile(r"^\s*Stream #\d+:\d+.*?: Audio: .*$", re.M)
RE_DIMS = re.compile(r"(?<![\dx])(\d{2,5})x(\d{2,5})(?![\dx])")
RE_FPS = re.compile(r"([\d.]+) fps")
RE_ROT = re.compile(r"rotation of (-?[\d.]+) degrees")
RE_PIXFMT = re.compile(r"\b(yuv[0-9a-z]+|nv1[22]|p010[a-z]*|gbr[0-9a-z]*|"
                       r"rgb[0-9a-z]*|bgr[0-9a-z]*|gray[0-9a-z]*)\b")
RE_VCODEC = re.compile(r": Video: ([^\s,(]+)")


# ---------------------------------------------------------------- утилиты

def sh(cmd, binary: bool = False) -> subprocess.CompletedProcess:
    """Запуск с перехватом вывода (для проб и проверок)."""
    if binary:
        return subprocess.run([str(c) for c in cmd], capture_output=True)
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def mb(n: int) -> float:
    return n / 1e6


def fmt_mb(n: int) -> str:
    """Мелкие файлы (SFX, короткие прокси) в двух знаках выглядят как 0.01 - врёт."""
    v = mb(n)
    return f"{v:.3f}" if 0 < v < 0.1 else f"{v:.2f}"


def hms(sec: float) -> str:
    if sec <= 0:
        return "?"
    m, s = divmod(sec, 60)
    h, m = divmod(int(m), 60)
    if h:
        return f"{h}:{m:02d}:{s:04.1f}"
    return f"{m}:{s:04.1f}"


def clip_name(name: str, width: int) -> str:
    return name if len(name) <= width else name[: width - 1] + "~"


# ---------------------------------------------------------------- проба (без ffprobe)

def probe(path: Path) -> dict:
    """Длительность/разрешение/fps из stderr `ffmpeg -i` - ffprobe не нужен.

    `ffmpeg -i` без выходного файла всегда возвращает код 1 - это норма,
    нас интересует только текст о входе (строки Duration / Stream).
    """
    r = sh([FFMPEG, "-nostdin", "-hide_banner", "-i", path])
    err = (r.stderr or "") + (r.stdout or "")
    out = {"dur": 0.0, "w": 0, "h": 0, "ew": 0, "eh": 0, "fps": 0.0,
           "codec": "?", "pix_fmt": "?", "has_audio": False, "rotation": 0.0,
           "hdr": False, "ok": False, "err": ""}

    m = RE_DUR.search(err)
    if m:
        out["dur"] = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))

    vline = RE_VLINE.search(err)
    if vline:
        line = vline.group(0)
        out["codec"] = (RE_VCODEC.search(line) or [None, "?"])[1]
        d = RE_DIMS.search(line)
        if d:
            out["w"], out["h"] = int(d.group(1)), int(d.group(2))
        f = RE_FPS.search(line)
        if f:
            out["fps"] = float(f.group(1))
        p = RE_PIXFMT.search(line)
        if p:
            out["pix_fmt"] = p.group(1)
        out["hdr"] = any(t in line for t in ("bt2020", "smpte2084", "arib-std-b67"))

    out["has_audio"] = bool(RE_ALINE.search(err))
    rot = RE_ROT.search(err)
    if rot:
        out["rotation"] = float(rot.group(1))

    # ffmpeg сам поворачивает картинку при декоде (autorotate) -> эффективные
    # размеры для iPhone-съёмки с displaymatrix отличаются от строки Stream.
    w, h = out["w"], out["h"]
    if abs(out["rotation"]) % 180 == 90:
        w, h = h, w
    out["ew"], out["eh"] = w, h

    out["ok"] = out["dur"] > 0 and out["ew"] > 0
    if not out["ok"]:
        tail = [ln for ln in err.splitlines() if ln.strip()][-3:]
        out["err"] = " | ".join(t.strip() for t in tail)[:300]
    return out


# ---------------------------------------------------------------- оценка токенов

def tokens(dur: float, sample_fps: float = 1.0) -> dict:
    """Измеренная формула: video = 71 x кадры, audio = 32 x секунды."""
    frames = max(1, round(dur * sample_fps))
    vid = TOK_FRAME_DEFAULT * frames
    aud = round(TOK_AUDIO_SEC * dur)
    high = TOK_FRAME_HIGH * frames
    frames_low = max(1, round(dur * 0.2))
    return {
        "frames": frames,
        "video": vid,
        "audio": aud,
        "total": vid + aud,
        "high_total": high + aud,
        "fps02_total": TOK_FRAME_DEFAULT * frames_low + aud,
        "pct_ctx": 100.0 * (vid + aud) / CTX_LIMIT,
    }


# ---------------------------------------------------------------- построение команд

def fit_box(w: int, h: int, box: int):
    """Вписать в квадрат box x box без апскейла. None = масштаб не нужен."""
    if max(w, h) <= box:
        return None
    s = box / float(max(w, h))
    nw = max(2, int(round(w * s / 2.0)) * 2)
    nh = max(2, int(round(h * s / 2.0)) * 2)
    return nw, nh


def build_cmd(mode: str, src: Path, dst: Path, p: dict, a) -> tuple[list, dict, list]:
    notes: list[str] = []
    if mode == "gemini":
        crf = a.crf if a.crf is not None else 30
        fps = a.fps if a.fps is not None else 2.0
        scaled = fit_box(p["ew"], p["eh"], a.box)
        vf = []
        if fps > 0 and (p["fps"] <= 0 or fps < p["fps"]):
            vf.append(f"fps={fps:g}")
        elif fps > 0 and p["fps"] > 0 and fps >= p["fps"]:
            notes.append(f"fps источника {p['fps']:g} <= запрошенных {fps:g} -> fps не меняем")
            fps = p["fps"]
        if scaled:
            vf.append(f"scale={scaled[0]}:{scaled[1]}:flags=area")
        else:
            notes.append(f"{p['ew']}x{p['eh']} уже <= --box {a.box} -> без масштаба")
        vf.append("format=yuv420p")
        # fps=0 значит «оставить как в источнике» - тогда шаг ключевых кадров
        # считаем от реального fps, иначе -g уехал бы в 2 кадра (файл распухнет).
        eff_fps = fps if fps > 0 else (p["fps"] or 30.0)
        if p["hdr"]:
            notes.append("HDR/BT.2020: прокси будет выцветшим (без tonemap) - формы "
                         "и текст видны, цвет по прокси НЕ судить")
        cmd = [FFMPEG, "-y", "-nostdin", "-v", "error", "-stats", "-i", src,
               "-map", "0:v:0", "-vf", ",".join(vf),
               "-c:v", "libx264", "-crf", str(crf), "-preset", a.preset or "veryfast",
               "-g", str(max(2, int(round(eff_fps * 10)))),  # keyframe ~каждые 10 c
               "-sn", "-dn", "-map_metadata", "-1"]
        audio = a.audio or "tiny"
        if audio == "none" or not p["has_audio"]:
            cmd += ["-an"]
            if audio != "none" and not p["has_audio"]:
                notes.append("в источнике нет звука")
        elif audio == "tiny":
            cmd += ["-map", "0:a:0?", "-c:a", "aac", "-ac", "1", "-ar", "16000",
                    "-b:a", "32k"]
        else:
            cmd += ["-map", "0:a:0?", "-c:a", "aac", "-b:a", "128k"]
        cmd += ["-movflags", "+faststart", dst]
        params = {"mode": mode, "crf": crf, "fps": eff_fps, "box": a.box,
                  "audio": audio, "preset": a.preset or "veryfast",
                  "out_w": (scaled or (p["ew"], p["eh"]))[0],
                  "out_h": (scaled or (p["ew"], p["eh"]))[1]}
        return cmd, params, notes

    # --- master: транспорт, визуально прозрачно, разрешение/fps как в источнике
    crf = a.crf if a.crf is not None else 18
    notes.append("МАСТЕР ДЛЯ ТРАНСПОРТА, не для монтажа: для финальной сборки "
                 "источником остаётся ОРИГИНАЛ")
    cmd = [FFMPEG, "-y", "-nostdin", "-v", "error", "-stats", "-i", src,
           "-map", "0:v:0", "-map", "0:a?",
           "-c:v", "libx264", "-crf", str(crf), "-preset", a.preset or "slow"]
    if a.pix_fmt:
        cmd += ["-pix_fmt", a.pix_fmt]
    elif any(b in p["pix_fmt"] for b in ("10le", "10be", "12le", "12be", "p010")) \
            or p["hdr"]:  # не ловим yuv410p по подстроке "10"
        notes.append(f"источник {p['pix_fmt']}{' HDR' if p['hdr'] else ''}: держим "
                     "10 бит (x264 High10) - Telegram/телефоны могут не проиграть; "
                     "нужен универсальный файл -> --pix-fmt yuv420p (и это уже "
                     "потеря, HDR схлопнется)")
    if p["rotation"]:
        notes.append(f"в источнике поворот {p['rotation']:g} deg - проверь "
                     "ориентацию прокси глазами (X7: exit 0 != успех)")
    cmd += ["-c:a", "aac", "-b:a", "192k", "-map_metadata", "0",
            "-movflags", "+faststart", dst]
    params = {"mode": mode, "crf": crf, "preset": a.preset or "slow",
              "pix_fmt": a.pix_fmt or p["pix_fmt"],
              "out_w": p["ew"], "out_h": p["eh"]}
    return cmd, params, notes


# ---------------------------------------------------------------- гейты

def verify_playable(path: Path, want_dur: float, out_fps: float = 0.0) -> tuple[bool, str]:
    """X7: exit 0 != успех. Декодируем реальный кадр + сверяем длительность.

    Допуск учитывает шаг кадра прокси: при fps=2 контейнер законно короче
    источника на ~0.5 c (последний кадр), при fps=1 - на ~1 c.
    """
    if not path.exists():
        return False, "файла нет"
    if path.stat().st_size < 1024:
        return False, f"файл {path.stat().st_size} B - мусор"
    r = sh([FFMPEG, "-nostdin", "-v", "error", "-i", path, "-frames:v", "1",
            "-f", "image2pipe", "-c:v", "mjpeg", "-"], binary=True)
    if r.returncode != 0:
        return False, f"кадр не декодируется (ffmpeg {r.returncode})"
    if len(r.stdout or b"") < 512:
        return False, f"кадр пустой ({len(r.stdout or b'')} B)"
    p2 = probe(path)
    if not p2["ok"]:
        return False, "проба прокси не читается"
    frame_step = 2.0 / out_fps if out_fps and out_fps > 0 else 0.0
    tol = max(0.5, want_dur * 0.02, frame_step)
    if want_dur > 0 and abs(p2["dur"] - want_dur) > tol:
        return False, (f"длительность {p2['dur']:.2f} c вместо {want_dur:.2f} c "
                       f"(допуск {tol:.2f})")
    return True, f"{len(r.stdout)} B кадр, {p2['dur']:.2f} c"


def guard_out_dir(out: Path) -> str | None:
    out = out.resolve()
    try:
        rel = out.relative_to(PROJECT)
    except ValueError:
        return None  # вне репозитория - дело владельца
    top = rel.parts[0] if rel.parts else ""
    if top in FORBIDDEN_OUT:
        return (f"FAIL: прокси нельзя писать в {top}/ - это витрина/сырьё. "
                f"Внутри репозитория разрешено только build/ (по умолчанию "
                f"{OUT_DEFAULT.relative_to(PROJECT).as_posix()}/)")
    if top != "build":
        return (f"FAIL: внутри репозитория прокси пишем только в build/, "
                f"а не в {rel.as_posix()}")
    return None


# ---------------------------------------------------------------- индекс (кэш)

def load_index(out: Path) -> dict:
    f = out / INDEX_NAME
    if not f.exists():
        return {}
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_index(out: Path, idx: dict) -> None:
    (out / INDEX_NAME).write_text(
        json.dumps(idx, ensure_ascii=False, indent=1, sort_keys=True),
        encoding="utf-8")


def src_stamp(src: Path) -> dict:
    st = src.stat()
    return {"src": str(src.resolve()), "src_bytes": st.st_size,
            "src_mtime": round(st.st_mtime, 3)}


# ---------------------------------------------------------------- сбор входа

def collect(paths: list[str], recursive: bool, out: Path) -> tuple[list, list]:
    files, skipped = [], []
    out_res = out.resolve()
    for raw in paths:
        p = Path(raw)
        if not p.is_absolute():
            p = (Path.cwd() / p) if (Path.cwd() / p).exists() else (PROJECT / p)
        if p.is_dir():
            it = sorted(p.rglob("*") if recursive else p.glob("*"))
            for f in it:
                if f.is_file() and f.suffix.lower() in VIDEO_EXT:
                    files.append(f)
        elif p.is_file():
            files.append(p)
        else:
            skipped.append((raw, "не найден"))
    keep = []
    seen = set()
    for f in files:
        r = f.resolve()
        if r in seen:
            continue
        seen.add(r)
        if out_res in r.parents:
            skipped.append((f.name, "лежит в папке прокси"))
            continue
        if ".gemini." in f.name or ".master." in f.name:
            skipped.append((f.name, "это уже прокси"))
            continue
        keep.append(f)
    return keep, skipped


# ---------------------------------------------------------------- один файл

def process(src: Path, mode: str, out: Path, idx: dict, a) -> dict:
    p = probe(src)
    row = {"name": src.name, "src": str(src), "src_bytes": src.stat().st_size,
           "dur": p["dur"], "src_res": f"{p['ew']}x{p['eh']}" if p["ok"] else "?",
           "src_fps": p["fps"], "out_res": "-", "out_bytes": 0,
           "status": "", "note": "", "notes": []}
    if not p["ok"]:
        row["status"] = "FAIL-PROBE"
        row["note"] = p["err"] or "ffmpeg не прочитал вход"
        return row

    dst = out / f"{src.stem}.{mode}.mp4"
    # ГЕЙТ: оригинал неприкосновенен. Две проверки:
    #  1) выход буквально совпал с входом;
    #  2) вход лежит В папке прокси - иначе можно случайно жать прокси прокси
    #     и накапливать мусор рядом с оригиналом.
    if dst.resolve() == src.resolve():
        row["status"] = "FAIL-INPLACE"
        row["note"] = "выход совпал с оригиналом - отказ (оригинал неприкосновенен)"
        return row
    if src.parent.resolve() == out.resolve():
        row["status"] = "FAIL-INPLACE"
        row["note"] = ("источник лежит в папке прокси - отказ (прокси с прокси "
                       "не делаем, оригиналы держим отдельно)")
        return row

    cmd, params, notes = build_cmd(mode, src, dst, p, a)
    row["notes"] = notes
    row["out_res"] = f"{params['out_w']}x{params['out_h']}"

    # ГЕЙТ: коллизия имён (два разных источника с одинаковым stem).
    key = dst.name
    prev = idx.get(key)
    if prev and prev.get("src") and Path(prev["src"]) != src.resolve():
        row["status"] = "FAIL-COLLIDE"
        row["note"] = (f"имя {key} уже занято другим источником "
                       f"({Path(prev['src']).name}) - переименуй вход или --out")
        return row

    stamp = src_stamp(src)
    if a.dry_run:
        row["status"] = "DRY"
        vf = cmd[cmd.index("-vf") + 1] if "-vf" in cmd else "-"
        row["note"] = f"crf={params['crf']} vf={vf}"
        return row

    fresh = bool(prev and prev.get("src_bytes") == stamp["src_bytes"]
                 and prev.get("src_mtime") == stamp["src_mtime"]
                 and prev.get("params") == params)
    # Закэшированный ОТКАЗ: без этого батч каждый раз заново кодирует файл,
    # про который уже известно, что перекодировка тяжелее оригинала.
    if fresh and prev.get("refused") == "bigger" and not a.force:
        row["status"] = "SKIP-BIGGER"
        row["note"] = ("отказ закэширован: перекодировка тяжелее оригинала, "
                       "отправляй оригинал")
        return row

    if dst.exists() and not a.force:
        if fresh:
            row["out_bytes"] = dst.stat().st_size
            row["status"] = "SKIP-CACHED"
            row["note"] = "уже собран с теми же параметрами"
            return row
        if not prev and dst.stat().st_mtime >= src.stat().st_mtime:
            row["out_bytes"] = dst.stat().st_size
            row["status"] = "SKIP-MTIME"
            row["note"] = "нет записи в индексе, но прокси новее источника"
            return row
        row["notes"].append("прокси устарел (C1: stale cache) -> пересобираем")

    print(f"=== {mode}: {src.name} -> {dst.name} ===", flush=True)
    tmp = dst.with_suffix(".part.mp4")
    cmd = [c if c != dst else tmp for c in cmd]
    r = subprocess.run([str(c) for c in cmd], cwd=PROJECT)
    if r.returncode != 0:
        tmp.unlink(missing_ok=True)
        row["status"] = "FAIL-FFMPEG"
        row["note"] = f"ffmpeg код {r.returncode}"
        return row

    ok, why = verify_playable(tmp, p["dur"], params.get("fps", 0.0))
    if not ok:
        tmp.unlink(missing_ok=True)
        row["status"] = "FAIL-BROKEN"
        row["note"] = why
        return row

    got = tmp.stat().st_size
    # ГЕЙТ: прокси НЕ должен быть тяжелее оригинала.
    if got >= row["src_bytes"]:
        tmp.unlink(missing_ok=True)
        row["status"] = "SKIP-BIGGER"
        row["out_bytes"] = 0
        row["note"] = (f"прокси вышел {fmt_mb(got)} MB против {fmt_mb(row['src_bytes'])} MB "
                       f"оригинала -> удалён. Отправляй оригинал: он уже легче любой "
                       f"перекодировки")
        idx[key] = {**stamp, "out": dst.name, "out_bytes": 0,
                    "refused": "bigger", "refused_bytes": got,
                    "dur": round(p["dur"], 3), "src_res": row["src_res"],
                    "out_res": row["out_res"], "params": params,
                    "made": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        return row

    dst.unlink(missing_ok=True)
    tmp.replace(dst)
    row["out_bytes"] = dst.stat().st_size
    row["status"] = "OK"
    row["note"] = why
    idx[key] = {**stamp, "out": dst.name, "out_bytes": row["out_bytes"],
                "dur": round(p["dur"], 3), "src_res": row["src_res"],
                "out_res": row["out_res"], "params": params,
                "made": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    return row


# ---------------------------------------------------------------- отчёт

def report(rows: list, mode: str, out: Path, sample_fps: float) -> None:
    W = (26, 8, 11, 11, 9, 9, 7, 10, 12)
    head = ("ФАЙЛ", "ДЛИТ", "RES ИСХ", "RES ПРОКСИ", "MB ИСХ", "MB ПРОКСИ",
            "ВЫИГР", "ТОК@1fps", "СТАТУС")
    line = "-" * (sum(W) + len(W) - 1)
    print()
    print(f"ТАБЛИЦА ПРОКСИ  (--for {mode}, выход {out})")
    print(line)
    print(" ".join(h.ljust(w) for h, w in zip(head, W)))
    print(line)
    tot_src = tot_out = 0
    tot_dur = 0.0
    tok_sum = 0
    for r in rows:
        t = tokens(r["dur"], sample_fps) if r["dur"] > 0 else None
        ratio = "-"
        if r["out_bytes"] and r["src_bytes"]:
            ratio = f"{r['src_bytes'] / r['out_bytes']:.1f}x"
        cells = (
            clip_name(r["name"], W[0]),
            hms(r["dur"]),
            r["src_res"],
            r["out_res"] if r["status"] in ("OK", "DRY", "SKIP-CACHED", "SKIP-MTIME") else "-",
            fmt_mb(r["src_bytes"]),
            fmt_mb(r["out_bytes"]) if r["out_bytes"] else "-",
            ratio,
            f"{t['total']:,}" if t else "-",
            r["status"],
        )
        print(" ".join(str(c).ljust(w) for c, w in zip(cells, W)))
        tot_src += r["src_bytes"]
        tot_out += r["out_bytes"]
        tot_dur += r["dur"]
        tok_sum += t["total"] if t else 0
    print(line)
    tot_ratio = f"{tot_src / tot_out:.1f}x" if tot_out else "-"
    print(" ".join(str(c).ljust(w) for c, w in zip(
        (f"ИТОГО {len(rows)} файл(ов)", hms(tot_dur), "", "",
         fmt_mb(tot_src), fmt_mb(tot_out) if tot_out else "-",
         tot_ratio, f"{tok_sum:,}", ""), W)))
    print(line)

    for r in rows:
        if r["note"] or r["notes"]:
            print(f"  * {clip_name(r['name'], 40)}: {r['note']}")
            for n in r["notes"]:
                print(f"      - {n}")

    print()
    print("ОЦЕНКА GEMINI (от ДЛИТЕЛЬНОСТИ, вес файла на токены не влияет)")
    W2 = (26, 8, 8, 10, 10, 11, 8, 12, 12)
    head2 = ("ФАЙЛ", "ДЛИТ", "КАДРЫ", "VIDEO", "AUDIO", "ВСЕГО", "%1M", "@fps0.2", "HIGH res")
    line2 = "-" * (sum(W2) + len(W2) - 1)
    print(line2)
    print(" ".join(h.ljust(w) for h, w in zip(head2, W2)))
    print(line2)
    for r in rows:
        if r["dur"] <= 0:
            continue
        t = tokens(r["dur"], sample_fps)
        print(" ".join(str(c).ljust(w) for c, w in zip((
            clip_name(r["name"], W2[0]), hms(r["dur"]), f"{t['frames']:,}",
            f"{t['video']:,}", f"{t['audio']:,}", f"{t['total']:,}",
            f"{t['pct_ctx']:.2f}%", f"{t['fps02_total']:,}", f"{t['high_total']:,}",
        ), W2)))
    print(line2)
    if tot_dur > 0:
        t = tokens(tot_dur, sample_fps)
        print(f"Всё вместе одним запросом: {t['total']:,} токенов "
              f"({t['pct_ctx']:.2f}% окна 1 048 576), при fps=0.2 -> "
              f"{t['fps02_total']:,}.")
        print(f"countTokens завышает ~12% против биллинга -> планируй по "
              f"~{int(t['total'] * COUNTTOKENS_OVERESTIMATE):,}.")
    print()
    print("ЗАКОН КВОТЫ (измерено 2026-07-26):")
    print("  1 запрос = 1 RPD, хоть 6 с, хоть 3 ч -> НИКОГДА не по одному запросу")
    print("  на клип; один запрос на эпизод/чанк, все моменты одним ответом.")
    print("  Рычаг цены = video_metadata.fps (0.2 -> -4.7x видео-токенов).")
    print("  mediaResolution LOW/MEDIUM == default (ноль эффекта), а немой файл")
    print("  всё равно платит 32 ток/с - не глушить звук ради экономии.")
    print("  Files API держит загрузку 48 ч - потом file_uri мёртв, грузить заново.")
    if mode == "master":
        print()
        print("НАПОМИНАНИЕ ПО МАСТЕРУ: этот файл - для ПЕРЕДАЧИ. Для монтажа")
        print("мастером остаётся ОРИГИНАЛ (он не тронут). CRF-18 незаметен глазом,")
        print("но это всё-таки перекодировка, а не копия.")


# ---------------------------------------------------------------- selftest

def _chk(res: list, cond: bool, label: str) -> None:
    res.append((bool(cond), label))
    print(f"  [{'OK ' if cond else 'FAIL'}] {label}", flush=True)


def selftest() -> int:
    """Синтетика через lavfi + прогон обоих режимов + проверка всех гейтов."""
    print("SELFTEST make_proxy.py")
    tmp = Path(tempfile.mkdtemp(prefix="make_proxy-selftest-"))
    raw, out = tmp / "raw", tmp / "build" / "proxies"
    raw.mkdir(parents=True)
    out.mkdir(parents=True)
    res: list = []
    try:
        heavy = raw / "heavy-1080x1920.mp4"
        tiny = raw / "tiny-320x240.mp4"
        sh([FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i",
            "testsrc2=size=1080x1920:rate=30:duration=6", "-f", "lavfi", "-i",
            "sine=frequency=440:sample_rate=48000:duration=6", "-map", "0:v",
            "-map", "1:a", "-c:v", "libx264", "-preset", "ultrafast",
            "-b:v", "20M", "-maxrate", "20M", "-bufsize", "40M",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k",
            "-shortest", heavy])
        sh([FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i",
            "smptebars=size=320x240:rate=10:duration=2", "-f", "lavfi", "-i",
            "sine=frequency=200:sample_rate=8000:duration=2", "-map", "0:v",
            "-map", "1:a", "-c:v", "libx264", "-preset", "ultrafast",
            "-crf", "45", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "24k",
            "-shortest", tiny])
        _chk(res, heavy.exists() and tiny.exists(), "синтетика собрана")

        ph = probe(heavy)
        _chk(res, ph["ok"] and abs(ph["dur"] - 6.0) < 0.2,
             f"проба без ffprobe: dur={ph['dur']:.2f} c (ждали 6.0)")
        _chk(res, (ph["ew"], ph["eh"]) == (1080, 1920),
             f"проба разрешения: {ph['ew']}x{ph['eh']} (ждали 1080x1920)")

        t = tokens(6.0)
        _chk(res, t["video"] == 426 and t["audio"] == 192,
             f"формула токенов на 6 c: video={t['video']} audio={t['audio']} "
             f"(измерено на API: 426 / 192)")

        args = argparse.Namespace(
            crf=None, fps=None, box=720, audio=None, preset=None, pix_fmt=None,
            dry_run=False, force=False)
        idx: dict = {}
        rg = process(heavy, "gemini", out, idx, args)
        _chk(res, rg["status"] == "OK", f"gemini на тяжёлом: {rg['status']}")
        _chk(res, 0 < rg["out_bytes"] < rg["src_bytes"] / 10,
             f"gemini дал минимум x10: {fmt_mb(rg['src_bytes'])} -> "
             f"{fmt_mb(rg['out_bytes'])} MB")
        _chk(res, heavy.stat().st_size > 1_000_000 and probe(heavy)["ok"],
             "оригинал не тронут")

        rg2 = process(heavy, "gemini", out, idx, args)
        _chk(res, rg2["status"] == "SKIP-CACHED", f"кэш работает: {rg2['status']}")

        rt = process(tiny, "master", out, idx, args)
        _chk(res, rt["status"] == "SKIP-BIGGER",
             f"гейт 'прокси тяжелее оригинала': {rt['status']}")
        _chk(res, not (out / "tiny-320x240.master.mp4").exists(),
             "тяжёлый прокси удалён, мусор не остался")

        # гейт in-place: источник лежит в самой папке прокси
        fake = out / "inplace.mp4"
        shutil.copy2(tiny, fake)
        rip = process(fake, "gemini", out, idx, args)
        _chk(res, rip["status"] == "FAIL-INPLACE",
             f"гейт in-place: {rip['status']}")
        _chk(res, fake.stat().st_size == tiny.stat().st_size,
             "файл в папке прокси не тронут после отказа")

        _chk(res, guard_out_dir(PROJECT / "shorts") is not None,
             "запрет писать в shorts/")
        _chk(res, guard_out_dir(PROJECT / "inbox" / "clients") is not None,
             "запрет писать в inbox/")
        _chk(res, guard_out_dir(OUT_DEFAULT) is None,
             "build/proxies/ разрешён")

        ok, why = verify_playable(out / "heavy-1080x1920.gemini.mp4", 6.0)
        _chk(res, ok, f"проверка проигрываемости: {why}")
        broken = out / "broken.mp4"
        broken.write_bytes(b"\x00" * 4096)
        okb, whyb = verify_playable(broken, 6.0)
        _chk(res, not okb, f"битый файл отклонён: {whyb}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    bad = [lbl for good, lbl in res if not good]
    print(f"\nSELFTEST: {len(res) - len(bad)}/{len(res)} пройдено")
    if bad:
        for lbl in bad:
            print(f"  FAIL: {lbl}")
    return 1 if bad else 0


# ---------------------------------------------------------------- CLI

def main() -> int:
    ap = argparse.ArgumentParser(
        prog="make_proxy.py",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Облегчить тяжёлый исходник. ДВЕ РАЗНЫЕ задачи, выбирай осознанно:\n"
            "  --for gemini  одноразовый прокси для АНАЛИЗА (Gemini = глаза).\n"
            "                720 px по длинной стороне, 2 fps, моно 16 кГц.\n"
            "                Качество не важно: Gemini смотрит ~1 кадр/с.\n"
            "                Такой файл НЕЛЬЗЯ монтировать.\n"
            "  --for master  визуально прозрачный CRF-18 для ПЕРЕДАЧИ файла\n"
            "                (Telegram-документ, диск, монтажёр). Разрешение,\n"
            "                fps и звук сохраняются. Для финального монтажа\n"
            "                мастером всё равно остаётся ОРИГИНАЛ.\n"
            "Оригинал НИКОГДА не перезаписывается. Выход только в build/proxies/."),
        epilog=(
            "ЧЕСТНО О КВОТЕ: вес файла НЕ влияет на токены Gemini. Токены идут от\n"
            "длительности (71 x кадр + 32 ток/с звука, даже если звука нет).\n"
            "Прокси экономит БАЙТЫ и время загрузки, а не квоту. Квоту экономят:\n"
            "один запрос на эпизод (1 запрос = 1 RPD) и video_metadata.fps=0.2.\n"
            "\n"
            "Примеры:\n"
            "  PYTHONUTF8=1 python scripts/make_proxy.py --for gemini inbox/clients/acme/raw\n"
            "  PYTHONUTF8=1 python scripts/make_proxy.py --for gemini clip.mov --box 1080 --crf 26\n"
            "  PYTHONUTF8=1 python scripts/make_proxy.py --for master D:/iphone/IMG_0042.MOV\n"
            "  PYTHONUTF8=1 python scripts/make_proxy.py --for gemini inbox -r --dry-run\n"
            "  PYTHONUTF8=1 python scripts/make_proxy.py --selftest\n"
            "\n"
            "Windows: без PYTHONUTF8=1 консоль искажает русский вывод (GOTCHAS X1)."))
    ap.add_argument("paths", nargs="*", metavar="ПУТЬ",
                    help="файлы и/или папки с исходниками (батч по папке)")
    ap.add_argument("--for", dest="mode", choices=("gemini", "master"),
                    help="gemini = одноразовый прокси для анализа; "
                         "master = прозрачный мастер для передачи")
    ap.add_argument("--out", default=str(OUT_DEFAULT), metavar="ПАПКА",
                    help=f"куда писать (по умолчанию {OUT_DEFAULT}); внутри репо "
                         f"разрешён только build/")
    ap.add_argument("-r", "--recursive", action="store_true",
                    help="искать в подпапках")
    ap.add_argument("--force", action="store_true",
                    help="пересобрать, даже если прокси уже есть")
    ap.add_argument("--dry-run", action="store_true",
                    help="только проба и таблица с оценкой токенов, без кодирования")
    ap.add_argument("--box", type=int, default=720, metavar="PX",
                    help="gemini: длинная сторона прокси (по умолч. 720). "
                         "Апскейла не бывает. Читать мелкий текст на экране -> 1080")
    ap.add_argument("--fps", type=float, default=None, metavar="F",
                    help="gemini: fps прокси (по умолч. 2.0). Должен быть НЕ МЕНЬШЕ "
                         "того fps, который потом запросишь в video_metadata.fps")
    ap.add_argument("--crf", type=int, default=None, metavar="N",
                    help="качество x264: gemini по умолч. 30, master 18 (меньше = лучше)")
    ap.add_argument("--audio", choices=("tiny", "keep", "none"), default=None,
                    help="gemini: tiny = моно 16 кГц 32k (по умолч.), keep = 128k, "
                         "none = без звука. Внимание: 'none' экономит байты, но НЕ "
                         "токены (измерено: 32 ток/с берут и с немого файла)")
    ap.add_argument("--preset", default=None, metavar="P",
                    help="x264 preset (gemini veryfast, master slow)")
    ap.add_argument("--pix-fmt", dest="pix_fmt", default=None, metavar="FMT",
                    help="master: принудительный pix_fmt (напр. yuv420p для 10-битного "
                         "iPhone-HDR, если файл должен играть везде)")
    ap.add_argument("--sample-fps", type=float, default=1.0, metavar="F",
                    help="оценка токенов: с каким fps Gemini будет сэмплировать "
                         "(по умолч. 1.0 - его дефолт)")
    ap.add_argument("--report-json", default=None, metavar="ФАЙЛ",
                    help="сохранить отчёт машинно-читаемым JSON")
    ap.add_argument("--selftest", action="store_true",
                    help="самопроверка на синтетике (lavfi), сеть и квота не нужны")
    a = ap.parse_args()

    if a.selftest:
        return selftest()
    if not FFMPEG.exists():
        print(f"FAIL: нет ffmpeg: {FFMPEG}", file=sys.stderr)
        return 2
    if not a.mode:
        ap.error("нужен --for gemini | --for master (это две разные задачи, "
                 "см. --help)")
    if not a.paths:
        ap.error("укажи хотя бы один файл или папку")

    out = Path(a.out)
    if not out.is_absolute():
        out = PROJECT / out
    bad = guard_out_dir(out)
    if bad:
        print(bad, file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)

    files, skipped = collect(a.paths, a.recursive, out)
    for name, why in skipped:
        print(f"пропуск: {name} - {why}")
    if not files:
        print("FAIL: не нашёл ни одного видеофайла "
              f"(расширения: {', '.join(sorted(VIDEO_EXT))})", file=sys.stderr)
        return 2

    idx = load_index(out)
    rows = []
    for f in files:
        rows.append(process(f, a.mode, out, idx, a))
    if not a.dry_run:
        save_index(out, idx)

    report(rows, a.mode, out, a.sample_fps)

    if a.report_json:
        rj = Path(a.report_json)
        if not rj.is_absolute():
            rj = PROJECT / rj
        rj.parent.mkdir(parents=True, exist_ok=True)
        rj.write_text(json.dumps(
            {"mode": a.mode, "out": str(out), "sample_fps": a.sample_fps,
             "made": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "rows": [{**r, "tokens": tokens(r["dur"], a.sample_fps)
                       if r["dur"] > 0 else None} for r in rows]},
            ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\nJSON-отчёт: {rj}")

    fails = [r for r in rows if r["status"].startswith("FAIL")]
    if fails:
        print(f"\nFAIL: {len(fails)} файл(ов) не прошли: "
              + ", ".join(f"{r['name']} ({r['status']})" for r in fails),
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
