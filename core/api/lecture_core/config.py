"""Cấu hình của core, đọc từ biến môi trường `LECTURE_...`. Khai ở đây, không đọc chỗ khác."""

from typing import Literal, Self

from pydantic import ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # hide_input_in_errors: lỗi cấu hình không được kèm giá trị của khóa.
    model_config = SettingsConfigDict(env_prefix="LECTURE_", hide_input_in_errors=True)

    # "dev" dùng được giá trị mẫu bên dưới; "prod" phải đặt đủ.
    environment: Literal["dev", "prod"] = "dev"
    database_url: str = "postgresql+psycopg://lecture:lecture@localhost:5433/lecture"
    # Địa chỉ giáo viên gõ trên trình duyệt, không có dấu / ở cuối.
    web_origin: str = "http://localhost:3010"
    session_days: int = 30

    @model_validator(mode="after")
    def _real_values_in_prod(self) -> Self:
        if self.environment == "prod":
            missing = {"database_url", "web_origin"} - self.model_fields_set
            if missing:
                names = ", ".join(f"LECTURE_{name.upper()}" for name in sorted(missing))
                raise ValueError(f"chưa đặt {names}")
            if not self.web_origin.startswith("https://"):
                raise ValueError("LECTURE_WEB_ORIGIN phải bắt đầu bằng https://")
        return self

    @property
    def secure_cookie(self) -> bool:
        return self.web_origin.startswith("https://")


def load_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as error:
        reasons = "; ".join(
            f"{'.'.join(str(part) for part in item['loc'])} {item['msg']}".strip()
            for item in error.errors(include_input=False, include_url=False)
        )
        raise SystemExit(f"Cấu hình chưa đúng: {reasons}") from None
