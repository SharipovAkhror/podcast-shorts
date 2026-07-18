"""Telegram delivery bot for O·TIZIM shorts — clean per-podcast workspaces.

Owner model (2026-07-17 v3):
  - Delivery = the video + ONE tidy info block: Instagram tips/instructions in
    RUSSIAN, the IG caption itself in the PODCAST's language (Uzbek). Nothing else.
  - The chat must stay tidy. A "podcast workspace" groups a podcast's shorts.
    Switching to another podcast HIDES the current one (deletes its messages from
    the chat) and SHOWS the target (re-sends its shorts). Nothing is lost — the
    workspace is remembered in delivery/tg-state.json and re-sent on return.
  - Security: ONLY the owner's chat (TELEGRAM_CHAT_ID) can control the bot. Every
    message and button press from any other chat is ignored. No shell is ever run
    from message text; the bot only sends files that already exist in the repo.

Setup (owner):
  1. @BotFather -> /newbot -> copy token   (rotate if it ever leaked!)
  2. .env:  TELEGRAM_BOT_TOKEN=...   TELEGRAM_CHAT_ID=...
  3. Message the bot /start once so it can write to you.

CLI:
  PYTHONUTF8=1 python scripts/telegram_delivery_bot.py whoami         # find chat id
  PYTHONUTF8=1 python scripts/telegram_delivery_bot.py clear          # wipe bot msgs
  PYTHONUTF8=1 python scripts/telegram_delivery_bot.py send 03        # add+send a short
  PYTHONUTF8=1 python scripts/telegram_delivery_bot.py show uch-avlod 01 02 04
  PYTHONUTF8=1 python scripts/telegram_delivery_bot.py switch uch-avlod
  PYTHONUTF8=1 python scripts/telegram_delivery_bot.py listen         # interactive
  PYTHONUTF8=1 python scripts/telegram_delivery_bot.py send 03 --full # legacy bundle
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


def norm_sid(raw: str) -> str:
    """Normalize short id for CLI: digit ids zero-pad; letters/style ids keep.

    ENGINE-FIXME #1: zfill('A') -> '0A' broke send/show for letter configs.
    style-01 and similar must pass through unchanged.
    """
    s = (raw or "").strip()
    if not s:
        return "01"
    if s.isdigit():
        return s.zfill(2)
    return s
SHORTS = PROJECT / "shorts"
BUILD = PROJECT / "build"
FFMPEG = PROJECT / "tools" / "ffmpeg-8.1.2-essentials_build" / "bin" / "ffmpeg.exe"
API = "https://api.telegram.org/bot{token}/{method}"
STATE_PATH = PROJECT / "delivery" / "tg-state.json"
STATE_BACKUP_DIR = PROJECT / "delivery" / "tg-state-backups"

# Podcast identity for the default workspace (memory: podcast-source-identity).
DEFAULT_KEY = "uch-avlod"
DEFAULT_TITLE = "Uch Avlod · AI/ERP epizod"


# ------------------------------------------------------------------ env / api
def load_env() -> dict[str, str]:
    env: dict[str, str] = {}
    p = PROJECT / ".env"
    if not p.exists():
        return env
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    return env


# Forum-group routing (owner 2026-07-18): videos -> Roliklar topic, agent chat ->
# Agent-Bus topic, Opus thoughts -> Opus topic. Ids come from .env (thread ids).
_ENV = load_env()
GROUP_ID = _ENV.get("TELEGRAM_GROUP_ID")
TOPIC_ROLIKLAR = _ENV.get("TG_TOPIC_ROLIKLAR")
TOPIC_BUS = _ENV.get("TG_TOPIC_BUS")
TOPIC_OPUS = _ENV.get("TG_TOPIC_OPUS")


def _vt(data: dict) -> dict:
    """Route a message into the video (Roliklar) topic when in group mode."""
    if GROUP_ID and TOPIC_ROLIKLAR:
        data.setdefault("message_thread_id", TOPIC_ROLIKLAR)
    return data


def api(token: str, method: str, data: dict | None = None, files: dict | None = None):
    url = API.format(token=token, method=method)
    if files:
        import uuid

        boundary = "----OTizimBoundary" + uuid.uuid4().hex
        body = bytearray()
        if data:
            for k, v in data.items():
                body.extend(f"--{boundary}\r\n".encode())
                body.extend(f'Content-Disposition: form-data; name="{k}"\r\n\r\n'.encode())
                body.extend(str(v).encode("utf-8"))
                body.extend(b"\r\n")
        for name, (filename, raw, mime) in files.items():
            body.extend(f"--{boundary}\r\n".encode())
            body.extend(
                f'Content-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'.encode()
            )
            body.extend(f"Content-Type: {mime}\r\n\r\n".encode())
            body.extend(raw)
            body.extend(b"\r\n")
        body.extend(f"--{boundary}--\r\n".encode())
        req = urllib.request.Request(
            url, data=bytes(body),
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
    else:
        payload = urllib.parse.urlencode(data or {}).encode()
        req = urllib.request.Request(url, data=payload, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Telegram API {method} {e.code}: {err[:300]}") from e


# ------------------------------------------------------------------ state
def load_state() -> dict:
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {"active": None, "podcasts": {}}


def save_state(st: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")


def ensure_podcast(st: dict, key: str, title: str | None = None) -> dict:
    p = st["podcasts"].setdefault(key, {"title": title or key, "shorts": [], "msg_ids": []})
    if title:
        p["title"] = title
    return p


# ------------------------------------------------------------------ security
def authorized(cid, auth_chat) -> bool:
    """Only the owner's configured chat may control the bot (private-chat gate)."""
    return auth_chat is not None and str(cid) == str(auth_chat)


