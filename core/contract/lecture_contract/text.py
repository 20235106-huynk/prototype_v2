"""Chữ có đậm, nghiêng, màu nhấn, dùng chung cho mọi khối."""

from collections.abc import Iterable
from typing import Annotated

from pydantic import Field

from lecture_contract.data import Data
from lecture_contract.manifest import Language


class Run(Data):
    """Một đoạn chữ cùng kiểu."""

    text: Annotated[str, Field(min_length=1, max_length=2000)]
    bold: bool = False
    italic: bool = False
    accent: bool = False
    # None: ngôn ngữ nội dung của bài.
    language: Language | None = None


RichText = Annotated[list[Run], Field(max_length=40)]


def plain(runs: Iterable[Run]) -> str:
    return "".join(run.text for run in runs)
