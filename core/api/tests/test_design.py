"""Dữ liệu vẽ slide dùng chung cho máy chủ và web (spec/core/04, mục 10; 07, mục 6)."""

from itertools import combinations, product
from typing import Any, get_args

import pytest
from lecture_contract.design import SLIDE, ZONES
from lecture_core.lessons.blocks import BadBlock, Blocks
from lecture_core.lessons.content import Layout
from lecture_core.lessons.core_blocks import CORE_BLOCKS

type Frame = dict[str, Any]


def luminance(color: str) -> float:
    parts = [int(color[start : start + 2], 16) / 255 for start in (1, 3, 5)]
    red, green, blue = (
        part / 12.92 if part <= 0.04045 else ((part + 0.055) / 1.055) ** 2.4 for part in parts
    )
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def test_moi_mau_chu_doc_duoc_tren_moi_nen() -> None:
    for (ink, text), (fill, back) in product(SLIDE["colors"].items(), SLIDE["fills"].items()):
        dark, light = sorted((luminance(text), luminance(back)))
        assert (light + 0.05) / (dark + 0.05) >= 4.5, (ink, fill)


def test_co_chu_khong_duoi_muc_nho_nhat() -> None:
    assert SLIDE["min_text"] == 28
    assert min(SLIDE["text"].values()) >= SLIDE["min_text"]


def test_bo_cuc_khop_voi_kieu_va_khong_chong_nhau() -> None:
    assert set(ZONES) == set(get_args(Layout))
    for name, layout in SLIDE["layouts"].items():
        frames = [layout["title"], *layout["zones"].values()]
        for box in frames:
            assert box["x"] >= 0 and box["x"] + box["w"] <= SLIDE["width"], name
            assert box["y"] >= 0 and box["y"] + box["h"] <= SLIDE["height"], name
        assert not any(overlap(one, two) for one, two in combinations(frames, 2)), name


def overlap(one: Frame, two: Frame) -> bool:
    return bool(
        one["x"] < two["x"] + two["w"]
        and two["x"] < one["x"] + one["w"]
        and one["y"] < two["y"] + two["h"]
        and two["y"] < one["y"] + one["h"]
    )


def lines(*names: str) -> list[dict[str, Any]]:
    return [{"id": name, "text": [{"text": "Ý "}, {"text": name, "bold": True}]} for name in names]


def test_khoi_chu_va_danh_sach() -> None:
    blocks = Blocks(CORE_BLOCKS)
    text = blocks.make("b1", "text", 1, "main", {"lines": lines("a", "b")})
    assert (text.text, text.steps) == ("Ý a\nÝ b", [])
    whole = blocks.make("b1", "list", 1, "main", {"lines": lines("a", "b")})
    assert whole.steps == []
    slow = {"lines": lines("a", "b"), "one_by_one": True}
    assert [step.id for step in blocks.make("b1", "list", 1, "main", slow).steps] == ["a", "b"]


@pytest.mark.parametrize("names", [[], ["a", "a"], ["có dấu"], [f"l{n}" for n in range(13)]])
def test_danh_sach_sai(names: list[str]) -> None:
    with pytest.raises(BadBlock):
        Blocks(CORE_BLOCKS).make("b1", "list", 1, "main", {"lines": lines(*names)})


def test_mau_cua_moi_khoi_dung_duoc() -> None:
    blocks = Blocks(CORE_BLOCKS)
    for block in CORE_BLOCKS:
        made = blocks.make("b1", block.name, 1, "main", block.example.model_dump(mode="json"))
        assert made.text