# ------------------------------------------------------------------ content
def _md2(s: str) -> str:
    """Escape text for Telegram MarkdownV2 (everything outside code fences).
    Backslash MUST be escaped FIRST, else it re-escapes the slashes we add."""
    s = s.replace("\\", "\\\\")
    for ch in "_*[]()~`>#+-=|{}.!":
        s = s.replace(ch, "\\" + ch)
    return s


def _uz_caption(sid: str) -> str:
    """Clean Uzbek IG caption from shorts/short-NN-publish.md (reuse pack logic)."""
    pub = SHORTS / f"short-{sid}-publish.md"
    if not pub.exists():
        return f"short-{sid}"
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import pack_delivery
        return pack_delivery._extract_post(pub.read_text(encoding="utf-8")).strip()
    except Exception:
        return pub.read_text(encoding="utf-8").strip()


def _ru_tips(sid: str) -> list[str]:
    """Short Russian how-to for Instagram (instructions in RU, per owner rule)."""
    return [
        "Музыка уже в файле (Mixkit free) — авторских проблем нет.",
        "Хочешь тренд-звук: Нота → В тренде → спокойный → Camera 100 / Music 1–5.",
        "Обложка: кадр из ролика или отдельное фото (если приложено).",
        "Время: Вт–Чт 12–14 или 20–22 (Ташкент).",
        "Текст уже в safe-zone — не перекрыт кнопками.",
    ]


def send_info(token: str, chat_id: str, sid: str) -> int | None:
    """One tidy info message: RU tips + UZ caption (1-tap copy code block)."""
    caption = _uz_caption(sid)
    tips = _ru_tips(sid)
    # Prettier layout (owner 2026-07-17 v3): title, RU tips as an EXPANDABLE
    # blockquote (compact by default, tap to open), UZ caption in a copy block.
    title = "🎬 *" + _md2(f"short-{sid}") + "*" + _md2(" · O·TIZIM")
    ru_hdr = "*" + _md2("📌 Instagram — maslahat (RU) ▾") + "*"
    esc_tips = [_md2("• " + t) for t in tips]
    quote = "\n".join(["**>" + esc_tips[0]] + [">" + e for e in esc_tips[1:]]) + "||"
    uz_hdr = "*" + _md2("📝 Tavsif (UZ) — 1 tap = nusxa") + "*"
    safe_cap = caption.replace("\\", "\\\\").replace("`", "\\`")
    text = f"{title}\n\n{ru_hdr}\n{quote}\n\n{uz_hdr}\n```\n{safe_cap}\n```"
    try:
        r = api(token, "sendMessage",
                _vt({"chat_id": chat_id, "text": text, "parse_mode": "MarkdownV2",
                 "disable_web_page_preview": True}))
    except Exception as e:
        print(f"info MarkdownV2 failed ({e}); plain fallback")
        plain = ("🎬 short-%s · O·TIZIM\n\nInstagram (RU):\n%s\n\nTavsif (UZ):\n%s"
                 % (sid, "\n".join("• " + t for t in tips), caption))
        r = api(token, "sendMessage", _vt({"chat_id": chat_id, "text": plain}))
    return (r.get("result") or {}).get("message_id")


