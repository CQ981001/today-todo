from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw


def create_icon(output: Path) -> None:
    canvas_size = 1024
    image = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    mask = Image.new("L", image.size, 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle(
        (64, 64, 960, 960),
        radius=232,
        fill=255,
    )

    gradient = Image.new("RGBA", image.size)
    pixels = gradient.load()
    start = (91, 141, 239)
    end = (40, 95, 207)
    for y in range(canvas_size):
        for x in range(canvas_size):
            ratio = (x + y) / (2 * (canvas_size - 1))
            pixels[x, y] = tuple(
                round(start[index] * (1 - ratio) + end[index] * ratio)
                for index in range(3)
            ) + (255,)
    image.paste(gradient, (0, 0), mask)

    draw = ImageDraw.Draw(image)
    draw.line(
        [(274, 522), (434, 674), (762, 342)],
        fill=(255, 255, 255, 255),
        width=96,
        joint="curve",
    )
    for point in [(274, 522), (434, 674), (762, 342)]:
        radius = 48
        draw.ellipse(
            (
                point[0] - radius,
                point[1] - radius,
                point[0] + radius,
                point[1] + radius,
            ),
            fill=(255, 255, 255, 255),
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(
        output,
        format="ICO",
        sizes=[
            (16, 16),
            (24, 24),
            (32, 32),
            (48, 48),
            (64, 64),
            (128, 128),
            (256, 256),
        ],
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate the TodayTodo Windows icon.")
    parser.add_argument("output", type=Path)
    arguments = parser.parse_args()
    create_icon(arguments.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
