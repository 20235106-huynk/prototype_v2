"""Mở slide đã lưu, dựng slide từ dữ liệu trình duyệt gửi, và giữ cảnh khớp với bước."""

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from lecture_contract.design import ZONES
from pydantic import BaseModel, Field

from lecture_core.lessons import stale
from lecture_core.lessons.blocks import BadBlock, Blocks, Problem
from lecture_core.lessons.content import (
    TEACHER,
    Block,
    Id,
    Layout,
    Part,
    Say,
    Scene,
    Slide,
    Title,
)

# Kiểu trình duyệt gửi lên. Trường lạ bị bỏ qua, nên gửi trả nguyên slide vừa nhận cũng được và
# không đổi được phần máy chủ giữ.


class BlockInput(BaseModel):
    id: Id
    type: str
    v: int
    zone: str
    data: dict[str, Any]


class SceneInput(BaseModel):
    parts: list[Part] = Field(max_length=200)


class SlideInput(BaseModel):
    """Cả slide. Riêng `scene` bỏ trống thì cảnh cũ được giữ, gửi null thì cảnh bị xóa."""

    id: Id
    section_id: Id | None
    title: Title
    layout: Layout
    blocks: list[BlockInput]
    notes: str = Field(max_length=10_000)
    hidden_in_video: bool
    scene: SceneInput | None = None


class BadSlide(Exception):
    def __init__(self, problems: list[Problem]) -> None:
        super().__init__("slide sai")
        self.problems = problems


@dataclass(frozen=True)
class OpenSlide:
    slide: Slide
    # Mã các khối chỉ còn dùng được bản chữ.
    unreadable: frozenset[str] = frozenset()

    @property
    def scene_is_stale(self) -> bool:
        scene = self.slide.scene
        return scene is not None and scene.source != stale.of_visible(self.slide)


def open_slide(blocks: Blocks, stored: Mapping[str, Any]) -> OpenSlide:
    """Nâng khối lên bản mới mà không làm cảnh thành cũ."""
    old = Slide.model_validate(stored)
    opened = {block.id: blocks.open(block) for block in old.blocks}
    new = old.model_copy(update={"blocks": [opened[block.id] or block for block in old.blocks]})
    if old.scene:
        scene = fit_scene(old.scene, [step.id for step in new.steps()])
        if scene.source == stale.of_visible(old):
            scene = scene.model_copy(update={"source": stale.of_visible(new)})
        new = new.model_copy(update={"scene": scene})
    return OpenSlide(new, frozenset(key for key, block in opened.items() if block is None))


def fit_scene(scene: Scene, steps: list[str]) -> Scene:
    """Bước đã mất thì dồn lời về bước liền trước còn lại, rồi xếp theo thứ tự bước mới."""
    if scene.steps == steps:
        return scene
    position = {step: index for index, step in enumerate(steps)}

    def nearest(step: str | None) -> str | None:
        if step is None or step in position:
            return step
        earlier = scene.steps[: scene.steps.index(step)]
        return next((found for found in reversed(earlier) if found in position), None)

    moved = [part.model_copy(update={"step": nearest(part.step)}) for part in scene.parts]
    moved.sort(key=lambda part: -1 if part.step is None else position[part.step])
    review = scene.needs_review or moved != scene.parts
    return scene.model_copy(update={"parts": moved, "steps": steps, "needs_review": review})


@dataclass(frozen=True)
class Rules:
    """Thứ cần biết về bài để kiểm một slide."""

    max_blocks: int
    max_steps: int
    sections: frozenset[str]
    speakers: frozenset[str]


