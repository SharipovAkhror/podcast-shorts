"""White rounded-rect mask on transparent/black for ffmpeg alphamerge."""
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "assets" / "mocks" / "rounded-mask-920.png"
SIZE = 920
RADIUS = 56


def main() -> None:
    im = Image.new("L", (SIZE, SIZE), 0)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, SIZE - 1, SIZE - 1], radius=RADIUS, fill=255)
    im.save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()
