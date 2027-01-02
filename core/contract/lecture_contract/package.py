"""Thứ mà entry point của package trỏ tới."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from lecture_contract.data import Data
from lecture_contract.manifest import Manifest


@dataclass(frozen=True)
class BlockType[D: Data]:
    """Phần máy chủ của một khối slide (spec/core/03, mục 5).

    Thẻ B1 thêm `steps` và `upgrade`, thẻ E3 thêm `prepare`.
    """

    # Tên đầy đủ `<mã package>.<khối>`, trùng với phần web.
    name: str
    version: int
    model: type[D]
    # Bản chữ: để đối chiếu nguồn, viết lời đọc, và hiện khi thiếu package.
    text: Callable[[D], str]
    # Mẫu cho AI.
    example: D


@dataclass(frozen=True)
class Package:
    manifest: Manifest
    blocks: Sequence[BlockType[Any]] = ()
