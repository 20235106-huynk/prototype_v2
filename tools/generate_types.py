"""Sinh kiểu TypeScript từ kiểu Pydantic của máy chủ (spec/core/04, mục 10).

Chạy bằng `make types`. Thêm --check thì chỉ so, lệch là lỗi.
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from lecture_core.app import create_app
from lecture_core.config import Settings
from lecture_core.packages.registry import load_packages
from pydantic.json_schema import models_json_schema

ROOT = Path(__file__).resolve().parent.parent
HEADER = "// File sinh ra bằng `make types`, không sửa tay.\n"


def package_folder(package_id: str) -> Path:
    for parent in (ROOT / "packages", ROOT / "core" / "testing"):
        if (parent / package_id).is_dir():
            return parent / package_id
    raise SystemExit(f"Không thấy thư mục của package {package_id}")


def documents() -> dict[Path, dict[str, Any]]:
    """Mỗi file cần sinh và tài liệu OpenAPI mô tả các kiểu trong đó."""
    packages = load_packages()
    if packages.off:
        raise SystemExit("Có package bị tắt, xem lý do ở trên")
    api = create_app(Settings(), packages=packages).openapi()
    found = {ROOT / "core/web/lib/api.gen.ts": api}
    for package_id, package in packages.on.items():
        if package.blocks:
            models = [(block.model, "serialization") for block in package.blocks]
            _, schema = models_json_schema(models, ref_template="#/components/schemas/{model}")
            found[package_folder(package_id) / "frontend/types.gen.ts"] = {
                "openapi": "3.1.0",
                "info": {"title": package_id, "version": "0"},
                "paths": {},
                "components": {"schemas": schema["$defs"]},
            }
    return found


def typescript(document: dict[str, Any], folder: Path) -> str:
    source, target = folder / "in.json", folder / "out.ts"
    source.write_text(json.dumps(document, ensure_ascii=False, sort_keys=True), "utf-8")
    options = ["--root-types", "--root-types-no-schema-prefix", "--default-non-nullable=false"]
    subprocess.run(
        ["pnpm", "exec", "openapi-typescript", str(source), "-o", str(target), *options],
        cwd=ROOT / "core",
        check=True,
        stdout=subprocess.DEVNULL,
    )
    return HEADER + target.read_text("utf-8")


def main() -> None:
    check = "--check" in sys.argv[1:]
    stale = []
    with tempfile.TemporaryDirectory() as folder:
        for path, document in documents().items():
            text = typescript(document, Path(folder))
            if path.exists() and path.read_text("utf-8") == text:
                continue
            stale.append(str(path.relative_to(ROOT)))
            if not check:
                path.write_text(text, "utf-8")
    if check and stale:
        raise SystemExit(f"Kiểu sinh ra đã cũ: {', '.join(stale)}. Chạy make types.")
    print(f"Đã sinh: {', '.join(stale)}" if stale else "Kiểu sinh ra khớp với máy chủ")


if __name__ == "__main__":
    main()