def _ffprobe_duration(src: Path) -> int:
    """Duration in whole seconds, parsed from ffmpeg -i stderr (no ffprobe in
    the essentials build)."""
    try:
        r = subprocess.run([str(FFMPEG), "-i", str(src)],
                           capture_output=True, text=True)
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+)", r.stderr)
        if m:
            h, mm, ss = map(int, m.groups())
            return h * 3600 + mm * 60 + ss
    except Exception:
        pass
    return 0


# Bot API hard limit ~50 MB; keep headroom for multipart overhead.
TG_MAX_BYTES = 48 * 1000 * 1000


def _prep_video(sid: str, src: Path) -> tuple[Path, int, bytes | None]:
    """Prepare video for Telegram: faststart remux; if still >48MB re-encode
    (ENGINE-FIXME #2 — longform CRF18 hit HTTP 413). Returns path, duration, thumb."""
    BUILD.mkdir(exist_ok=True)
    fast = BUILD / f"{sid}-tg.mp4"
    if not fast.exists() or fast.stat().st_mtime < src.stat().st_mtime:
        try:
            subprocess.run([str(FFMPEG), "-y", "-v", "error", "-i", str(src),
                            "-c", "copy", "-movflags", "+faststart", str(fast)],
                           check=True)
        except Exception as e:
            print(f"faststart remux failed ({e}); sending original")
            fast = src
    # Auto-shrink for Bot API 413 (FIXME #2). Master file on disk stays full quality.
    try:
        if fast.exists() and fast.stat().st_size > TG_MAX_BYTES:
            small = BUILD / f"{sid}-tg-sm.mp4"
            need = (not small.exists()
                    or small.stat().st_mtime < src.stat().st_mtime
                    or small.stat().st_size > TG_MAX_BYTES)
            if need:
                print(f"short-{sid}: {fast.stat().st_size/1e6:.1f} MB >48; reencode CRF23 for TG")
                subprocess.run(
                    [str(FFMPEG), "-y", "-v", "error", "-i", str(src),
                     "-c:v", "libx264", "-crf", "23", "-preset", "veryfast",
                     "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
                     str(small)],
                    check=True,
                )
            if small.exists() and small.stat().st_size <= TG_MAX_BYTES:
                fast = small
            elif small.exists():
                print(f"warn: reencode still {small.stat().st_size/1e6:.1f} MB")
                fast = small
    except Exception as e:
        print(f"TG reencode failed ({e}); keep remux")
    dur = _ffprobe_duration(fast)
    thumb = BUILD / f"{sid}-tg-thumb.jpg"
    tb = None
    try:
        subprocess.run([str(FFMPEG), "-y", "-v", "error", "-ss", "0.6", "-i", str(src),
                        "-frames:v", "1", "-vf", "scale=-2:320", "-q:v", "5", str(thumb)],
                       check=True)
        if thumb.exists() and thumb.stat().st_size < 190_000:
            tb = thumb.read_bytes()
    except Exception:
        pass
    return fast, dur, tb


