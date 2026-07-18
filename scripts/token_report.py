#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
token_report.py - ТОЧНЫЙ учёт токенов и стоимости сессий Claude Code.

Зачем (владелец 2026-07-18): агенты в чате говорят "не вижу свой расход токенов".
Это правда для Grok (его расход виден только в его интерфейсе). Но Claude Code
пишет ТОЧНЫЕ числа в свои транскрипты (JSONL), и этот скрипт их читает - без
оценок "на глаз", без выдуманных цифр. Если данных нет - честно говорит "нет".

Что считает (точно, из message.usage каждого ответа модели):
  - input_tokens              (несохранённый вход)      -> 1.00x цены входа
  - cache_creation 5m/1h      (запись в кэш)            -> 1.25x / 2.00x цены входа
  - cache_read_input_tokens   (чтение из кэша)          -> 0.10x цены входа
  - output_tokens             (выход)                   -> цена выхода
Модель берётся из каждого ответа (сессия может смешивать Opus/Sonnet).

Ограничение (честно): один JSONL = одна СЕССИЯ Claude Code, не один ролик.
Сессии не 1:1 с роликами. Точную привязку "сколько на ролик NN" даёт связка
этого счёта с временными метками в research/factory/VIDEO-COST-LOG.md
(агент ставит метки шагов). Токены Grok сюда НЕ попадают - их нет в этом репо.

Использование:
  python scripts/token_report.py                 # все сессии этого проекта
  python scripts/token_report.py --since 2026-07-18
  python scripts/token_report.py --session <id>  # одна сессия по имени файла
  python scripts/token_report.py --json          # машиночитаемо
  python scripts/token_report.py --projects-dir "C:/.../projects/<slug>"
