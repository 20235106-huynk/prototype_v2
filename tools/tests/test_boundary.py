"""Mỗi test dựng một repo nhỏ, cài một lỗi, rồi xem công cụ có bắt được không."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import boundary

UV_LOCK = '[[package]]\nname = "pydantic"\nversion = "{}"\n'
PNPM_LOCK = """importers:
  web: {{}}

packages:

  '@a/b@1.0.0':
    x: 1

  react@{}:
    x: 1

snapshots:

  react@9.9.9: {{}}
"""


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    files = {
        "core/api/uv.lock": UV_LOCK.format("2.0"),
        "deploy/uv.lock": UV_LOCK.format("2.0"),
        "core/pnpm-lock.yaml": PNPM_LOCK.format("19.0.0"),
        "deploy/pnpm-lock.yaml": PNPM_LOCK.format("19.0.0"),
        "core/api/lecture_core/app.py": "import json\nfrom fastapi import FastAPI\n",
        "core/web/app/page.tsx": 'import { x } from "../lib/x";\n',
        "packages/mau_thu/pyproject.toml": (
            '[project]\ndependencies = ["lecture-contract", "python-slugify>=8"]\n'
            '[dependency-groups]\ndev = ["pytest"]\n'
            '[tool.lecture.import-names]\nslugify = "python-slugify"\n'
        ),
        "packages/mau_thu/package.json": (
            '{"dependencies": {"@core/contract": "workspace:*", "@core/web": "workspace:*",'
            ' "clsx": "^2"}, "peerDependencies": {"react": "^19"}}'
        ),
        "packages/mau_thu/backend/pkg_mau_thu/__init__.py": (
            "import json\nimport slugify\nfrom lecture_contract import CONTRACT_VERSION\n"
            "from . import prompts\nfrom pkg_mau_thu.prompts import x\n"
        ),
        "packages/mau_thu/tests/test_x.py": "import pytest\nimport pkg_mau_thu\n",
        "packages/mau_thu/frontend/index.tsx": (
            'import clsx from "clsx";\nimport { jsx } from "react/jsx-runtime";\n'
            'import type { A } from "@core/contract";\nimport "./style.css";\n'
        ),
    }
    for name, text in files.items():
        write(tmp_path, name, text)
    return tmp_path


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, "utf-8")


def test_repo_dung_luat(repo: Path) -> None:
    assert boundary.check(repo) == []


@pytest.mark.parametrize(
    ("name", "text"),
    [
        # Core gọi package
        ("core/api/lecture_core/a.py", "import pkg_khac\n"),
        ("core/api/lecture_core/a.py", "def f():\n    from pkg_khac.b import c\n"),
        ("core/web/app/a.tsx", 'import x from "@pkg/khac";\n'),
        ("core/web/app/a.tsx", 'import {\n  a,\n  b,\n} from "../../../packages/khac/index";\n'),
        ("core/web/app/a.tsx", 'const x = await import("../../../deploy/x");\n'),
        # Core nhắc tới mã package
        ("core/api/lecture_core/a.py", 'X = "mau_thu"\n'),
        ("core/api/lecture_core/a.py", "MAU_THU_KEY = 1\n"),
        ("core/web/app/a.ts", "const mauThuCard = 1;\n"),
        ("core/web/app/a.css", ".mau-thu-card {}\n"),
        ("core/web/app/mau-thu.ts", "export {};\n"),
        # Package gọi ngoài hợp đồng
        ("packages/mau_thu/backend/pkg_mau_thu/a.py", "from lecture_core.app import create_app\n"),
        ("packages/mau_thu/backend/pkg_mau_thu/a.py", "import pkg_khac\n"),
        ("packages/mau_thu/backend/pkg_mau_thu/a.py", "import sqlalchemy\n"),
        ("packages/mau_thu/frontend/a.tsx", 'import x from "@core/web";\n'),
        ("packages/mau_thu/frontend/a.tsx", 'import x from "@pkg/khac";\n'),
        ("packages/mau_thu/frontend/a.tsx", 'import x from "../../khac/frontend/x";\n'),
        ("packages/mau_thu/frontend/a.tsx", 'import x from "lodash/get";\n'),
        # Package giả cũng theo luật của package
        ("core/testing/sample/backend/a.py", "import lecture_core\n"),
        # Lệch phiên bản
        ("deploy/uv.lock", UV_LOCK.format("2.1")),
        ("deploy/pnpm-lock.yaml", PNPM_LOCK.format("19.1.0")),
        ("deploy/pnpm-lock.yaml", ""),
    ],
)
def test_bat_duoc_loi(repo: Path, name: str, text: str) -> None:
    write(repo, name, text)
    assert len(boundary.check(repo)) == 1


def test_thieu_file_khoa(repo: Path) -> None:
    (repo / "deploy/uv.lock").unlink()
    assert boundary.check(repo) == ["thiếu file khóa: deploy/uv.lock"]


def test_ma_lay_ca_tu_spec_va_khong_bat_nham_chu_dai_hon(repo: Path) -> None:
    (repo / "spec/packages/van").mkdir(parents=True)
    write(repo, "core/a.py", '# "vang", "nâng cao", "vân"\n')
    assert boundary.check(repo) == []
    write(repo, "core/a.py", 'X = {"van": 1}\n')
    assert boundary.check(repo) == ["core/a.py:1: core nhắc tới package (van)"]


def test_deploy_co_them_thu_vien_rieng_thi_duoc(repo: Path) -> None:
    write(
        repo,
        "deploy/uv.lock",
        UV_LOCK.format("2.0") + '[[package]]\nname = "them"\nversion = "1"\n',
    )
    assert boundary.check(repo) == []


def test_danh_sach_package_do_buoc_build_sinh_ra_thi_bo_qua(repo: Path) -> None:
    text = 'import x from "../../../packages/mau_thu/frontend/index";\n'
    write(repo, "core/web/generated/packages.ts", text)
    assert boundary.check(repo) == []
