"""Dấu cũ (spec/core/04, mục 8): phần sau giữ dấu vết của phần trước lúc nó được làm."""

import hashlib
import json
from typing import Any

from lecture_core.lessons.content import Section, Slide
from lecture_core.lessons.models import Lesson


def fingerprint(value: Any) -> str:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()


def of_info(lesson: Lesson) -> str:
    """Thứ mà dàn ý dựa vào. Thẻ C1 và E6 thêm khoảng trang, học liệu."""
    return fingerprint(
        [
            str(lesson.material_id),
            lesson.title,
            lesson.package,
            lesson.lesson_type,
            lesson.options,
            lesson.grade,
            lesson.minutes,
        ]
    )


def of_outline(sections: list[Section]) -> str:
    """Thứ mà bộ slide dựa vào."""
    return fingerprint([section.model_dump(mode="json") for section in sections])


def of_visible(slide: Slide) -> str:
    """Thứ mà cảnh dựa vào: chữ nhìn thấy và số bước. Ghi chú, bố cục và cỡ chữ không tính."""
    return fingerprint([slide.title, [block.text for block in slide.blocks], len(slide.steps())])
