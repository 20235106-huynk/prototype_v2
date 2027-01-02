"""Lỗi mà code của package báo cho core."""


class TemporaryError(Exception):
    """Lỗi có thể tự hết, ví dụ mạng hay dịch vụ quá tải. Core thử lại lần chạy đúng một lần."""


class RunStopped(BaseException):
    """Lần chạy đã bị dừng hoặc giao cho worker khác. Code của package để lỗi này đi qua.

    Không phải `Exception`, để `except Exception` trong lúc làm việc không nuốt mất.
    """