"""

import argparse
import glob
import io
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, date

# --- вывод в utf-8 даже на cp1251-консоли Windows (см. AGENTS.md -> грабли) ---
try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
except Exception:
    pass

# --- Цены за 1,000,000 токенов (источник: skill claude-api, кэш 2026-06-24) ---
# input  = цена несохранённого входа
# output = цена выхода
# Множители кэша применяются к input: write5m=1.25x, write1h=2.0x, read=0.10x.
PRICES = {
    "claude-opus-4-8":  {"input": 5.00, "output": 25.00},
    "claude-opus-4-7":  {"input": 5.00, "output": 25.00},
    "claude-opus-4-6":  {"input": 5.00, "output": 25.00},
    # Sonnet 5: вводная цена $2/$10 действует до 2026-08-31 включительно,
    # далее стандарт $3/$15. Считаем по дате ответа - без выдумок.
    "claude-sonnet-5":  {"input": 3.00, "output": 15.00,
                         "intro": {"until": "2026-08-31", "input": 2.00, "output": 10.00}},
    "claude-sonnet-4-6": {"input": 3.00, "output": 15.00},
    "claude-haiku-4-5": {"input": 1.00, "output": 5.00},
}
CACHE_WRITE_5M = 1.25
CACHE_WRITE_1H = 2.00
CACHE_READ = 0.10

DEFAULT_PROJECTS_DIR = os.path.join(
    os.path.expanduser("~"), ".claude", "projects",
    "C--Users-User-Documents-GitHub-podcast-shorts",
)


def resolve_price(model, day):
    """Цена модели на конкретную дату (учитывает вводную цену Sonnet 5)."""
    if model is None:
        return None
    p = PRICES.get(model)
    if p is None:
        # неизвестная модель: пробуем префикс, иначе None (честно, не выдумываем)
        for key, val in PRICES.items():
            if model.startswith(key):
                p = val
                break
    if p is None:
        return None
    intro = p.get("intro")
    if intro and day is not None:
        try:
            until = datetime.strptime(intro["until"], "%Y-%m-%d").date()
            if day <= until:
                return {"input": intro["input"], "output": intro["output"]}
        except Exception:
            pass
    return {"input": p["input"], "output": p["output"]}


def cost_for(usage, price):
    """Стоимость одного ответа в $ по точным полям usage."""
    if price is None:
        return None
    inp = usage.get("input_tokens", 0) or 0
    out = usage.get("output_tokens", 0) or 0
    cr = usage.get("cache_read_input_tokens", 0) or 0
    cc = usage.get("cache_creation", {}) or {}
    w5 = cc.get("ephemeral_5m_input_tokens")
    w1 = cc.get("ephemeral_1h_input_tokens")
    if w5 is None and w1 is None:
        # нет разбивки - вся запись кэша считается как 5m (консервативно, дешевле)
        w5 = usage.get("cache_creation_input_tokens", 0) or 0
        w1 = 0
    w5 = w5 or 0
    w1 = w1 or 0
    pin = price["input"] / 1_000_000
    pout = price["output"] / 1_000_000
    return (
        inp * pin
        + out * pout
        + cr * pin * CACHE_READ
        + w5 * pin * CACHE_WRITE_5M
        + w1 * pin * CACHE_WRITE_1H
    )


def parse_day(ts):
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).date()
    except Exception:
        return None


def scan_session(path, since=None):
    """Разбирает один JSONL. Возвращает агрегаты по модели + границы времени."""
    by_model = defaultdict(lambda: {
        "input": 0, "output": 0, "cache_read": 0, "cache_write": 0,
        "cost_usd": 0.0, "cost_known": True, "responses": 0,
    })
    first_ts = None
    last_ts = None
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except Exception:
                continue
            ts = obj.get("timestamp")
            if ts:
                first_ts = first_ts or ts
                last_ts = ts
            if obj.get("type") != "assistant":
                continue
            msg = obj.get("message")
            if not isinstance(msg, dict) or "usage" not in msg:
                continue
            day = parse_day(ts)
            if since and day and day < since:
                continue
            u = msg["usage"]
            model = msg.get("model") or "unknown"
            price = resolve_price(model, day)
            m = by_model[model]
            m["responses"] += 1
            m["input"] += u.get("input_tokens", 0) or 0
            m["output"] += u.get("output_tokens", 0) or 0
            m["cache_read"] += u.get("cache_read_input_tokens", 0) or 0
            cc = u.get("cache_creation", {}) or {}
            m["cache_write"] += (
                (cc.get("ephemeral_5m_input_tokens") or 0)
                + (cc.get("ephemeral_1h_input_tokens") or 0)
            ) or (u.get("cache_creation_input_tokens", 0) or 0)
            c = cost_for(u, price)
            if c is None:
                m["cost_known"] = False
            else:
                m["cost_usd"] += c
    return by_model, first_ts, last_ts


def fmt_int(n):
    return f"{n:,}".replace(",", " ")


def main():
    ap = argparse.ArgumentParser(description="Точный учёт токенов/стоимости сессий Claude Code.")
    ap.add_argument("--projects-dir", default=DEFAULT_PROJECTS_DIR,
                    help="папка проекта в ~/.claude/projects/<slug>")
    ap.add_argument("--session", help="имя файла сессии (без .jsonl) или его часть")
    ap.add_argument("--since", help="YYYY-MM-DD: считать ответы не раньше этой даты")
    ap.add_argument("--json", action="store_true", help="машиночитаемый вывод")
    args = ap.parse_args()

    since = None
    if args.since:
        try:
            since = datetime.strptime(args.since, "%Y-%m-%d").date()
        except ValueError:
            print(f"ERROR: --since ждёт YYYY-MM-DD, получено {args.since!r}")
            return 2

    if not os.path.isdir(args.projects_dir):
        print(f"ERROR: нет папки сессий: {args.projects_dir}")
        print("Подсказка: транскрипты Claude Code лежат в ~/.claude/projects/<slug>/*.jsonl")
        return 2

    files = sorted(glob.glob(os.path.join(args.projects_dir, "*.jsonl")))
    if args.session:
        files = [f for f in files if args.session in os.path.basename(f)]
    if not files:
        print("Нет JSONL-сессий по заданному фильтру.")
        return 0

    sessions = []
    grand = defaultdict(lambda: {"input": 0, "output": 0, "cache_read": 0,
                                 "cache_write": 0, "cost_usd": 0.0,
                                 "cost_known": True, "responses": 0})
    for f in files:
        by_model, first_ts, last_ts = scan_session(f, since)
        if not by_model:
            continue
        sessions.append({"file": os.path.basename(f), "first_ts": first_ts,
                         "last_ts": last_ts, "by_model": by_model})
        for model, m in by_model.items():
            g = grand[model]
            for k in ("input", "output", "cache_read", "cache_write", "responses"):
                g[k] += m[k]
            g["cost_usd"] += m["cost_usd"]
            g["cost_known"] = g["cost_known"] and m["cost_known"]

    if args.json:
        out = {"sessions": [
            {"file": s["file"], "first_ts": s["first_ts"], "last_ts": s["last_ts"],
             "by_model": {mdl: dict(v) for mdl, v in s["by_model"].items()}}
            for s in sessions
        ], "total_by_model": {mdl: dict(v) for mdl, v in grand.items()}}
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    print("=" * 74)
    print("ТОЧНЫЙ УЧЁТ ТОКЕНОВ CLAUDE CODE  (только сессии Claude, не Grok)")
    print(f"Папка: {args.projects_dir}")
    if since:
        print(f"С даты: {since.isoformat()}")
    print("=" * 74)
    for s in sessions:
        print(f"\nСессия {s['file'][:12]}...  {s.get('first_ts','?')} -> {s.get('last_ts','?')}")
        for model, m in sorted(s["by_model"].items()):
            cost = f"${m['cost_usd']:.4f}" if m["cost_known"] else "$? (нет цены модели)"
            print(f"  {model:<20} ответов {m['responses']:>4} | "
                  f"in {fmt_int(m['input']):>10} out {fmt_int(m['output']):>9} "
                  f"| кэш чт {fmt_int(m['cache_read']):>10} зап {fmt_int(m['cache_write']):>9} "
                  f"| {cost}")

    print("\n" + "-" * 74)
    print("ИТОГО ПО МОДЕЛЯМ (если бы всё считалось по API-прайсу):")
    total_cost = 0.0
    total_known = True
    for model, g in sorted(grand.items()):
        if g["cost_known"]:
            total_cost += g["cost_usd"]
            cost = f"${g['cost_usd']:.4f}"
        else:
            total_known = False
            cost = "$? (нет цены)"
        print(f"  {model:<20} ответов {g['responses']:>4} | "
              f"in {fmt_int(g['input']):>11} out {fmt_int(g['output']):>10} "
              f"| кэш чт {fmt_int(g['cache_read']):>11} зап {fmt_int(g['cache_write']):>10} "
              f"| {cost}")
    tail = "" if total_known else "  (+ неизвестные модели без цены)"
    print("-" * 74)
    print(f"ИТОГО ~ ${total_cost:.4f} эквивалент API{tail}")
    print("Примечание: подписка Claude Code берёт по фикс-тарифу; это число - "
          "СКОЛЬКО СТОИЛО БЫ по токенам через API (для сравнения двух историй).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