def build_slide(
    blocks: Blocks, rules: Rules, sent: SlideInput, old: OpenSlide | None, rev: int
) -> OpenSlide:
    """Slide mới từ dữ liệu trình duyệt gửi, `old` là bản đang lưu. Sai thì ném BadSlide."""
    before = old.slide if old else None
    problems: list[Problem] = []
    if len(sent.blocks) > rules.max_blocks:
        problems.append(_too_many(["blocks"], "too_many_blocks", rules.max_blocks))
    if (
        sent.section_id
        and sent.section_id not in rules.sections
        and not (before and before.section_id == sent.section_id)
    ):
        problems.append({"at": ["section_id"], "type": "unknown_section"})
    if len({block.id for block in sent.blocks}) != len(sent.blocks):
        problems.append({"at": ["blocks"], "type": "repeated_id"})

    built: list[Block] = []
    kept: set[str] = set()
    for index, block in enumerate(sent.blocks):
        if block.zone not in ZONES[sent.layout]:
            problems.append({"at": ["blocks", index, "zone"], "type": "unknown_zone"})
        if same := _kept_block(block, old):
            built.append(same)
            kept.add(same.id)
            continue
        try:
            built.append(blocks.make(block.id, block.type, block.v, block.zone, block.data))
        except BadBlock as error:
            problems += [{**item, "at": ["blocks", index, *item["at"]]} for item in error.problems]
    if problems:
        raise BadSlide(problems)

    slide = Slide(
        id=sent.id,
        rev=rev,
        section_id=sent.section_id,
        title=sent.title,
        layout=sent.layout,
        blocks=built,
        notes=sent.notes,
        scene=None,
        trust=before.trust if before else "manual",
        hidden_in_video=sent.hidden_in_video,
        previous=before.previous if before else None,
    )
    if len(slide.steps()) > rules.max_steps:
        raise BadSlide([_too_many(["blocks"], "too_many_steps", rules.max_steps)])
    scene = _build_scene(rules, sent, slide, before)
    return OpenSlide(slide.model_copy(update={"scene": scene}), frozenset(kept))


def _too_many(at: list[str | int], name: str, limit: int) -> Problem:
    return {"at": at, "type": name, "limit": limit}


def _kept_block(sent: BlockInput, old: OpenSlide | None) -> Block | None:
    """Khối chỉ còn bản chữ thì không kiểm được: giữ nguyên bản đã lưu, chỉ cho đổi vùng."""
    if old is None or sent.id not in old.unreadable:
        return None
    kept = next(block for block in old.slide.blocks if block.id == sent.id)
    return kept.model_copy(update={"zone": sent.zone}) if kept.type == sent.type else None


def _build_scene(
    rules: Rules, sent: SlideInput, slide: Slide, before: Slide | None
) -> Scene | None:
    steps = [step.id for step in slide.steps()]
    old = before.scene if before else None
    if "scene" not in sent.model_fields_set:
        return fit_scene(old, steps) if old else None
    if sent.scene is None:
        return None
    parts = sent.scene.parts
    # Cảnh có thể được viết trước khi máy chủ tính lại bước, nên bước vừa mất vẫn nhận.
    earlier = [step.id for step in before.steps()] if before else []
    known = earlier + [step for step in steps if step not in earlier]
    problems: list[Problem] = []
    if len({part.id for part in parts}) != len(parts):
        problems.append({"at": ["scene", "parts"], "type": "repeated_id"})
    for index, part in enumerate(parts):
        at = ["scene", "parts", index]
        if part.step is not None and part.step not in known:
            problems.append({"at": [*at, "step"], "type": "unknown_step"})
        if isinstance(part, Say) and any(
            piece.speaker not in rules.speakers | {TEACHER} for piece in part.pieces
        ):
            problems.append({"at": [*at, "pieces"], "type": "unknown_speaker"})
    if problems:
        raise BadSlide(problems)
    scene = Scene(
        parts=parts,
        steps=known,
        # Sửa một câu không có nghĩa là cả cảnh đã khớp với slide, nên giữ dấu cũ.
        source=old.source if old else stale.of_visible(slide),
        needs_review=old.needs_review if old else False,
    )
    return fit_scene(scene, steps)


def slide_files(stored: Mapping[str, Any]) -> Iterator[UUID]:
    """File mà một slide đã lưu đang dùng, kể cả ở khối của package đã gỡ và ở bản trước."""
    for block in stored["blocks"]:
        yield from map(UUID, block["files"])
    for part in (stored["scene"] or {}).get("parts", ()):
        if part["kind"] == "clip":
            yield UUID(part["file"])
    if stored.get("previous"):
        yield from slide_files(stored["previous"])


def deck_files(decks: Iterable[Mapping[str, Any] | None]) -> set[UUID]:
    return {
        file for deck in decks if deck for slide in deck["slides"] for file in slide_files(slide)
    }