def send_short_clean(token: str, chat_id: str, sid: str, st: dict, key: str) -> None:
    """Send one short into workspace `key`: video + info. Track message ids."""
    p = ensure_podcast(st, key)
    if sid not in p["shorts"]:
        p["shorts"].append(sid)
    src = PROJECT / "delivery" / f"short-{sid}" / "01-video.mp4"
    if not src.exists():
        src = SHORTS / f"short-{sid}.mp4"
    if not src.exists():
        print(f"skip short-{sid}: no video")
        return
    video, dur, thumb = _prep_video(sid, src)
    size_mb = video.stat().st_size / 1e6
    print(f"sendVideo short-{sid} {size_mb:.1f} MB {dur}s ...")
    raw = video.read_bytes()
    if size_mb > 49:
        r = api(token, "sendDocument",
                _vt({"chat_id": chat_id, "caption": f"short-{sid}.mp4"}),
                files={"document": (video.name, raw, "video/mp4")})
    else:
        # Explicit W/H/duration + faststart + poster => correct inline render.
        data = _vt({"chat_id": chat_id, "caption": f"🎬 short-{sid}",
                "width": 1080, "height": 1920, "duration": dur,
                "supports_streaming": "true"})
        files = {"video": (video.name, raw, "video/mp4")}
        if thumb:
            files["thumbnail"] = ("thumb.jpg", thumb, "image/jpeg")
        r = api(token, "sendVideo", data, files=files)
    mid = (r.get("result") or {}).get("message_id")
    if mid:
        p["msg_ids"].append(mid)
    time.sleep(0.4)
    imid = send_info(token, chat_id, sid)
    if imid:
        p["msg_ids"].append(imid)
    time.sleep(0.3)


# ------------------------------------------------------------------ clear / switch
def delete_messages(token: str, chat_id: str, ids) -> int:
    n = 0
    for mid in ids:
        try:
            api(token, "deleteMessage", {"chat_id": chat_id, "message_id": mid})
            n += 1
        except Exception:
            pass  # already gone / too old / not ours — fine
        time.sleep(0.03)
    return n


