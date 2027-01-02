"""Đọc và kiểm khối bằng phần máy chủ của nó, dù khối của core hay của package."""

import logging
from collections.abc import Iterable, Iterator
from typing import Any, Self

from lecture_contract import BlockType, FileRef, Step
from pydantic import BaseModel, ValidationError

from lecture_core.lessons.content import Block
from lecture_core.lessons.core_blocks import CORE_BLOCKS
from lecture_core.packages.registry import Packages

log = logging.getLogger(__name__)

type Problem = dict[str, Any]


class BadBlock(Exception):
    """`problems`: chỗ sai tính từ gốc của khối, theo mẫu `fields` của API."""

    def __init__(self, problems: list[Problem]) -> None:
        super().__init__("khối sai")
        self.problems = problems


def files_in(value: object) -> Iterator[FileRef]:
    """Mọi `FileRef` nằm trong dữ liệu đã kiểm."""
    if isinstance(value, FileRef):
        yield value
    elif isinstance(value, BaseModel):
        for _, item in value:
            yield from files_in(item)
    elif isinstance(value, dict):
        for item in value.values():
            yield from files_in(item)
    elif isinstance(value, list | tuple | set | frozenset):
        for item in value:
            yield from files_in(item)


class Blocks:
    def __init__(self, types: Iterable[BlockType[Any]] = ()) -> None:
        self._types = {block.name: block for block in types}

    @classmethod
    def of(cls, packages: Packages) -> Self:
        """Khối của core và của mọi package đang chạy."""
        own = [block for package in packages.on.values() for block in package.blocks]
        return cls([*CORE_BLOCKS, *own])

    def get(self, name: str) -> BlockType[Any] | None:
        return self._types.get(name)

    def make(self, block_id: str, name: str, v: int, zone: str, data: dict[str, Any]) -> Block:
        """Nâng lên bản mới nhất, kiểm, rồi tính phần máy chủ giữ. Sai thì ném BadBlock."""
        kind = self._types.get(name)
        if kind is None:
            raise BadBlock([{"at": ["type"], "type": "unknown_block"}])
        if not 1 <= v <= kind.version:
            raise BadBlock([{"at": ["v"], "type": "unknown_version"}])
        try:
            for version in range(v, kind.version):
                assert kind.upgrade
                data = kind.upgrade(version, data)
            model = kind.model.model_validate(data)
            steps = list(kind.steps(model)) if kind.steps else []
            text = kind.text(model)
        except ValidationError as error:
            raise BadBlock(
                [{"at": ["data", *item["loc"]], "type": item["type"]} for item in error.errors()]
            ) from None
        except Exception as error:
            # Lỗi trong code của package. Lời lỗi có thể chứa nội dung bài nên không ghi.
            log.error("Khối %s lỗi khi kiểm: %s", name, type(error).__name__)
            raise BadBlock([{"at": [], "type": "block_failed"}]) from None
        if len({step.id for step in steps}) != len(steps):
            raise BadBlock([{"at": ["data"], "type": "repeated_step"}])
        return Block(
            id=block_id,
            type=name,
            v=kind.version,
            zone=zone,
            data=model.model_dump(mode="json"),
            text=text,
            steps=[Step(id=step.id, answer=step.answer) for step in steps],
            files=sorted(set(files_in(model))),
        )

    def open(self, stored: Block) -> Block | None:
        """Khối đã lưu, nâng lên bản mới. None: thiếu package hoặc nâng lỗi, chỉ còn bản chữ."""
        try:
            return self.make(stored.id, stored.type, stored.v, stored.zone, stored.data)
        except BadBlock as error:
            log.warning("Không mở được khối %s: %s", stored.type, error.problems[0]["type"])
            return None
