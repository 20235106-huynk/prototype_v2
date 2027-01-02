from fastapi import APIRouter, Request
from lecture_contract import Data, Languages, LessonType, Option, Package

from lecture_core.accounts.routes import CurrentUser
from lecture_core.packages.registry import Packages

router = APIRouter(tags=["packages"])


class PackageView(Data):
    id: str
    name: str
    version: str
    lesson_types: list[LessonType]
    options: list[Option]
    # Khối của core và khối riêng dùng được trong bài của môn này.
    blocks: list[str]
    languages: Languages

    @classmethod
    def of(cls, package: Package) -> "PackageView":
        manifest = package.manifest
        return cls(
            id=manifest.id,
            name=manifest.name,
            version=manifest.version,
            lesson_types=manifest.lesson_types,
            options=manifest.options,
            blocks=[*manifest.core_blocks, *(block.name for block in package.blocks)],
            languages=manifest.languages,
        )


@router.get("/packages")
async def list_packages(request: Request, _: CurrentUser) -> list[PackageView]:
    """Chỉ package đang chạy. Package bị tắt và lý do thì xem bằng `lecture-core packages`."""
    packages: Packages = request.app.state.packages
    return [PackageView.of(package) for package in packages.on.values()]