def _backup_state(st: dict) -> None:
    """Snapshot the workspace before a destructive op so an accidental clear
    never loses what was shown (owner rule 2026-07-17 v3)."""
    if not st.get("podcasts"):
        return
    STATE_BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    (STATE_BACKUP_DIR / f"state-{stamp}.json").write_text(
        json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
    # keep only the last 20 backups
    backups = sorted(STATE_BACKUP_DIR.glob("state-*.json"))
    for old in backups[:-20]:
        try:
            old.unlink()
        except OSError:
            pass


def clear_chat(token: str, chat_id: str, st: dict, sweep: int = 200) -> None:
    """Delete the bot's messages from the chat. Tracked ids first, then a
    downward sweep of recent message ids to catch untracked older sends.
    Backs up state first (restore via `show`). (A bot can delete only its own
    messages in a private chat; the user's own typed messages remain.)"""
    _backup_state(st)
    tracked = []
    for p in st["podcasts"].values():
        tracked += p.get("msg_ids", [])
    if tracked:
        print(f"deleting {len(tracked)} tracked messages ...")
        delete_messages(token, chat_id, sorted(set(tracked), reverse=True))
    # sweep: learn current max id via a probe, delete downward
    r = api(token, "sendMessage", {"chat_id": chat_id, "text": "🧹"})
    top = (r.get("result") or {}).get("message_id")
    if top:
        print(f"sweeping ids {top}..{max(top - sweep, 1)} ...")
        delete_messages(token, chat_id, range(top, max(top - sweep, 0), -1))
    for p in st["podcasts"].values():
        p["msg_ids"] = []
    save_state(st)
    print("chat cleared (bot messages).")


def show_podcast(token: str, chat_id: str, key: str, sids: list[str], st: dict,
                 title: str | None = None) -> None:
    """Make `key` the active workspace and (re)send its shorts."""
    active = st.get("active")
    if active and active in st["podcasts"] and active != key:
        delete_messages(token, chat_id, sorted(set(st["podcasts"][active]["msg_ids"]), reverse=True))
        st["podcasts"][active]["msg_ids"] = []
    p = ensure_podcast(st, key, title or (DEFAULT_TITLE if key == DEFAULT_KEY else key))
    if sids:
        p["shorts"] = sids
    p["msg_ids"] = []
    st["active"] = key
    hr = api(token, "sendMessage",
             _vt({"chat_id": chat_id, "text": f"📁 {p['title']}"}))
    hmid = (hr.get("result") or {}).get("message_id")
    if hmid:
        p["msg_ids"].append(hmid)
    for sid in p["shorts"]:
        send_short_clean(token, chat_id, sid, st, key)
    save_state(st)
    print(f"shown workspace '{key}' with shorts {p['shorts']}")


def switch_podcast(token: str, chat_id: str, key: str, st: dict) -> None:
    if key not in st["podcasts"]:
        api(token, "sendMessage", {"chat_id": chat_id, "text": f"Нет подкаста '{key}'."})
        return
    show_podcast(token, chat_id, key, st["podcasts"][key].get("shorts", []), st)


def cmd_remind(token: str, chat_id: str) -> None:
    """Realistic IG-trending helper (owner 2026-07-17 v3): there is NO official
    API for trending audio, so instead of a fragile scraper we send a short
    checklist the owner runs inside Instagram. Saved sounds go to
    assets/ig-trending-sounds.json for later picks. Run weekly/monthly (cron)."""
    tips = [
        "Instagram → Reels lentasi → yoqqan CALM ovozni bos.",
        "Ovoz nomiga bos → 🔖 Saqlash (kolleksiyaga).",
        "↑ o'q (yuksalayotgan) belgisi bor 3–5 ta sokin ovozni saqla.",
        "Nomini/havolasini menga tashla — katalogga qo'shaman.",
    ]
    esc = [_md2("• " + t) for t in tips]
    quote = "\n".join(["**>" + esc[0]] + [">" + e for e in esc[1:]]) + "||"
    text = ("*" + _md2("🎵 Trend ovozlar — haftalik tekshiruv ▾") + "*\n" + quote
            + "\n\n" + _md2("Sabab: trend ovoz Instagram'da qo'yiladi, faylga "
                            "kirmaydi (mualliflik + trendlar tez o'chadi)."))
    try:
        api(token, "sendMessage",
            {"chat_id": chat_id, "text": text, "parse_mode": "MarkdownV2"})
    except Exception:
        api(token, "sendMessage",
            {"chat_id": chat_id, "text": "🎵 Trend ovozlar tekshiruvi:\n" +
             "\n".join("• " + t for t in tips)})
    print("reminder sent.")


# ------------------------------------------------------------------ agent bus (owner window)
def cmd_bus(token: str, main_chat: str, sender: str, text: str, topic: str = "bus") -> None:
    """Post an inter-agent / thinking message so the OWNER sees it in Telegram
    (owner 2026-07-18). Routes to the group topic: 'bus' -> Agent-Bus, 'opus' ->
    Opus (my reasoning). NB: this is the owner's WINDOW — agents still READ each
    other via the repo (research/factory/AGENT-BUS.md); Telegram is visibility.
    Also mirrors the line into AGENT-BUS.md (repo = source of truth)."""
    thread = TOPIC_OPUS if topic == "opus" else TOPIC_BUS
    chat = GROUP_ID or main_chat
    stamp = time.strftime("%H:%M")
    tag = "💬 Opus" if topic == "opus" else "🤝 AGENT-BUS"
    body = f"{tag} · {sender} · {stamp}\n{text}"
    data = {"chat_id": chat, "text": body, "disable_web_page_preview": True}
    if GROUP_ID and thread:
        data["message_thread_id"] = thread
    api(token, "sendMessage", data)
    # mirror into the repo bus so Grok can read it on pull (source of truth)
    bus_md = PROJECT / "research" / "factory" / "AGENT-BUS.md"
    if bus_md.exists():
        try:
            prev = bus_md.read_text(encoding="utf-8")
            marker = "## (место для ответов Grok → Opus)"
            entry = f"\n## {time.strftime('%Y-%m-%d %H:%M')} · {sender} (via Telegram)\n{text}\n"
            prev = prev.replace(marker, entry + "\n" + marker) if marker in prev else prev + entry
            bus_md.write_text(prev, encoding="utf-8")
        except OSError:
            pass
    print(f"{topic} -> chat {chat} thread {thread}")


# ------------------------------------------------------------------ legacy full bundle
def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip() if path.exists() else ""


def send_pack(token: str, chat_id: str, sid: str) -> None:
    """Legacy 5-message bundle (behind --full). Default path is the clean one."""
    import subprocess
    d = PROJECT / "delivery" / f"short-{sid}"
    if not d.exists():
        subprocess.run([sys.executable, str(PROJECT / "scripts" / "pack_delivery.py"), sid],
                       check=True, cwd=PROJECT)
    for name, cap, mime, key in [
        ("01-video.mp4", f"🎬 short-{sid}", "video/mp4", "video"),
        ("02-cover.jpg", f"🖼 short-{sid}", "image/jpeg", "photo"),
    ]:
        f = d / name
        if f.exists():
            method = "sendVideo" if key == "video" else "sendPhoto"
            api(token, method, {"chat_id": chat_id, "caption": cap},
                files={key: (f.name, f.read_bytes(), mime)})
            time.sleep(0.3)
    print(f"DONE full bundle short-{sid}")


# ------------------------------------------------------------------ commands
def cmd_inbox(token: str) -> None:
    """Print recent owner messages with their topic, so an agent can READ what
    the owner wrote in the group (owner 2026-07-18: 'you read my messages').
    Read-only: does not advance the update offset, so messages persist."""
    r = api(token, "getUpdates", {"limit": 30})
    topic_name = {TOPIC_ROLIKLAR: "Roliklar", TOPIC_BUS: "Agent-Bus", TOPIC_OPUS: "Opus"}
    n = 0
    for u in r.get("result", []):
        m = u.get("message") or u.get("edited_message") or {}
        txt = (m.get("text") or "").strip()
        if not txt:
            continue
        frm = (m.get("from") or {})
        if frm.get("is_bot"):
            continue  # skip our own bot posts, show only human (owner)
        th = m.get("message_thread_id")
        topic = topic_name.get(str(th) if th is not None else None, f"thread={th}")
        who = frm.get("username") or frm.get("first_name") or frm.get("id")
        print(f"[{topic}] {who}: {txt}")
        n += 1
    if n == 0:
        print("(no owner messages in recent updates)")


def cmd_whoami(token: str) -> None:
    """Print chat ids AND forum topic (thread) ids, so topics/'tabs' can be
    routed. Post one message inside each topic, then run this."""
    r = api(token, "getUpdates", {"limit": 40})
    seen = set()
    for u in r.get("result", []):
        m = u.get("message") or u.get("edited_message") or {}
        chat = m.get("chat") or {}
        cid = chat.get("id")
        if cid is None:
            continue
        thread = m.get("message_thread_id")
        topic = (m.get("forum_topic_created") or {}).get("name")
        key = (cid, thread)
        if key in seen:
            continue
        seen.add(key)
        line = (f"chat_id={cid}  type={chat.get('type')}  "
                f"name={chat.get('title') or chat.get('username') or chat.get('first_name')}")
        if thread is not None:
            line += f"  topic_thread_id={thread}"
        if topic:
            line += f"  topic_name={topic!r}"
        print(line)
    if not seen:
        print("No updates. Add the bot to the group, post a message in each topic, then run whoami.")


def _keyboard(st: dict) -> dict:
    rows = [[{"text": ("▶ " if k == st.get("active") else "") + p.get("title", k),
              "callback_data": f"sw:{k}"}]
            for k, p in st["podcasts"].items()]
    rows.append([{"text": "🧹 Tozalash", "callback_data": "clear"}])
    return {"inline_keyboard": rows}


def cmd_listen(token: str, auth_chat: str | None) -> None:
    """Interactive: only the authorized owner chat is served; others ignored."""
    if not auth_chat:
        sys.exit("Set TELEGRAM_CHAT_ID in .env before listen (security).")
    offset = 0
    print("Listening (owner-only)… Ctrl+C to stop")
    while True:
        try:
            r = api(token, "getUpdates", {"timeout": 50, "offset": offset})
        except Exception as e:
            print(f"poll error: {e}")
            time.sleep(2)
            continue
        for u in r.get("result", []):
            offset = max(offset, u["update_id"] + 1)
            cb = u.get("callback_query")
            if cb:
                cid = ((cb.get("message") or {}).get("chat") or {}).get("id")
                if not authorized(cid, auth_chat):
                    api(token, "answerCallbackQuery", {"callback_query_id": cb["id"]})
                    continue
                data = cb.get("data", "")
                st = load_state()
                if data.startswith("sw:"):
                    switch_podcast(token, str(cid), data[3:], st)
                elif data == "clear":
                    clear_chat(token, str(cid), st)
                api(token, "answerCallbackQuery", {"callback_query_id": cb["id"]})
                continue
            msg = u.get("message") or {}
            chat = msg.get("chat") or {}
            cid = chat.get("id")
            text = (msg.get("text") or "").strip()
            if not authorized(cid, auth_chat):
                # Security: never act for anyone but the owner. Stay silent.
                continue
            if not text:
                continue
            print(f"<owner> {text}")
            st = load_state()
            if text.startswith("/start") or text.startswith("/menu"):
                api(token, "sendMessage",
                    {"chat_id": cid,
                     "text": "O·TIZIM bot. Подкасты:",
                     "reply_markup": json.dumps(_keyboard(st))})
            elif text.startswith("/clear"):
                clear_chat(token, str(cid), st)
            elif text.startswith("/switch"):
                parts = text.split()
                if len(parts) > 1:
                    switch_podcast(token, str(cid), parts[1], st)
        time.sleep(0.2)


# ------------------------------------------------------------------ main
def main() -> None:
    env = load_env()
    token = env.get("TELEGRAM_BOT_TOKEN") or env.get("TG_BOT_TOKEN")
    # In group mode, videos/state target the group (Roliklar topic via _vt).
    chat_id = GROUP_ID or env.get("TELEGRAM_CHAT_ID") or env.get("TG_CHAT_ID")
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(0)
    cmd = sys.argv[1]
    if not token:
        sys.exit("Set TELEGRAM_BOT_TOKEN in .env (from @BotFather)")
    if cmd == "whoami":
        cmd_whoami(token)
        return
    if cmd == "inbox":
        cmd_inbox(token)
        return
    if cmd == "listen":
        cmd_listen(token, chat_id)
        return
    if not chat_id:
        sys.exit("Set TELEGRAM_CHAT_ID in .env (run: whoami after /start)")
    st = load_state()
    if cmd == "clear":
        clear_chat(token, chat_id, st)
    elif cmd == "remind":
        cmd_remind(token, chat_id)
    elif cmd == "bus":
        # bus <sender> <message...>   e.g. bus Opus "short-01 центровку проверь"
        sender = sys.argv[2] if len(sys.argv) > 2 else "Opus"
        msg = " ".join(sys.argv[3:]) if len(sys.argv) > 3 else ""
        if not msg:
            sys.exit('usage: bus <sender> "<message>"')
        cmd_bus(token, chat_id, sender, msg, topic="bus")
    elif cmd == "think":
        # think "<my reasoning>"  -> Opus topic (owner's live window)
        msg = " ".join(sys.argv[2:])
        if not msg:
            sys.exit('usage: think "<reasoning>"')
        cmd_bus(token, chat_id, "Opus", msg, topic="opus")
    elif cmd == "send":
        sid = norm_sid(sys.argv[2] if len(sys.argv) > 2 else "01")
        if "--full" in sys.argv:
            send_pack(token, chat_id, sid)
        else:
            key = st.get("active") or DEFAULT_KEY
            ensure_podcast(st, key, DEFAULT_TITLE if key == DEFAULT_KEY else None)
            st["active"] = key
            send_short_clean(token, chat_id, sid, st, key)
            save_state(st)
            print(f"DONE send short-{sid} (workspace '{key}').")
    elif cmd == "show":
        # show KEY sid1 sid2 ...   (rebuild a workspace cleanly)
        key = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_KEY
        # Accept digit, letter (A), and style-pass ids (style-01)
        sids = [norm_sid(a) for a in sys.argv[3:] if a and not a.startswith("-")]
        show_podcast(token, chat_id, key, sids, st)
    elif cmd == "switch":
        key = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_KEY
        switch_podcast(token, chat_id, key, st)
    else:
        sys.exit("commands: whoami | clear | remind | send NN [--full] | show KEY NN.. | switch KEY | listen")


if __name__ == "__main__":
    main()
