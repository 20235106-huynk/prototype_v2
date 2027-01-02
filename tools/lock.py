"""Khóa thư viện của core, rồi khóa bản triển khai theo đúng phiên bản của core.

Chạy ở gốc repo sau khi đổi thư viện: python tools/lock.py
Nâng mọi thư viện của core lên bản mới nhất: python tools/lock.py --upgrade
"""

import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from boundary import check_locks

ROOT = Path(__file__).resolve().parent.parent
CORE, DEPLOY = ROOT / "core", ROOT / "deploy"


def run(folder: Path, *command: str) -> str:
    result = subprocess.run(command, cwd=folder, check=True, stdout=subprocess.PIPE, text=True)
    return result.stdout


def core_pins() -> list[str]:
    """Các dòng `tên==phiên bản`, kèm điều kiện hệ điều hành nếu có."""
    exported = run(
        CORE / "api",
        "uv",
        "export",
        "-q",
        "--frozen",
        "--no-hashes",
        "--no-header",
        "--no-annotate",
    )
    return [line for line in exported.splitlines() if re.match(r"[\w.-]+(\[.*\])?==", line)]


def write_constraints(pins: list[str]) -> None:
    path = DEPLOY / "pyproject.toml"
    rows = "".join(f"  {pin!r},\n" for pin in pins)
    text, count = re.subn(
        r"^constraint-dependencies = \[(?:\]|\n.*?^\])$",
        lambda _: f"constraint-dependencies = [\n{rows}]",
        path.read_text("utf-8"),
        flags=re.M | re.S,
    )
    if count != 1:
        sys.exit("Không thấy dòng constraint-dependencies trong deploy/pyproject.toml")
    path.write_text(text, "utf-8")


def lock_python(upgrade: bool) -> None:
    run(CORE / "api", "uv", "lock", *(["--upgrade"] if upgrade else []))
    write_constraints(core_pins())
    run(DEPLOY, "uv", "lock")


def lock_web(upgrade: bool) -> None:
    if upgrade:
        run(CORE, "pnpm", "update", "-r", "--lockfile-only")
    run(CORE, "pnpm", "install", "--lockfile-only")
    run(DEPLOY, "pnpm", "install", "--lockfile-only")
    if any("pnpm" in problem for problem in check_locks(ROOT)):
        # pnpm ưu tiên phiên bản đã có trong file khóa, nên khóa lại từ bản của core.
        shutil.copy(CORE / "pnpm-lock.yaml", DEPLOY / "pnpm-lock.yaml")
        run(DEPLOY, "pnpm", "install", "--lockfile-only")


def main() -> None:
    upgrade = "--upgrade" in sys.argv[1:]
    # Hai phía không dính nhau nên khóa cùng lúc.
    with ThreadPoolExecutor() as pool:
        for job in [pool.submit(lock_python, upgrade), pool.submit(lock_web, upgrade)]:
            job.result()
    problems = list(check_locks(ROOT))
    print("\n".join(problems) or "Hai bộ file khóa khớp nhau")
    sys.exit(bool(problems))


if __name__ == "__main__":
    main()
