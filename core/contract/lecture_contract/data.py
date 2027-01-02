"""Lớp gốc cho dữ liệu đi giữa máy chủ và web."""

from pydantic import BaseModel, ConfigDict


class Data(BaseModel):
    model_config = ConfigDict(
        # Gõ sai tên trường thì báo lỗi, không lặng lẽ bỏ qua.
        extra="forbid",
        frozen=True,
        # Máy chủ luôn trả đủ trường, nên kiểu TypeScript sinh ra không có trường nào là tùy chọn.
        json_schema_serialization_defaults_required=True,
    )
