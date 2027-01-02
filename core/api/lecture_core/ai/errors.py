"""Lỗi của cổng gọi model. Lời lỗi không chứa nội dung bài."""

from lecture_contract import TemporaryError


class AiError(Exception):
    """Model không trả được kết quả dùng được."""


class Overloaded(AiError, TemporaryError):
    """Đã thử lại mà mạng hay dịch vụ vẫn hỏng. Lần chạy được thử lại sau."""


class CostLimit(AiError):
    """Lần chạy đã tiêu hết số tiền cho phép."""


class CallError(AiError):
    """Một lần gọi hỏng."""

    def __init__(
        self, outcome: str, *, temporary: bool = False, retry_after: float | None = None
    ) -> None:
        super().__init__(outcome)
        # Ghi vào `ai_calls.outcome`.
        self.outcome = outcome
        self.temporary = temporary
        # Số giây nhà cung cấp bảo đợi.
        self.retry_after = retry_after


class BadFormat(CallError):
    """Câu trả lời không theo mẫu. Giữ lại để gửi cho model sửa."""

    def __init__(self, answer: str, problems: str) -> None:
        super().__init__("bad_format")
        self.answer = answer
        self.problems = problems
