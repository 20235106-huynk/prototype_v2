"""Khối thẻ: một dãy chữ và cặp, kèm hình và âm thanh.

Đủ nhỏ để đọc, mà vẫn thử được kiểu dữ liệu nhiều dạng con và mọi thành phần vẽ.
"""

from typing import Annotated, Literal

from lecture_contract import BlockType, Data, FileRef, Step
from pydantic import Field


class Word(Data):
    kind: Literal["word"] = "word"
    id: str
    text: str


class Pair(Data):
    kind: Literal["pair"] = "pair"
    id: str
    left: str
    right: str
    hint: str | None = None


class Card(Data):
    items: list[Annotated[Word | Pair, Field(discriminator="kind")]] = Field(max_length=10)
    size: Literal[1, 2, 3] = 1
    picture: FileRef | None = None
    sound: FileRef | None = None


def card_text(card: Card) -> str:
    return "\n".join(
        item.text if isinstance(item, Word) else f"{item.left}: {item.right}" for item in card.items
    )


def card_steps(card: Card) -> list[Step]:
    """Vế phải của mỗi cặp là một đáp án."""
    return [Step(id=item.id, answer=True) for item in card.items if isinstance(item, Pair)]


CARD = BlockType(
    name="sample.card",
    version=1,
    model=Card,
    text=card_text,
    steps=card_steps,
    example=Card(items=[Word(id="a", text="Xin chào"), Pair(id="b", left="Một", right="Hai")]),
)
