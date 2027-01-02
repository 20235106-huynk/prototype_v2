from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter
from pydantic import BaseModel, Field, StringConstraints

from lecture_core.accounts.routes import CurrentUser
from lecture_core.db import Db
from lecture_core.errors import ApiError
from lecture_core.materials.models import Material
from lecture_core.materials.sections import Passage, split_sections

router = APIRouter(tags=["materials"])

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class PastedText(BaseModel):
    name: Name
    text: str = Field(max_length=200_000)


class MaterialView(BaseModel):
    id: UUID
    name: str
    sections: list[Passage]

    @classmethod
    def of(cls, material: Material) -> "MaterialView":
        sections = [Passage.model_validate(section) for section in material.sections]
        return cls(id=material.id, name=material.name, sections=sections)


@router.post("/materials/text", status_code=201)
async def add_text(body: PastedText, db: Db, user: CurrentUser) -> MaterialView:
    """Chữ dán vào, hoặc chữ của file TXT, MD."""
    sections = split_sections(body.text)
    if not sections:
        message = "Tài liệu chưa có nội dung. Bạn dán chữ hoặc chọn file khác."
        details = {"fields": [{"at": ["body", "text"], "type": "empty_text"}]}
        raise ApiError(422, "invalid_input", message, details)
    material = Material(
        id=uuid4(),
        user_id=user.id,
        name=body.name,
        sections=[section.model_dump() for section in sections],
    )
    db.add(material)
    await db.commit()
    return MaterialView.of(material)
