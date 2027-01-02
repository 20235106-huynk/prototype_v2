"""Bản khai của package (spec/core/03, mục 3). Chỉ là dữ liệu; core tự vẽ giao diện từ đó."""

from collections import Counter
from collections.abc import Iterable
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from lecture_contract.data import Data

# Mã là tiền tố của khối, việc chạy, schema và biến môi trường.
Code = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$", max_length=40)]
Label = Annotated[str, Field(min_length=1, max_length=100)]
Language = Annotated[str, Field(pattern=r"^[a-z]{2,3}(-[A-Z]{2})?$")]


def _no_repeats(what: str, ids: Iterable[str]) -> None:
    if repeated := [item for item, count in Counter(ids).items() if count > 1]:
        raise ValueError(f"{what} bị trùng mã: {', '.join(repeated)}")


class Price(Data):
    cost: int = Field(ge=0)
    # Số lượt mỗi ngày không mất credit.
    free_per_day: int = Field(default=0, ge=0)


class Activity(Data):
    """Một hoạt động trong khung của loại tiết."""

    id: Code
    name: Label
    # Bốn vai mà core hiểu: mở đầu, kiến thức, luyện tập, vận dụng.
    role: Literal["opening", "knowledge", "practice", "application"]
    # Phần trăm thời gian của tiết.
    share: int = Field(ge=1, le=100)


class LessonType(Data):
    id: Code
    name: Label
    activities: list[Activity] = Field(min_length=1)

    @model_validator(mode="after")
    def _whole_lesson(self) -> Self:
        _no_repeats(f"hoạt động của loại tiết {self.id}", (item.id for item in self.activities))
        if (total := sum(item.share for item in self.activities)) != 100:
            raise ValueError(f"thời gian của loại tiết {self.id} là {total}%, phải là 100%")
        return self


class Choice(Data):
    id: Code
    label: Label


class ChoiceOption(Data):
    kind: Literal["choice"] = "choice"
    id: Code
    label: Label
    choices: list[Choice] = Field(min_length=2)
    default: Code

    @model_validator(mode="after")
    def _default_exists(self) -> Self:
        _no_repeats(f"lựa chọn của {self.id}", (item.id for item in self.choices))
        if self.default not in {item.id for item in self.choices}:
            raise ValueError(f"giá trị mặc định của {self.id} không nằm trong các lựa chọn")
        return self


class ToggleOption(Data):
    kind: Literal["toggle"] = "toggle"
    id: Code
    label: Label
    default: bool


class NumberOption(Data):
    kind: Literal["number"] = "number"
    id: Code
    label: Label
    minimum: int
    maximum: int
    default: int

    @model_validator(mode="after")
    def _default_in_range(self) -> Self:
        if not self.minimum <= self.default <= self.maximum:
            raise ValueError(f"giá trị mặc định của {self.id} nằm ngoài khoảng cho phép")
        return self


Option = Annotated[ChoiceOption | ToggleOption | NumberOption, Field(discriminator="kind")]


class Languages(Data):
    """Ngôn ngữ mặc định; giáo viên đổi được."""

    content: Language
    explanation: Language


class Setting(Data):
    """Một biến cấu hình. Biến môi trường là `<MÃ PACKAGE>_<name>`."""

    name: str = Field(pattern=r"^[A-Z][A-Z0-9_]*$")
    description: Label
    # Thiếu biến bắt buộc thì cả package bị tắt.
    required: bool = False


class RunSpec(Data):
    """Việc chạy thêm của package. Tên đầy đủ là `<mã package>.<id>`."""

    id: Code
    name: Label
    writes: Literal["lesson", "supply"]
    price: Price


class Manifest(Data):
    id: Code
    name: Label
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    # Phiên bản hợp đồng đã viết theo. Ghi số, không lấy CONTRACT_VERSION, để lệch thì biết.
    contract_version: int
    lesson_types: list[LessonType] = Field(min_length=1)
    options: list[Option] = []
    # Khối của core mà package cho dùng. Khối riêng khai ở `Package.blocks`.
    core_blocks: list[Code] = []
    languages: Languages
    settings: list[Setting] = []
    runs: list[RunSpec] = []

    @model_validator(mode="after")
    def _unique(self) -> Self:
        _no_repeats("loại tiết", (item.id for item in self.lesson_types))
        _no_repeats("tùy chọn", (item.id for item in self.options))
        _no_repeats("khối của core", self.core_blocks)
        _no_repeats("biến cấu hình", (item.name for item in self.settings))
        _no_repeats("việc chạy", (item.id for item in self.runs))
        return self
