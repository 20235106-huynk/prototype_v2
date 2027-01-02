"""Mẫu gửi cho model, và cách đọc câu trả lời."""

import json
import re
from typing import Any

from pydantic import BaseModel, ValidationError

from lecture_core.ai.client import is_temporary
from lecture_core.ai.errors import BadFormat, CallError

# Gửi lại hết lỗi thì dài mà không giúp thêm.
MAX_PROBLEMS = 20


def strict_schema(schema: Any) -> Any:
    """Chỉnh JSON Schema của Pydantic cho hợp chế độ ép mẫu.

    Chế độ này bắt mọi trường đều phải có mặt và không nhận giá trị mặc định. Pydantic vẫn kiểm
    lại đầy đủ khi nhận câu trả lời.
    """
    if isinstance(schema, list):
        return [strict_schema(item) for item in schema]
    if not isinstance(schema, dict):
        return schema
    if "$ref" in schema:
        return {"$ref": schema["$ref"]}
    result: dict[str, Any] = {}
    for key, value in schema.items():
        if key in ("properties", "$defs"):
            # Ở đây khóa là tên do ta đặt, có thể trùng với từ khóa như "default".
            result[key] = {name: strict_schema(item) for name, item in value.items()}
        elif key in ("default", "discriminator"):
            continue
        elif key in ("enum", "const"):
            result[key] = value
        else:
            result["anyOf" if key == "oneOf" else key] = strict_schema(value)
    if "properties" in result:
        result["required"] = list(result["properties"])
        result["additionalProperties"] = False
    return result


def has_open_object(schema: Any) -> bool:
    """Có chỗ nhận khóa tùy ý. Chế độ ép mẫu không diễn tả được chỗ đó."""
    if isinstance(schema, list):
        return any(has_open_object(item) for item in schema)
    if not isinstance(schema, dict):
        return False
    if schema.get("additionalProperties") or (
        schema.get("type") == "object" and "properties" not in schema
    ):
        return True
    return any(has_open_object(item) for item in schema.values())


def response_format(answer: type[BaseModel], use_schema: bool) -> dict[str, Any]:
    schema = answer.model_json_schema()
    if not use_schema or has_open_object(schema):
        return {"type": "json_object"}
    shape = {"name": answer.__name__, "strict": True, "schema": strict_schema(schema)}
    return {"type": "json_schema", "json_schema": shape}


def describe_schema(answer: type[BaseModel]) -> str:
    """Luôn kèm mẫu vào lời nhắc: có nhà cung cấp chỉ coi `response_format` là gợi ý."""
    schema = json.dumps(answer.model_json_schema(), ensure_ascii=False, separators=(",", ":"))
    return f"Chỉ trả một đối tượng JSON theo đúng JSON Schema sau:\n{schema}"


def read_text(data: dict[str, Any]) -> str:
    """Chữ trong câu trả lời đã viết xong. Lỗi lúc đang viết vẫn về với mã HTTP 200."""
    try:
        choice = data["choices"][0] if not data.get("error") else {}
        error = data.get("error") or choice.get("error")
        finish = choice.get("finish_reason")
        text = (choice.get("message") or {}).get("content") or ""
    except (KeyError, IndexError, TypeError, AttributeError):
        raise CallError("bad_reply", temporary=True) from None
    if error or finish == "error":
        code = error.get("code") if isinstance(error, dict) else None
        status = code if isinstance(code, int) else 500
        raise CallError(f"http_{status}", temporary=is_temporary(status))
    if finish == "length":
        raise CallError("cut_off")
    if finish == "content_filter":
        raise CallError("refused")
    if not isinstance(text, str):
        raise CallError("bad_reply", temporary=True)
    return text


def read_answer[T: BaseModel](data: dict[str, Any], answer: type[T]) -> T:
    text = extract_json(read_text(data))
    try:
        return answer.model_validate_json(text)
    except ValidationError as error:
        problems = "\n".join(
            f"- {'.'.join(map(str, item['loc'])) or 'JSON'}: {item['msg']}"
            for item in error.errors()[:MAX_PROBLEMS]
        )
    raise BadFormat(text, problems)


def extract_json(text: str) -> str:
    """Bỏ phần suy nghĩ và khung ``` quanh JSON. Không kiểm JSON có đúng hay không."""
    text = text.strip()
    # Đã là JSON thì giữ nguyên: "</think>" nằm trong đó là nội dung bài, không phải thẻ.
    if text.startswith("{"):
        try:
            json.loads(text)
            return text
        except json.JSONDecodeError:
            pass
    # Lấy thẻ đóng đầu tiên, vì thẻ sau có thể nằm trong nội dung bài. Có model chỉ trả thẻ đóng.
    before, tag, after = text.partition("</think>")
    text = after.strip() if tag else before
    if text.startswith("{"):  # khung ``` nằm sau đó là nội dung bài
        return text
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, flags=re.DOTALL)
    return fence.group(1) if fence else text
