"""Kiểu của dàn ý, slide và cảnh, đúng như lưu trong bảng bài (spec/core/04, mục 3 đến 6)."""

from typing import Annotated, Any, Literal, Self
from uuid import UUID

from lecture_contract import Data, FileRef, Step
from lecture_contract.manifest import Code, Language
from pydantic import Field, model_validator

# Trình duyệt hoặc AI đặt mã. Không có dấu chấm, vì mã bước là `<khối>.<bước>`.
Id = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,40}$")]
Title = Annotated[str, Field(max_length=300)]

# Vùng của từng bố cục. Thẻ B2 thêm kích thước.
LAYOUTS = {
    "opening": ("main",),
    "one": ("main",),
    "two": ("left", "right"),
    "picture": ("picture", "main"),
    "summary": ("main",),
}
Layout = Literal["opening", "one", "two", "picture", "summary"]

# Người giảng luôn có sẵn, không nằm trong `lessons.speakers`.
TEACHER = "teacher"


class Speaker(Data):
    id: Id
    name: Title
    voice: str


# Dàn ý


class Section(Data):
    id: Id
    name: Title
    # Mã hoạt động trong khung của loại tiết.
    activity: Code
    minutes: int = Field(ge=1, le=600)
    goals: list[Annotated[str, Field(max_length=1000)]] = Field(max_length=20)
    # Mã các mục của tài liệu.
    sources: list[str] = Field(max_length=100)
    # Dành cho package.
    data: dict[str, Any]


class Outline(Data):
    sections: list[Section]
    # `content_version` của bài lúc dàn ý đổi lần cuối.
    rev: int
    # Dấu vết của thông tin bài lúc lập dàn ý.
    source: str


# Cảnh


class Speech(Data):
    """Một đoạn của câu: cùng ngôn ngữ, người nói và tốc độ."""

    # Hiện ở phụ đề.
    text: str = Field(max_length=2000)
    # Gửi cho máy đọc, khi khác chữ ở phụ đề.
    spoken: str | None = Field(max_length=2000)
    language: Language
    speaker: Id
    speed: float = Field(ge=0.5, le=2)


class _Part(Data):
    id: Id
    # Mã bước `<khối>.<bước>`. None: lúc slide vừa mở.
    step: str | None


class Say(_Part):
    kind: Literal["say"]
    pieces: list[Speech] = Field(min_length=1, max_length=20)


class Clip(_Part):
    kind: Literal["clip"]
    file: FileRef
    start: float = Field(ge=0)
    end: float
    text: str = Field(max_length=5000)

    @model_validator(mode="after")
    def _forward(self) -> Self:
        if self.end <= self.start:
            raise ValueError("đoạn âm thanh phải kết thúc sau lúc bắt đầu")
        return self


class Pause(_Part):
    kind: Literal["pause"]
    seconds: float = Field(gt=0, le=120)
    # Ngắt, chờ nói theo, chờ trả lời.
    reason: Literal["break", "repeat", "answer"]


type Part = Annotated[Say | Clip | Pause, Field(discriminator="kind")]


class Scene(Data):
    parts: list[Part]
    # Mã các bước của slide lúc lưu, để biết bước nào vừa mất.
    steps: list[str]
    # Dấu vết của chữ và số bước lúc viết cảnh.
    source: str
    # Lời của một bước đã mất vừa dồn sang bước khác.
    needs_review: bool


# Slide


class Block(Data):
    id: Id
    type: str
    # Phiên bản dữ liệu.
    v: int
    zone: str
    data: dict[str, Any]
    # Ba trường dưới do máy chủ tính từ `data`, và còn nguyên khi package bị gỡ.
    text: str
    steps: list[Step]
    files: list[UUID]


class Slide(Data):
    id: Id
    # `content_version` của bài lúc slide đổi lần cuối. Không đếm riêng từng slide, để slide bị xóa
    # rồi thêm lại không trùng số với bản mà một thẻ trình duyệt khác đang giữ.
    rev: int
    section_id: Id | None
    title: Title
    layout: Layout
    blocks: list[Block]
    notes: str
    scene: Scene | None
    # Thẻ C7 thêm căn cứ của từng ý và các chỗ cần xem.
    trust: Literal["grounded", "needs_review", "manual"]
    hidden_in_video: bool
    # Bản trước khi AI soạn lại slide này.
    previous: dict[str, Any] | None = None

    def steps(self) -> list[Step]:
        """Bước của cả slide: hết khối trước rồi tới khối sau."""
        return [
            Step(id=f"{block.id}.{step.id}", answer=step.answer)
            for block in self.blocks
            for step in block.steps
        ]


class Deck(Data):
    # Giữ nguyên JSON: chỉ slide được sửa mới đọc và ghi lại, slide khác không bị đụng tới.
    slides: list[dict[str, Any]]
    # Dấu vết của dàn ý lúc soạn.
    source: str
