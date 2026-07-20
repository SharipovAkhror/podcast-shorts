"""Pure schedule logic mirroring textengine CaptionedVideo (ENGINE-FIXME §3–4).

Used by smoke_engine to lock cascade + speech-push cap without a Remotion render.
Keep in sync with textengine/src/CaptionedVideo/index.tsx when changing numbers.
"""
from __future__ import annotations

import re
from typing import Any

MONEY_RE = re.compile(r"^\d+(?:-\d+)?[%x×]?$", re.I)
SWITCH_CAPTIONS_EVERY_MS = 1600
MAX_SPEECH_PUSH_MS = 400
MAX_MONEY_HOLD_MS = 2200


def is_money_text(text: str) -> bool:
    return bool(MONEY_RE.match((text or "").strip()))


def money_display_glyphs(raw: str, money_map: dict | None = None) -> int:
    """Glyph count for hold timing; optional style.money.map display text."""
    n = (raw or "").strip()
    if money_map and n in money_map:
        text = money_map[n].get("text") if isinstance(money_map[n], dict) else None
        if text:
            return len(str(text))
    if n == "1500":
        return len("$1500")
    if n == "75":
        return len("75M")
    if n == "6-7":
        return len("6–7M")
    if n == "9-10":
        return len("9–10M")
    return len(n)


def money_hold_ms(raw: str, money_map: dict | None = None) -> int:
    glyphs = money_display_glyphs(raw, money_map)
    return min(max(glyphs * 90 + 900, 1700), MAX_MONEY_HOLD_MS)


def money_min_readable_ms(raw: str, money_map: dict | None = None) -> int:
    glyphs = money_display_glyphs(raw, money_map)
    return max(glyphs * 90 + 500, 1100)


def schedule_pages(
    pages: list[dict[str, Any]],
    money_map: dict | None = None,
) -> list[dict[str, Any]]:
    """pages: [{text, startMs}, ...] natural caption pages.
    Returns scheduled [{index, startMs, endMs, isMoney, text}, ...].
    money_map: optional style.money.map for display glyph lengths.
    """
    out: list[dict[str, Any]] = []
    money_until = 0
    money_wins: list[tuple[int, int]] = []

    for index, page in enumerate(pages):
        next_page = pages[index + 1] if index + 1 < len(pages) else None
        text = page.get("text", "")
        is_money = is_money_text(text)
        start_ms = int(page["startMs"])

        if is_money:
            if start_ms < money_until:
                start_ms = money_until
            hold = money_hold_ms(text, money_map)
            # Stack of plates: short hold until the last plate before speech.
            if next_page and is_money_text(next_page.get("text", "")):
                hold = money_min_readable_ms(text, money_map)
            else:
                next_speech_natural = None
                for j in range(index + 1, len(pages)):
                    if not is_money_text(pages[j].get("text", "")):
                        next_speech_natural = int(pages[j]["startMs"])
                        break
                if next_speech_natural is not None:
                    max_hold = next_speech_natural - start_ms + MAX_SPEECH_PUSH_MS
                    if max_hold > 0:
                        hold = min(
                            hold,
                            max(money_min_readable_ms(text, money_map), max_hold),
                        )
            end_ms = start_ms + hold
            money_until = end_ms
            money_wins.append((start_ms, end_ms))
            out.append(
                {
                    "index": index,
                    "startMs": start_ms,
                    "endMs": end_ms,
                    "isMoney": True,
                    "text": text.strip(),
                }
            )
            continue

        if start_ms < money_until:
            start_ms = min(money_until, int(page["startMs"]) + MAX_SPEECH_PUSH_MS)

        min_hold = SWITCH_CAPTIONS_EVERY_MS
        end_ms = min(
            next_page["startMs"] if next_page else start_ms + min_hold,
            start_ms + min_hold,
        )
        for w_start, _w_end in money_wins:
            if end_ms > w_start and start_ms < w_start:
                end_ms = w_start
        for j in range(index + 1, len(pages)):
            if is_money_text(pages[j].get("text", "")):
                natural = int(pages[j]["startMs"])
                if end_ms > natural and start_ms < natural:
                    end_ms = natural
                break

        if end_ms <= start_ms:
            continue
        if next_page and start_ms >= int(next_page["startMs"]):
            continue

        out.append(
            {
                "index": index,
                "startMs": start_ms,
                "endMs": end_ms,
                "isMoney": False,
                "text": text.strip(),
            }
        )

    for s in out:
        if s["isMoney"]:
            continue
        for w_start, _w_end in money_wins:
            if s["endMs"] > w_start and s["startMs"] < w_start:
                s["endMs"] = w_start

    return [s for s in out if s["endMs"] > s["startMs"]]


def money_intervals_overlap(scheduled: list[dict[str, Any]]) -> bool:
    plates = sorted(
        (s for s in scheduled if s["isMoney"]),
        key=lambda s: s["startMs"],
    )
    for a, b in zip(plates, plates[1:]):
        if a["endMs"] > b["startMs"]:
            return True
    return False
