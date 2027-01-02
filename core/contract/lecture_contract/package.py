"""Thứ mà entry point của package trỏ tới."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from lecture_contract.blocks import BlockType
from lecture_contract.manifest import Manifest


@dataclass(frozen=True)
class Package:
    manifest: Manifest
    blocks: Sequence[BlockType[Any]] = ()
