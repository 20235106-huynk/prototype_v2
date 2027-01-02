"""Hợp đồng: phần công khai duy nhất của core mà package được gọi."""

from lecture_contract.data import Data
from lecture_contract.errors import RunStopped, TemporaryError
from lecture_contract.manifest import (
    Activity,
    Choice,
    ChoiceOption,
    Languages,
    LessonType,
    Manifest,
    NumberOption,
    Option,
    Price,
    RunSpec,
    Setting,
    ToggleOption,
)
from lecture_contract.package import BlockType, Package

# Package viết theo phiên bản khác thì bị tắt (spec/core/03, mục 10).
CONTRACT_VERSION = 1

__all__ = [
    "CONTRACT_VERSION",
    "Activity",
    "BlockType",
    "Choice",
    "ChoiceOption",
    "Data",
    "Languages",
    "LessonType",
    "Manifest",
    "NumberOption",
    "Option",
    "Package",
    "Price",
    "RunSpec",
    "RunStopped",
    "Setting",
    "TemporaryError",
    "ToggleOption",
]
