"""Đổi phông slide sang woff2 và ghi danh sách ký tự mỗi phông có.

Chỉ chạy khi đổi phông. Cần ba file tải từ https://github.com/google/fonts (ofl/arimo và
ofl/stixtwomath), đặt trong một thư mục với tên Arimo.ttf, Arimo-Italic.ttf, STIXTwoMath.ttf:

    uv run --no-project --with fonttools --with brotli tools/slide_fonts.py <thư mục>
"""

import json
import sys
from itertools import groupby
from pathlib import Path

from fontTools.ttLib import TTFont

CONTRACT = Path(__file__).resolve().parent.parent / "core/contract"


def convert(name: str, source: Path) -> set[int]:
    font = TTFont(source / f"{name}.ttf")
    found = set(font.getBestCmap())
    font.flavor = "woff2"
    font.save(CONTRACT / f"ts/slide/fonts/{name}.woff2")
    return found


def ranges(codes: set[int]) -> list[list[int]]:
    """Các đoạn mã liền nhau, gồm cả hai đầu."""
    found = []
    for _, group in groupby(enumerate(sorted(codes)), lambda pair: pair[1] - pair[0]):
        run = [code for _, code in group]
        found.append([run[0], run[-1]])
    return found


def main() -> None:
    source = Path(sys.argv[1])
    text = convert("Arimo", source) & convert("Arimo-Italic", source)
    data = {"text": ranges(text), "math": ranges(convert("STIXTwoMath", source))}
    path = CONTRACT / "lecture_contract/glyphs.json"
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n", "utf-8")


if __name__ == "__main__":
    main()
