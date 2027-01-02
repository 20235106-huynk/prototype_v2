import io

import pytest
from lecture_core import cli

pytestmark = pytest.mark.usefixtures("clean_db")


def run(monkeypatch: pytest.MonkeyPatch, password: str, *args: str) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO(password + "\n"))
    cli.main([*args, "--password-stdin"])


def test_tao_tai_khoan(monkeypatch: pytest.MonkeyPatch) -> None:
    create = ("create-user", "a@example.com", "--name", "A")
    run(monkeypatch, "mat-khau-dung", *create)
    with pytest.raises(SystemExit, match="đã có tài khoản"):
        run(monkeypatch, "mat-khau-dung", *create)
    with pytest.raises(SystemExit, match="phải dài"):
        run(monkeypatch, "ngan", *create)
    with pytest.raises(SystemExit, match="Email"):
        run(monkeypatch, "mat-khau-dung", "create-user", "khong-phai-email", "--name", "A")
    run(monkeypatch, "mat-khau-khac", "set-password", "A@example.com")
    cli.main(["lock-user", "a@example.com"])
    with pytest.raises(SystemExit, match="Không có tài khoản"):
        cli.main(["unlock-user", "b@example.com"])


def test_cap_credit(monkeypatch: pytest.MonkeyPatch) -> None:
    run(monkeypatch, "mat-khau-dung", "create-user", "a@example.com", "--name", "A")
    cli.main(["grant-credits", "a@example.com", "20", "--reason", "Dùng thử"])
    with pytest.raises(SystemExit, match="bạn còn 20"):
        cli.main(["grant-credits", "a@example.com", "-30", "--reason", "Nhầm"])
