"""Phần máy chủ của các khối có sẵn trong core. Phần web ở `web/features/slide/blocks`.

Thẻ C6 thêm hình, bảng, âm thanh và câu hỏi chọn đáp án.
"""

from typing import Annotated, Literal

from lecture_contract import BlockType, Data, RichText, Run, Step, plain
from pydantic import AfterValidator, Field

from lecture_core.lessons.content import Id


class Line(Data):
    """Một đoạn của khối chữ, hoặc một ý của danh sách."""

    id: Id
    text: RichText


def _unique(lines: list[Line]) -> list[Line]:
    if len({line.id for line in lines}) != len(lines):
        raise ValueError("hai dòng trùng mã")
    return lines


_Lines = Annotated[list[Line], AfterValidator(_unique)]


class TextBlock(Data):
    lines: Annotated[_Lines, Field(min_length=1, max_length=10)]
    size: Literal["normal", "large"] = "normal"


class ListBlock(Data):
    lines: Annotated[_Lines, Field(min_length=1, max_length=12)]
    numbered: bool = False
    # Mỗi lần bấm hiện một ý. Tắt thì hiện cả danh sách ngay khi slide mở.
    one_by_one: bool = False


def _text(block: TextBlock | ListBlock) -> str:
    return "\n".join(plain(line.text) for line in block.lines)


def _list_steps(block: ListBlock) -> list[Step]:
    return [Step(id=line.id) for line in block.lines] if block.one_by_one else []


CORE_BLOCKS = (
    BlockType(
        name="text",
        version=1,
        model=TextBlock,
        text=_text,
        example=TextBlock(
            lines=[
                Line(
                    id="a",
                    text=[Run(text="Một đoạn ngắn, "), Run(text="nhấn ý chính", accent=True)],
                )
            ]
        ),
    ),
    BlockType(
        name="list",
        version=1,
        model=ListBlock,
        text=_text,
        steps=_list_steps,
        example=ListBlock(
            lines=[
                Line(id="a", text=[Run(text="Ý thứ nhất")]),
                Line(id="b", text=[Run(text="Ý thứ hai")]),
            ],
            one_by_one=True,
        ),
    ),
)
