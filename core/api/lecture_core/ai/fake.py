"""Bản giả: kết quả cố định, không gọi mạng. Dùng khi chưa đặt `LECTURE_AI_KEY`."""

import io
import math
import struct
import wave
import zlib

PAGE_TEXT = "# Bài mẫu\n\nĐây là chữ đọc được từ ảnh trang, do bản giả trả về."


def picture(width: int = 800, height: int = 600) -> bytes:
    """Một file PNG thật, tô một màu."""

    def chunk(name: bytes, data: bytes) -> bytes:
        checksum = zlib.crc32(name + data)
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", checksum)

    row = b"\x00" + bytes((147, 181, 207)) * width
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    pixels = zlib.compress(row * height)
    parts = chunk(b"IHDR", header) + chunk(b"IDAT", pixels) + chunk(b"IEND", b"")
    return b"\x89PNG\r\n\x1a\n" + parts


def speech(text: str, speed: float) -> bytes:
    """Một file WAV có tiếng đều, dài theo số chữ như người đọc."""
    rate = 24_000
    samples = int(rate * max(0.4, len(text) * 0.065) / speed)
    tone = (int(6000 * math.sin(2 * math.pi * 220 * n / rate)) for n in range(samples))
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes(b"".join(struct.pack("<h", value) for value in tone))
    return out.getvalue()
