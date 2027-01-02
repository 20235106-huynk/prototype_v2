"""Chia chữ của tài liệu thành mục có mã, để dàn ý và slide trích dẫn (spec/core/06, mục 3).

Thẻ C1 nhận thêm tiêu đề không có dấu `#` và giữ mã khi đọc thêm trang.
"""

import re
import unicodedata

from lecture_contract import Data

HEADING = re.compile(r"#{1,6}\s+(.+?)\s*#*")
# Mục dài hơn thì chia tiếp theo đoạn, để trích dẫn còn chỉ đúng chỗ.
LONG = 3000
TITLE_LENGTH = 80


class Passage(Data):
    """Một mục của tài liệu."""

    id: str
    title: str
    text: str


def split_sections(text: str) -> list[Passage]:
    """Rỗng nếu tài liệu chỉ có tiêu đề hoặc khoảng trắng."""
    clean = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    title = ""
    paragraphs: list[str] = []
    found: list[tuple[str, str]] = []

    def close() -> None:
        for part in _pieces(paragraphs):
            found.append((title or _short(part.split("\n")[0]), part))
        paragraphs.clear()

    for block in re.split(r"\n\s*\n|(?m:^(?=#{1,6}\s))", clean):
        first, _, rest = block.strip().partition("\n")
        if heading := HEADING.fullmatch(first):
            close()
            title = _short(heading[1])
            block = rest
        if block.strip():
            paragraphs.append(block.strip())
    close()
    return [
        Passage(id=f"sec_{number:02}", title=title, text=text)
        for number, (title, text) in enumerate(found, 1)
    ]


def _pieces(paragraphs: list[str]) -> list[str]:
    pieces: list[str] = []
    for paragraph in paragraphs:
        if pieces and len(pieces[-1]) + len(paragraph) <= LONG:
            pieces[-1] += f"\n\n{paragraph}"
        else:
            pieces.append(paragraph)
    return pieces


def _short(title: str) -> str:
    return title if len(title) <= TITLE_LENGTH else title[: TITLE_LENGTH - 1].rstrip() + "…"
