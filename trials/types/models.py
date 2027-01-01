"""Mẫu kiểu dữ liệu: khung slide của core và một khối của package giả có nhiều kiểu con."""
import json
import sys
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    # Máy chủ luôn trả đủ trường, nên trường có giá trị mặc định cũng là bắt buộc ở phía web
    model_config = ConfigDict(extra="forbid", json_schema_serialization_defaults_required=True)


class FileRef(Strict):
    file_id: str
    url: str | None = Field(default=None, description="Máy chủ điền khi trả về")


class Say(Strict):
    kind: Literal["say"]
    id: str
    text: str
    spoken: str | None = None


class Clip(Strict):
    kind: Literal["clip"]
    id: str
    file: FileRef
    start: float = 0
    end: float


class Pause(Strict):
    kind: Literal["pause"]
    id: str
    seconds: float


class SampleBlock(Strict):
    """Dữ liệu khối của package giả."""
    items: list[Annotated[Say | Clip | Pause, Field(discriminator="kind")]]
    level: Literal[1, 2, 3] = 1


class Block(Strict):
    id: str
    type: str
    v: int
    zone: Literal["main", "left", "right"]
    data: Any
    text: str = ""


class Slide(Strict):
    id: str
    rev: int
    title: str
    blocks: list[Block]


def drop_titles(node):
    """Bỏ nhãn Pydantic tự đặt cho từng trường; để lại thì `data: Any` sinh ra một interface riêng."""
    if isinstance(node, dict):
        for field in node.get("properties", {}).values():
            field.pop("title", None)
        for value in node.values():
            drop_titles(value)
    elif isinstance(node, list):
        for value in node:
            drop_titles(value)
    return node


if __name__ == "__main__":
    model = {"core": Slide, "sample": SampleBlock}[sys.argv[1]]
    print(json.dumps(drop_titles(model.model_json_schema(mode="serialization")), ensure_ascii=False, indent=1, sort_keys=True))
