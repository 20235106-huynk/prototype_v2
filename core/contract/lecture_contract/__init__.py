"""Hợp đồng: phần công khai duy nhất của core mà package được gọi."""

from lecture_contract.errors import RunStopped, TemporaryError

# Package viết theo phiên bản khác thì bị tắt (spec/core/03, mục 3).
CONTRACT_VERSION = 1

__all__ = ["CONTRACT_VERSION", "RunStopped", "TemporaryError"]
