"""Cấu hình của core, đọc từ biến môi trường `LECTURE_...`. Khai ở đây, không đọc chỗ khác."""

from pathlib import Path
from typing import Annotated, Literal, Self

from lecture_contract import Price
from pydantic import Field, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Mức phí ở spec/core/01, mục 5. Số lượt miễn phí lấy từ v1.
PRICES = {
    "outline": Price(cost=1, free_per_day=15),
    "slides": Price(cost=10),
    "rewrite_slide": Price(cost=1),
    "image": Price(cost=2),
    "narration": Price(cost=1, free_per_day=10),
    "preview_voice": Price(cost=1, free_per_day=30),
}
WORKER_SLOTS = {"compose": 3, "read": 3, "video": 1}


class Settings(BaseSettings):
    # hide_input_in_errors: lỗi cấu hình không được kèm giá trị của khóa.
    model_config = SettingsConfigDict(env_prefix="LECTURE_", hide_input_in_errors=True)

    # "dev" dùng được giá trị mẫu bên dưới; "prod" phải đặt đủ.
    environment: Literal["dev", "prod"] = "dev"
    database_url: str = "postgresql+psycopg://lecture:lecture@localhost:5433/lecture"
    # Địa chỉ giáo viên gõ trên trình duyệt, không có dấu / ở cuối.
    web_origin: str = "http://localhost:3010"
    session_days: int = 30
    # File generated/packages.json của bản web đang chạy, để so với package cài ở máy chủ.
    web_packages_file: Path | None = None
    # Hai bảng dưới nhận JSON và chỉ cần ghi dòng muốn đổi, ví dụ {"slides": {"cost": 8}}.
    prices: dict[str, Price] = PRICES
    worker_slots: dict[Literal["compose", "read", "video"], Annotated[int, Field(ge=1)]] = Field(
        default=WORKER_SLOTS, validate_default=True
    )

    @field_validator("prices")
    @classmethod
    def _keep_other_prices(cls, value: dict[str, Price]) -> dict[str, Price]:
        return PRICES | value

    @field_validator("worker_slots", mode="before")
    @classmethod
    def _keep_other_slots(cls, value: dict[str, int]) -> dict[str, int]:
        return WORKER_SLOTS | value

    @model_validator(mode="after")
    def _real_values_in_prod(self) -> Self:
        if self.environment == "prod":
            missing = {"database_url", "web_origin", "web_packages_file"} - self.model_fields_set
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
