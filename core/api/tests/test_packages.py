"""Package hỏng theo kiểu nào cũng chỉ tắt chính nó (spec/core/02, mục 8)."""

import json
import sys
from dataclasses import replace
from importlib.metadata import EntryPoint, entry_points
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx2
import pytest
from lecture_contract import LessonType, Manifest, Package
from lecture_core import cli
from lecture_core.app import create_app
from lecture_core.config import Settings
from lecture_core.packages.registry import GROUP, load_packages
from pydantic import ValidationError

from tests.conftest import PASSWORD, NewUser


@pytest.fixture(scope="module")
def sample() -> Package:
    return load_packages().on["sample"]


@pytest.fixture
def entry(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Giả một package đã cài, trỏ tới đối tượng bất kỳ."""

    def make(name: str, value: object) -> EntryPoint:
        module = ModuleType(f"fake_{name}")
        module.PACKAGE = value  # type: ignore[attr-defined]
        monkeypatch.setitem(sys.modules, module.__name__, module)
        return EntryPoint(name, f"{module.__name__}:PACKAGE", GROUP)

    return make


def changed(package: Package, **fields: Any) -> Package:
    return replace(package, manifest=package.manifest.model_copy(update=fields))


def test_package_gia_dung_duoc(sample: Package) -> None:
    for block in sample.blocks:
        data = json.loads(block.example.model_dump_json())
        assert block.text(block.model.model_validate(data))


def test_mot_package_hong_khong_keo_theo_cai_khac(
    entry: Any, sample: Package, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "fake_exit.py").write_text("import sys\nsys.exit(1)\n")
    (tmp_path / "fake_syntax.py").write_text("def\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    required = [item.model_copy(update={"required": True}) for item in sample.manifest.settings]
    found = load_packages(
        [
            *entry_points(group=GROUP),
            EntryPoint("missing", "fake_khong_co:PACKAGE", GROUP),
            EntryPoint("exits", "fake_exit:PACKAGE", GROUP),
            EntryPoint("syntax", "fake_syntax:PACKAGE", GROUP),
            entry("thing", "không phải package"),
            entry("old", changed(sample, id="old", contract_version=0)),
            entry("other_name", sample),
            entry("prefix", changed(sample, id="prefix")),
            entry("twice", replace(changed(sample), blocks=[*sample.blocks, *sample.blocks])),
            entry("keyless", replace(changed(sample, id="keyless", settings=required), blocks=())),
            entry("keyed", replace(changed(sample, id="keyed", settings=required), blocks=())),
        ],
        environment={"KEYED_API_KEY": "bi-mat", "KEYLESS_API_KEY": ""},
    )
    assert set(found.on) == {"sample", "keyed"}
    reasons = {
        "missing": "ModuleNotFoundError",
        "exits": "SystemExit",
        "syntax": "SyntaxError",
        "thing": "không trỏ tới một Package",
        "old": "hợp đồng phiên bản 0, core đang dùng 1",
        "other_name": "mã trong bản khai là sample",
        "prefix": "sample.card",
        "twice": "mã trong bản khai là sample",
        "keyless": "chưa đặt KEYLESS_API_KEY",
    }
    assert set(found.off) == set(reasons)
    for name, reason in reasons.items():
        assert reason in found.off[name]


def test_trung_ma_thi_tat_ca_hai(entry: Any, sample: Package) -> None:
    same = entry("sample", sample)
    found = load_packages([same, same, same])
    assert (dict(found.on), dict(found.off)) == ({}, {"sample": "có hai package cùng mã"})


def test_hai_khoi_trung_ten(entry: Any, sample: Package) -> None:
    double = replace(sample, blocks=[*sample.blocks, *sample.blocks])
    assert load_packages([entry("sample", double)]).off == {"sample": "có hai khối trùng tên"}


@pytest.mark.parametrize(
    ("web", "reason"),
    [
        ({}, "web được build không có package này"),
        ({"sample": "9.9.9"}, "web có bản 9.9.9"),
    ],
)
def test_web_va_may_chu_lech_nhau(web: dict[str, str], reason: str) -> None:
    found = load_packages(web=web)
    assert not found.on
    assert reason in found.off["sample"]


def test_web_khop_hoac_thua(sample: Package) -> None:
    web = {"sample": sample.manifest.version, "extra": "1.0.0"}
    found = load_packages(web=web)
    assert list(found.on) == ["sample"]
    assert found.off == {"extra": "web có package này nhưng máy chủ không cài"}


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"id": "Hoa-Hoc"}, "pattern"),
        ({"version": "1"}, "pattern"),
        ({"lesson_types": []}, "at least 1"),
        ({"core_blocks": ["text", "text"]}, "trùng mã: text"),
        ({"la": 1}, "Extra inputs"),
        ({"options": [{"kind": "toggle", "id": "a", "label": "A"}]}, "default"),
        (
            {
                "options": [
                    {
                        "kind": "number",
                        "id": "a",
                        "label": "A",
                        "minimum": 1,
                        "maximum": 2,
                        "default": 3,
                    }
                ]
            },
            "ngoài khoảng",
        ),
    ],
)
def test_ban_khai_sai(sample: Package, change: dict[str, Any], message: str) -> None:
    good = sample.manifest.model_dump()
    assert Manifest.model_validate(good) == sample.manifest
    with pytest.raises(ValidationError, match=message):
        Manifest.model_validate(good | change)


def test_thoi_gian_phai_du_mot_tiet(sample: Package) -> None:
    lesson = sample.manifest.lesson_types[0].model_dump()
    lesson["activities"][0]["share"] += 5
    with pytest.raises(ValidationError, match="105%"):
        LessonType.model_validate(lesson)


@pytest.mark.anyio
async def test_get_packages(client: httpx2.AsyncClient, new_user: NewUser) -> None:
    assert (await client.get("packages")).status_code == 401
    user = await new_user()
    await client.post("auth/login", json={"email": user.email, "password": PASSWORD})
    [package] = (await client.get("packages")).json()
    assert (package["id"], package["name"]) == ("sample", "Môn mẫu")
    assert package["blocks"] == ["text", "list", "sample.card"]
    assert [option["kind"] for option in package["options"]] == ["choice", "toggle", "number"]
    assert "settings" not in package


@pytest.mark.anyio
async def test_package_bi_tat_thi_core_van_chay(clean_db: Settings, tmp_path: Path) -> None:
    listed = tmp_path / "packages.json"
    listed.write_text("{}")
    app = create_app(clean_db.model_copy(update={"web_packages_file": listed}))
    async with httpx2.AsyncClient(transport=httpx2.ASGITransport(app), base_url="http://x") as web:
        assert (await web.get("/api/v1/health")).status_code == 200
    assert set(app.state.packages.off) == {"sample"}


def test_lenh_xem_package(capsys: pytest.CaptureFixture[str]) -> None:
    cli.main(["packages"])
    assert capsys.readouterr().out == "sample 0.1.0: đang chạy\n"
