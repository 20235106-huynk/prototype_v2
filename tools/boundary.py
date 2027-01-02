"""Giữ ranh giới giữa core và package (spec/core/02, mục 6 và 10).

Chạy ở gốc repo: python tools/boundary.py
Chỉ dùng thư viện chuẩn để chạy được ngay, không cần cài gì.
"""

import ast
import re
import sys
import tomllib
from collections import defaultdict
from collections.abc import Iterator
from json import loads
from pathlib import Path

SKIP_DIRS = {"node_modules", ".venv", ".next", "__pycache__", "build", "dist"}
SKIP_DIRS |= {".mypy_cache", ".pytest_cache", ".ruff_cache"}
LOCK_FILES = {"uv.lock", "pnpm-lock.yaml"}
WEB_SUFFIXES = {".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs", ".css"}

# `from "x"`, `import "x"`, `import("x")`, `require("x")`, và `@import "x"` trong CSS.
WEB_IMPORT = re.compile(
    r"""\b(?:from|import|require)\s*(?:\(\s*)?(?:url\(\s*)?["'`]([^"'`\n]+)["'`]"""
)
CAMEL_HUMP = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def files_in(folder: Path) -> Iterator[Path]:
    for path in sorted(folder.rglob("*")):
        if (
            path.is_file()
            and not SKIP_DIRS.intersection(path.relative_to(folder).parts)
            # Bước build web sinh ra, không nằm trong Git. Đây là chỗ duy nhất nối hai bên.
            and path.parent.parts[-3:] != ("core", "web", "generated")
        ):
            yield path


def python_imports(path: Path) -> Iterator[tuple[int, str]]:
    """Tên module được import. Import tương đối giữ nguyên các dấu chấm ở đầu."""
    for node in ast.walk(ast.parse(path.read_text("utf-8"), str(path))):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name
        elif isinstance(node, ast.ImportFrom):
            yield node.lineno, "." * node.level + (node.module or "")


def web_imports(path: Path) -> Iterator[tuple[int, str]]:
    text = path.read_text("utf-8")
    for match in WEB_IMPORT.finditer(text):
        yield text.count("\n", 0, match.start()) + 1, match[1]


def web_package(name: str) -> str:
    """`@a/b/c` thành `@a/b`, `a/b` thành `a`."""
    return "/".join(name.split("/")[: 2 if name.startswith("@") else 1])


def escapes(path: Path, name: str, folder: Path) -> bool:
    return not (path.parent / name).resolve().is_relative_to(folder.resolve())


def dist_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def check_core_imports(root: Path) -> Iterator[str]:
    """Core không import package."""
    core = root / "core"
    for path in files_in(core):
        if is_fake_package(path, core):
            continue
        where = path.relative_to(root)
        if path.suffix == ".py":
            for line, name in python_imports(path):
                if name.startswith("pkg_"):
                    yield f"{where}:{line}: core không được import package ({name})"
        elif path.suffix in WEB_SUFFIXES:
            for line, name in web_imports(path):
                if name.startswith("@pkg/") or (name.startswith(".") and escapes(path, name, core)):
                    yield f"{where}:{line}: core không được import ra ngoài core ({name})"


def is_fake_package(path: Path, core: Path) -> bool:
    parts = path.relative_to(core).parts
    return parts[0] == "testing" and len(parts) > 2


def check_package_imports(root: Path, package: Path) -> Iterator[str]:
    """Package chỉ import hợp đồng, chính nó và thư viện nó khai báo."""
    own_module = f"pkg_{package.name}"
    python_allowed = {own_module, "lecture_contract"}
    renamed: dict[str, str] = {}
    declared: set[str] = set()
    if (pyproject := package / "pyproject.toml").exists():
        data = tomllib.loads(pyproject.read_text("utf-8"))
        project = data.get("project", {})
        groups = [project.get("dependencies", []), *data.get("dependency-groups", {}).values()]
        groups += project.get("optional-dependencies", {}).values()
        for requirement in (r for group in groups for r in group if isinstance(r, str)):
            if match := re.match(r"[\w.-]+", requirement):
                declared.add(dist_name(match[0]))
        renamed = data.get("tool", {}).get("lecture", {}).get("import-names", {})

    web_allowed = {f"@pkg/{package.name}", "@core/contract"}
    if (manifest := package / "package.json").exists():
        data = loads(manifest.read_text("utf-8"))
        for key in ("dependencies", "peerDependencies", "devDependencies"):
            web_allowed |= set(data.get(key, {}))
    # Khai báo phần khác của core hay package khác cũng không làm việc import đó hợp lệ.
    web_allowed = {
        name
        for name in web_allowed
        if not name.startswith(("@core/", "@pkg/"))
        or name in {f"@pkg/{package.name}", "@core/contract"}
    }

    for path in files_in(package):
        where = path.relative_to(root)
        if path.suffix == ".py":
            # Module và thư mục đứng cạnh nhau trong tests/ được gọi thẳng tên.
            siblings = {p.stem for p in path.parent.iterdir()}
            for line, name in python_imports(path):
                top = name.split(".")[0]
                if name.startswith(".") or top in python_allowed or top in sys.stdlib_module_names:
                    continue
                if top.startswith(("pkg_", "lecture_")):
                    yield f"{where}:{line}: package chỉ được gọi core qua hợp đồng ({name})"
                elif dist_name(renamed.get(top, top)) not in declared and top not in siblings:
                    yield f"{where}:{line}: thư viện chưa khai báo trong pyproject.toml ({name})"
        elif path.suffix in WEB_SUFFIXES:
            for line, name in web_imports(path):
                if name.startswith("."):
                    if escapes(path, name, package):
                        yield f"{where}:{line}: import ra ngoài thư mục của package ({name})"
                elif not name.startswith("node:") and web_package(name) not in web_allowed:
                    yield f"{where}:{line}: không phải hợp đồng hay thư viện đã khai ({name})"


