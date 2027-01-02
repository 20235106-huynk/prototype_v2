"""Những gì hai việc dàn ý và soạn slide cần đọc từ bài."""

from dataclasses import dataclass
from uuid import UUID

from lecture_contract import LessonType, Package
from sqlalchemy.ext.asyncio import AsyncSession

from lecture_core.errors import ApiError
from lecture_core.lessons.models import Lesson
from lecture_core.materials.models import Material
from lecture_core.materials.sections import Passage
from lecture_core.packages.registry import Packages


@dataclass(frozen=True)
class Source:
    lesson: Lesson
    package: Package
    lesson_type: LessonType
    passages: list[Passage]

    def describe(self) -> str:
        """Thông tin bài, để đầu lời nhắc."""
        lesson = self.lesson
        return (
            f"Bài: {lesson.title}\nMôn: {self.package.manifest.name}\nLớp: {lesson.grade}\n"
            f"Thời gian: {lesson.minutes} phút\nLoại tiết: {self.lesson_type.name}"
        )


def find_package(packages: Packages, lesson: Lesson) -> tuple[Package, LessonType]:
    package = packages.on.get(lesson.package or "")
    types = package.manifest.lesson_types if package else []
    lesson_type = next((item for item in types if item.id == lesson.lesson_type), None)
    if package is None or lesson_type is None:
        message = "Môn của bài đang tắt nên chưa dùng AI được. Bạn liên hệ quản trị viên."
        raise ApiError(409, "package_unavailable", message)
    return package, lesson_type


async def read_source(db: AsyncSession, packages: Packages, lesson_id: UUID) -> Source:
    lesson = await db.get_one(Lesson, lesson_id)
    package, lesson_type = find_package(packages, lesson)
    material = await db.get_one(Material, lesson.material_id)
    passages = [Passage.model_validate(section) for section in material.sections]
    return Source(lesson, package, lesson_type, passages)


def quote(passages: list[Passage]) -> str:
    """Chữ tài liệu kèm mã mục. Chỉ đặt ở phần nội dung, không đặt ở phần chỉ dẫn."""
    return "\n\n".join(f"[{item.id}] {item.title}\n{item.text}" for item in passages)
