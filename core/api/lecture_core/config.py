"""Cấu hình của core, đọc từ biến môi trường `LECTURE_...`. Khai ở đây, không đọc chỗ khác."""

from decimal import Decimal
from pathlib import Path
from typing import Annotated, Any, Literal, Self

from lecture_contract import Price
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    ValidationError,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict

API_PREFIX = "/api/v1"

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

type Role = Literal["writer", "checker", "vision", "image", "ocr", "voice"]


class ModelConfig(BaseModel):
    """Model của một vai (spec/core/06, mục 2)."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    model: str
    # Để trống thì dùng LECTURE_AI_URL và LECTURE_AI_KEY. Đặt địa chỉ riêng thì phải có khóa riêng.
    url: str | None = None
    key: SecretStr | None = None
    # Nhà cung cấp ép được câu trả lời theo JSON Schema hay chỉ bảo đảm là JSON.
    json_schema: bool = False
    # Ở v1 có model viết mãi tới 130.000 token, nên luôn phải có trần.
    max_output_tokens: int = Field(default=40_000, ge=1)
    # Tính cho cả lần gọi.
    timeout_seconds: float = Field(default=240, gt=0)
    # USD cho một triệu token. Chỉ cần khi nhà cung cấp không trả giá trong `usage.cost`.
    input_price: Decimal | None = Field(default=None, ge=0)
    output_price: Decimal | None = Field(default=None, ge=0)
    # Gửi kèm nguyên vẹn trong mỗi lần gọi.
    options: dict[str, Any] = {}

    @model_validator(mode="after")
    def _own_key(self) -> Self:
        if self.url and not self.key:
            raise ValueError("có url riêng thì phải có key riêng, để không gửi khóa chung đi")
        return self


def _text_model(temperature: float) -> dict[str, Any]:
    # require_parameters: OpenRouter chỉ chọn máy chủ hiểu mọi tham số, kể cả phần ép mẫu.
    options = {
        "temperature": temperature,
        "reasoning_effort": "low",
        "provider": {"require_parameters": True},
    }
    return {
        "model": "deepseek/deepseek-v4.1-flash-1214",
        "json_schema": True,
        "options": options,
    }


# Lấy từ v1, dùng tạm. Thẻ F4 đo rồi mới chọn. `ocr` và `voice` chạy trên máy GPU, không ở đây.
MODELS: dict[str, dict[str, Any]] = {
    "writer": _text_model(0.4),
    "checker": _text_model(0),
    "vision": _text_model(0),
    "image": {"model": "black-forest-labs/flux.2-klein-4b"},
}
S3_FIELDS = ("s3_endpoint", "s3_bucket", "s3_access_key", "s3_secret_key")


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
    # Kho file chuẩn S3. Không đặt thì file nằm trên đĩa, chỉ dành cho máy lập trình.
    s3_endpoint: str | None = None
    s3_bucket: str | None = None
    s3_access_key: str | None = None
    s3_secret_key: SecretStr | None = None
    s3_region: str = "auto"
    local_files: Path = Path(".data/files")
    # Đủ cho một buổi dạy.
    file_url_seconds: int = Field(default=3 * 60 * 60, ge=60, le=7 * 24 * 60 * 60)
    # Dịch vụ AI theo chuẩn OpenAI. Không đặt khóa thì mọi vai dùng bản giả, không tốn tiền.
    ai_url: str = "https://openrouter.ai/api/v1"
    ai_key: SecretStr | None = Field(default=None, min_length=1)
    # Khóa tài khoản Vast.ai, nơi thuê máy GPU cho đọc chữ và giọng đọc.
    vast_key: SecretStr | None = Field(default=None, min_length=1)
    # USD cho một lần chạy. Một bài ở v1 hết khoảng 0,1.
    run_cost_limit: Decimal = Field(default=Decimal(1), gt=0)
    # Nhận JSON, chỉ cần ghi vai và trường muốn đổi, ví dụ {"writer": {"model": "..."}}.
    models: dict[Role, ModelConfig] = Field(default_factory=dict, validate_default=True)
    # Giới hạn của một bài (spec/core/04, mục 11).
    max_slides: int = Field(default=60, ge=1)
    max_blocks: int = Field(default=6, ge=1)
    max_steps: int = Field(default=20, ge=1)
    # Hai bảng dưới nhận JSON và chỉ cần ghi dòng muốn đổi, ví dụ {"slides": {"cost": 8}}.
    prices: dict[str, Price] = PRICES
    worker_slots: dict[Literal["compose", "read", "video"], Annotated[int, Field(ge=1)]] = Field(
        default=WORKER_SLOTS, validate_default=True
    )

    @field_validator("prices")
    @classmethod
    def _keep_other_prices(cls, value: dict[str, Price]) -> dict[str, Price]:
        return PRICES | value

    @field_validator("models", mode="before")
    @classmethod
    def _keep_other_models(cls, value: dict[str, Any]) -> dict[str, Any]:
        merged = dict(MODELS)
        for role, changes in value.items():
            # Sang nhà cung cấp khác thì tham số mặc định có thể không dùng được, nên bỏ hết.
            moved = not isinstance(changes, dict) or "url" in changes
            merged[role] = changes if moved else MODELS.get(role, {}) | changes
        return merged

    @field_validator("worker_slots", mode="before")
    @classmethod
    def _keep_other_slots(cls, value: dict[str, int]) -> dict[str, int]:
        return WORKER_SLOTS | value

    @model_validator(mode="after")
    def _real_values_in_prod(self) -> Self:
        if self.environment == "prod":
            needed = {"database_url", "web_origin", "web_packages_file", "ai_key", *S3_FIELDS}
            missing = needed - self.model_fields_set
            if missing:
                names = ", ".join(f"LECTURE_{name.upper()}" for name in sorted(missing))
                raise ValueError(f"chưa đặt {names}")
            if not self.web_origin.startswith("https://"):
                raise ValueError("LECTURE_WEB_ORIGIN phải bắt đầu bằng https://")
        return self

    @model_validator(mode="after")
    def _whole_s3(self) -> Self:
        empty = [name for name in S3_FIELDS if not getattr(self, name)]
        if 0 < len(empty) < len(S3_FIELDS):
            names = ", ".join(f"LECTURE_{name.upper()}" for name in empty)
            raise ValueError(f"kho S3 còn thiếu {names}")
        return self

    @property
    def fake_gpu(self) -> bool:
        """Đã dùng model thật thì đọc chữ và giọng đọc cũng phải thật, chưa bật máy là báo lỗi."""
        return self.ai_key is None and self.vast_key is None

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