def package_ids(root: Path) -> set[str]:
    """Mã của package đã có code, và của package mới có spec."""
    found: set[str] = set()
    for folder in (root / "packages", root / "spec" / "packages"):
        if folder.exists():
            found |= {p.name for p in folder.iterdir() if p.is_dir()}
    return found


def mentions(text: str, package_id: str) -> bool:
    """Có mã package đứng riêng một từ không, tính cả camelCase, gạch nối và viết hoa."""
    plain = CAMEL_HUMP.sub("_", text).lower().replace("-", "_")
    return bool(re.search(rf"(?<![^\W\d_]){re.escape(package_id)}(?![^\W\d_])", plain))


def check_package_names(root: Path) -> Iterator[str]:
    """Mã của một môn không xuất hiện trong core, kể cả trong tên file."""
    ids = sorted(package_ids(root))
    for path in files_in(root / "core"):
        where = path.relative_to(root)
        for package_id in ids:
            if mentions(str(where), package_id):
                yield f"{where}: tên file chứa mã package ({package_id})"
        if path.name in LOCK_FILES:
            continue
        try:
            lines = path.read_text("utf-8").splitlines()
        except UnicodeDecodeError:
            continue  # phông chữ, hình
        for number, line in enumerate(lines, 1):
            for package_id in ids:
                if mentions(line, package_id):
                    yield f"{where}:{number}: core nhắc tới package ({package_id})"


def uv_versions(path: Path) -> dict[str, set[str]]:
    versions: dict[str, set[str]] = defaultdict(set)
    for item in tomllib.loads(path.read_text("utf-8")).get("package", []):
        versions[item["name"]].add(item.get("version", ""))
    return versions


def pnpm_versions(path: Path) -> dict[str, set[str]]:
    versions: dict[str, set[str]] = defaultdict(set)
    inside = False
    for line in path.read_text("utf-8").splitlines():
        if line and not line.startswith(" "):
            inside = line == "packages:"
        elif inside and (match := re.match(r"  '?(@?[^@'\s]+)@([^':]+)'?:", line)):
            versions[match[1]].add(match[2])
    return versions


def check_locks(root: Path) -> Iterator[str]:
    """Thư viện của core phải cùng phiên bản ở file khóa của core và của bản triển khai."""
    for core_file, deploy_file, read in (
        ("core/api/uv.lock", "deploy/uv.lock", uv_versions),
        ("core/pnpm-lock.yaml", "deploy/pnpm-lock.yaml", pnpm_versions),
    ):
        missing = [name for name in (core_file, deploy_file) if not (root / name).exists()]
        if missing:
            yield f"thiếu file khóa: {', '.join(missing)}"
            continue
        core, deploy = read(root / core_file), read(root / deploy_file)
        if not core or not deploy:
            yield f"không đọc được thư viện nào từ {core_file} hoặc {deploy_file}"
        # Công cụ chỉ dùng lúc phát triển core không có trong bản triển khai.
        for name in sorted(core.keys() & deploy.keys()):
            if not core[name] <= deploy[name]:
                yield (
                    f"{deploy_file}: {name} là {', '.join(sorted(deploy[name]))}, "
                    f"core dùng {', '.join(sorted(core[name]))}; chạy python tools/lock.py"
                )


def check(root: Path) -> list[str]:
    errors = [*check_core_imports(root), *check_package_names(root), *check_locks(root)]
    for parent in (root / "packages", root / "core" / "testing"):
        if parent.exists():
            for package in sorted(p for p in parent.iterdir() if p.is_dir()):
                errors += check_package_imports(root, package)
    return errors


if __name__ == "__main__":
    problems = check(Path(__file__).resolve().parent.parent)
    for problem in problems:
        print(problem)
    print(f"Ranh giới: {len(problems)} lỗi" if problems else "Ranh giới: đạt")
    sys.exit(bool(problems))
