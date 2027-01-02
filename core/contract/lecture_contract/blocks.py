"""Phần máy chủ của một khối slide (spec/core/03, mục 5)."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Annotated, Any
from uuid import UUID

from pydantic import Field, GetCoreSchemaHandler
from pydantic_core import CoreSchema, core_schema

from lecture_contract.data import Data


class FileRef(UUID):
    """Mã một file mà khối đang dùng.

    File trong dữ liệu khối phải khai bằng kiểu này, không dùng UUID hay chữ: nhờ nó core biết
    file nào còn dùng để không dọn nhầm, và gửi kèm đường dẫn cho trình duyệt.
    """

    @classmethod
    def __get_pydantic_core_schema__(cls, _: Any, handler: GetCoreSchemaHandler) -> CoreSchema:
        return core_schema.no_info_after_validator_function(
            lambda value: cls(str(value)), handler(UUID)
        )


class Step(Data):
    """Một bước hiện, tức một lần bấm khi trình chiếu."""

    # Lấy từ `id` của phần tử trong khối, không lấy từ số thứ tự.
    id: Annotated[str, Field(min_length=1, max_length=80)]
    # Đáp án chỉ hiện khi giáo viên bấm.
    answer: bool = False


@dataclass(frozen=True)
class BlockType[D: Data]:
    """Thẻ E3 thêm `prepare`."""

    # Tên đầy đủ `<mã package>.<khối>`, trùng với phần web.
    name: str
    version: int
    model: type[D]
    # Bản chữ: để đối chiếu nguồn, viết lời đọc, và hiện khi thiếu package.
    text: Callable[[D], str]
    # Mẫu cho AI.
    example: D
    # Các bước hiện theo thứ tự. Không khai thì khối hiện đủ ngay khi slide mở.
    steps: Callable[[D], Sequence[Step]] | None = None
    # Nhận phiên bản cũ và dữ liệu ở phiên bản đó, trả dữ liệu ở phiên bản liền sau.
    upgrade: Callable[[int, dict[str, Any]], dict[str, Any]] | None = None

    def __post_init__(self) -> None:
        if self.version > 1 and self.upgrade is None:
            raise ValueError(f"khối {self.name} phiên bản {self.version} phải có hàm upgrade")
