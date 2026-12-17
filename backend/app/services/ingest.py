"""Step 1 — validate an uploaded menu and turn it into model input.

PDF pages and photos become images (sent to the vision model as images);
DOCX and plain text become text, as described in the project plan.
"""

import io
from dataclasses import dataclass, field
from pathlib import Path

import docx
import pymupdf
from PIL import Image, ImageOps

from ..config import get_settings

IMAGE_EXTS = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
ALLOWED_EXTS = {".pdf", ".docx", ".txt", *IMAGE_EXTS}
MAX_IMAGE_SIDE = 2000  # keep menu photos legible but not huge


class UploadError(ValueError):
    """Raised for files we refuse; the message is shown to the user."""


@dataclass
class PageImage:
    data: bytes
    mime_type: str


@dataclass
class MenuInput:
    source_type: str  # pdf | image | docx | text
    pages: list[PageImage] = field(default_factory=list)
    text: str | None = None


def detect_type(filename: str, data: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTS:
        raise UploadError(
            f"Unsupported file type '{ext or 'none'}'. Upload a PDF, image (PNG/JPG/WEBP), DOCX or TXT file."
        )
    # Check the content matches the extension, not just the name.
    if ext == ".pdf" and not data.startswith(b"%PDF"):
        raise UploadError("This file is named .pdf but is not a valid PDF.")
    if ext == ".docx" and not data.startswith(b"PK"):
        raise UploadError("This file is named .docx but is not a valid Word document.")
    if ext in IMAGE_EXTS:
        try:
            Image.open(io.BytesIO(data)).verify()
        except Exception as exc:
            raise UploadError("This image file could not be read.") from exc
        return "image"
    return {".pdf": "pdf", ".docx": "docx", ".txt": "text"}[ext]


def validate_upload(filename: str, data: bytes) -> str:
    settings = get_settings()
    if not data:
        raise UploadError("The uploaded file is empty.")
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise UploadError(f"File is larger than {settings.max_upload_mb} MB.")
    return detect_type(filename, data)


def _normalise_image(data: bytes) -> PageImage:
    img = Image.open(io.BytesIO(data))
    img = ImageOps.exif_transpose(img).convert("RGB")  # fix phone-photo rotation
    img.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE))
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=90)
    return PageImage(out.getvalue(), "image/jpeg")


def _pdf_pages(data: bytes) -> list[PageImage]:
    settings = get_settings()
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise UploadError("The PDF could not be opened.") from exc
    with doc:
        if doc.page_count == 0:
            raise UploadError("The PDF has no pages.")
        if doc.page_count > settings.max_pdf_pages:
            raise UploadError(f"The PDF has {doc.page_count} pages; the limit is {settings.max_pdf_pages}.")
        return [
            PageImage(page.get_pixmap(dpi=settings.pdf_render_dpi).tobytes("jpeg"), "image/jpeg")
            for page in doc
        ]


def _docx_text(data: bytes) -> str:
    try:
        document = docx.Document(io.BytesIO(data))
    except Exception as exc:
        raise UploadError("The Word document could not be opened.") from exc
    lines = [p.text for p in document.paragraphs]
    # Menus in Word are often laid out as tables.
    for table in document.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            lines.append(" | ".join(dict.fromkeys(c for c in cells if c)))
    return "\n".join(line for line in lines if line.strip())


def _plain_text(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-16", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise UploadError("The text file encoding could not be read.")


def to_menu_input(source_type: str, data: bytes) -> MenuInput:
    if source_type == "pdf":
        return MenuInput("pdf", pages=_pdf_pages(data))
    if source_type == "image":
        return MenuInput("image", pages=[_normalise_image(data)])
    text = _docx_text(data) if source_type == "docx" else _plain_text(data)
    if not text.strip():
        raise UploadError("No text was found in the file.")
    return MenuInput(source_type, text=text)
