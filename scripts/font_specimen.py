"""Сравнение шрифтов ДЛЯ СУБТИТРОВ на реальных размерах кадра 1080x1920.

Зачем отдельный инструмент: шрифт бренда и шрифт субтитров — разные работы.
Бренд рисуют для сайта и логотипа (крупно, статично, зритель смотрит секундами),
субтитр читают за 0.8–1.5 с на телефоне, в движении, часто на ходу. Поэтому
брендовый шрифт нельзя ставить в титры «потому что он брендовый» — его надо
СНАЧАЛА посмотреть в тех размерах, в которых он будет жить.

Что проверяем глазами по листу:
  1. читается ли строка целиком за ~1 с (высота строчных, просветы букв);
  2. есть ли достаточно ЖИРНОЕ начертание — субтитр на видео живёт на 700–900,
     светлые веса «плывут» на движущемся фоне;
  3. как выглядит КАПС (ключевое слово у нас капсом) и цифры;
  4. узбекские oʻ/gʻ — рисуются ли и не сливаются ли с соседней буквой;
  5. поведение на лаймовой плашке (тёмным по светлому) — там шрифт «толстеет».

Запуск:
    PYTHONUTF8=1 python scripts/font_specimen.py --out clients/korbor/probes/fonts
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PROJECT = Path(__file__).resolve().parent.parent
PUBLIC = PROJECT / "textengine" / "public"

W, H = 1080, 1920
BG = "#141420"
LIME = "#CEFD55"
WHITE = "#FFFFFF"

# Кандидаты: (подпись, файл, максимальный вес шрифта как факт)
CANDIDATES = [
    ("Cal Sans (бренд, заголовки)", "CalSans-Regular.ttf", "один вес (400)"),
    ("Manrope ExtraBold (бренд, текст)", "Manrope-ExtraBold.ttf", "макс. 800"),
    ("Montserrat ExtraBold", "Montserrat-ExtraBold.ttf", "800"),
    ("Montserrat Black", "Montserrat-Black.ttf", "900"),
    ("Oswald Bold (узкий)", "Oswald-Bold.ttf", "700, узкий"),
    ("Anton (плотный капс)", "Anton-Regular.ttf", "один вес, очень плотный"),
]

LINE = "Oʻzingni top"          # с узбекским апострофом
CAPS = "BIRINCHI BOʻL"
DIGITS = "2026 · 12 oy · 3–5"


def load(name: str, size: int) -> ImageFont.FreeTypeFont | None:
    p = PUBLIC / name
    if not p.exists():
        return None
    return ImageFont.truetype(str(p), size)


_CMAP: dict[str, set[int]] = {}


def codepoints(name: str) -> set[int]:
    """Что шрифт РЕАЛЬНО умеет — читаем cmap файла, а не список имён."""
    if name in _CMAP:
        return _CMAP[name]
    cps: set[int] = set()
    try:
        from fontTools.ttLib import TTFont
        f = TTFont(str(PUBLIC / name))
        for t in f["cmap"].tables:
            cps |= set(t.cmap.keys())
    except Exception:
        pass
    _CMAP[name] = cps
    return cps


# То же правило, что в движке (ENGINE-FIXME §8.2): подменяем ТОЛЬКО если
# глифа нет. Лист обязан показывать то, что зритель увидит в ролике, иначе
# сравнение врёт — без подмены Cal Sans/Manrope печатают пустой квадрат.
FALLBACK = {0x02BB: "‘", 0x02BC: "’"}


def shape(text: str, font_file: str) -> tuple[str, bool]:
    """(готовая строка, была ли подмена апострофа)"""
    cps = codepoints(font_file)
    out, changed = [], False
    for ch in text:
        cp = ord(ch)
        if cp in FALLBACK and cp not in cps:
            out.append(FALLBACK[cp])
            changed = True
        else:
            out.append(ch)
    return "".join(out), changed


def draw_row(d: ImageDraw.ImageDraw, y: int, label: str, note: str,
             font_file: str, sub_px: int, caps_px: int) -> int:
    """Одна строка листа: подпись + субтитр белым + капс на лаймовой плашке."""
    small = load("Manrope-Regular.ttf", 26) or ImageFont.load_default()
    line, sub_changed = shape(LINE, font_file)
    caps, _ = shape(CAPS, font_file)
    mark = "  · апостроф ПОДМЕНЁН движком (ʻ -> ‘)" if sub_changed else "  · ʻ родной"
    d.text((60, y), f"{label}  —  {note}{mark}", font=small,
           fill="#C9A227" if sub_changed else "#8A8AA0")
    y += 40

    f_sub = load(font_file, sub_px)
    if f_sub is None:
        d.text((60, y), f"НЕТ ФАЙЛА {font_file}", font=small, fill="#FF6B6B")
        return y + 60
    d.text((60, y), line, font=f_sub, fill=WHITE)
    y += sub_px + 18

    f_caps = load(font_file, caps_px)
    box = d.textbbox((0, 0), caps, font=f_caps)
    pad_x, pad_y = 22, 14
    d.rounded_rectangle(
        [60, y, 60 + (box[2] - box[0]) + pad_x * 2, y + (box[3] - box[1]) + pad_y * 2],
        radius=14, fill=LIME)
    d.text((60 + pad_x - box[0], y + pad_y - box[1]), caps, font=f_caps, fill=BG)
    y += (box[3] - box[1]) + pad_y * 2 + 14

    f_dig = load(font_file, 40)
    d.text((60, y), DIGITS, font=f_dig, fill=LIME)
    return y + 40 + 46


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="clients/korbor/probes/fonts")
    ap.add_argument("--sub-px", type=int, default=56,
                    help="кегль субтитра — как в движке на 1080x1920")
    ap.add_argument("--caps-px", type=int, default=64)
    args = ap.parse_args()

    out = (PROJECT / args.out) if not Path(args.out).is_absolute() else Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    # Лист 1: все кандидаты подряд, один размер — сравнение «кто читается».
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    title = load("Manrope-ExtraBold.ttf", 34) or ImageFont.load_default()
    d.text((60, 50), "Шрифты в РАЗМЕРЕ СУБТИТРА (1080x1920)", font=title, fill=WHITE)
    sub = load("Manrope-Regular.ttf", 24)
    d.text((60, 96), f"строка {args.sub_px}px · капс на плашке {args.caps_px}px · "
                     "цифры 40px", font=sub, fill="#8A8AA0")
    y = 150
    for label, file, note in CANDIDATES:
        y = draw_row(d, y, label, note, file, args.sub_px, args.caps_px)
        if y > H - 200:
            break
    p1 = out / "font-compare-subtitle-size.png"
    img.save(p1)

    # Лист 2: тест на мелком кегле — субтитр в 2 строки, как на телефоне.
    img2 = Image.new("RGB", (W, H), BG)
    d2 = ImageDraw.Draw(img2)
    d2.text((60, 50), "Тот же текст МЕЛКО (как читает зритель телефона)",
            font=title, fill=WHITE)
    y = 150
    for label, file, note in CANDIDATES:
        y = draw_row(d2, y, label, note, file, 38, 44)
        if y > H - 160:
            break
    p2 = out / "font-compare-small.png"
    img2.save(p2)

    print(f"готово: {p1}")
    print(f"        {p2}")
    print("Смотреть ГЛАЗАМИ: читается ли строка за секунду, хватает ли жира,")
    print("не слипается ли oʻ, как ведёт себя капс на лайме.")


if __name__ == "__main__":
    sys.exit(main())
