"""Nhận ra loại file bằng nội dung. Không tin đuôi file hay loại do trình duyệt gửi lên."""

import codecs
import zipfile
from pathlib import Path

PDF = "application/pdf"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
TEXT = "text/plain"
PNG, JPEG, WEBP = "image/png", "image/jpeg", "image/webp"
MP3, WAV, M4A = "audio/mpeg", "audio/wav", "audio/mp4"

IMAGES = frozenset({PNG, JPEG, WEBP})
AUDIO = frozenset({MP3, WAV, M4A})
DOCUMENTS = frozenset({PDF, DOCX, PPTX, TEXT})


def _office(path: Path) -> str | None:
    """DOCX và PPTX đều là file zip. Chỉ đọc mục lục, không giải nén."""
    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
    except (zipfile.BadZipFile, ValueError, NotImplementedError):
        return None
    if "word/document.xml" in names:
        return DOCX
    return PPTX if "ppt/presentation.xml" in names else None


def _is_text(path: Path) -> bool:
    decoder = codecs.getincrementaldecoder("utf-8-sig")()
    try:
        with path.open("rb") as file:
            while chunk := file.read(1 << 16):
                if b"\x00" in chunk:
                    return False
                decoder.decode(chunk)
        decoder.decode(b"", final=True)
    except UnicodeDecodeError:
        return False
    return True


def detect(path: Path) -> str | None:
    with path.open("rb") as file:
        head = file.read(1024)
    if not head:
        return None
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return PNG
    if head.startswith(b"\xff\xd8\xff"):
        return JPEG
    if head[:4] == b"RIFF" and head[8:12] in (b"WEBP", b"WAVE"):
        return WEBP if head[8:12] == b"WEBP" else WAV
    if head[4:8] == b"ftyp":
        # Ảnh HEIC và phim cũng có dấu này, nên chỉ nhận đúng nhãn của file tiếng.
        return M4A if head[8:12] in (b"M4A ", b"M4B ", b"mp42", b"isom") else None
    # Khung MP3: 11 bit đầu là 1, rồi tới lớp III. AAC và chữ UTF-16 cũng mở đầu gần giống vậy.
    if head.startswith(b"ID3") or (
        len(head) > 1 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0 and head[1] & 0x06 == 0x02
    ):
        return MP3
    # Một số máy in thêm vài byte rác trước dấu %PDF.
    if b"%PDF-" in head:
        return PDF
    if head.startswith(b"PK\x03\x04"):
        return _office(path)
    return TEXT if _is_text(path) else None
