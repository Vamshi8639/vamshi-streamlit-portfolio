"""Safe text extraction for supported writing file uploads and cover processing."""

from __future__ import annotations
import base64
from io import BytesIO

from docx import Document
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from PIL import Image, ImageOps

MAX_MANUSCRIPT_BYTES = 8 * 1024 * 1024
MAX_TEXT_CHARS = 450_000
MAX_COVER_BYTES = 6 * 1024 * 1024


class UploadError(ValueError):
    pass


def extract_story(filename: str, raw: bytes) -> str:
    if len(raw) > MAX_MANUSCRIPT_BYTES:
        raise UploadError("Please upload a file under 8 MB.")
    suffix = filename.lower().rsplit(".", 1)[-1]
    try:
        if suffix in {"txt", "md"}:
            text = raw.decode("utf-8-sig")
        elif suffix == "docx":
            doc = Document(BytesIO(raw))
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    paragraphs.append(" | ".join(cell.text for cell in row.cells))
            text = "\n\n".join(paragraphs)
        elif suffix == "pdf":
            reader = PdfReader(BytesIO(raw), strict=False)
            if reader.is_encrypted:
                raise UploadError("Password-protected PDFs are not supported.")
            if len(reader.pages) > 150:
                raise UploadError("Please upload a PDF with 150 pages or fewer.")
            text = "\n\n".join((page.extract_text() or "") for page in reader.pages)
        else:
            raise UploadError("Use a .txt, .md, .docx or .pdf document.")
    except (UnicodeError, OSError, RuntimeError, ValueError, PdfReadError) as exc:
        if isinstance(exc, UploadError):
            raise
        raise UploadError("Could not read this document. Try exporting it as a text-based PDF, DOCX or TXT.") from exc
    text = text.strip()
    if not text:
        raise UploadError("No readable text was found. Scanned/image-only PDFs require typed text or OCR.")
    if len(text) > MAX_TEXT_CHARS:
        raise UploadError("Manuscript is too long (maximum 450,000 characters).")
    return text


def make_cover_data(filename: str, raw: bytes) -> str:
    if len(raw) > MAX_COVER_BYTES:
        raise UploadError("Choose a cover image under 6 MB.")
    ext = filename.lower().rsplit(".", 1)[-1]
    if ext not in {"jpg", "jpeg", "png", "webp"}:
        raise UploadError("Cover must be JPG, PNG or WebP.")
    try:
        with Image.open(BytesIO(raw)) as original:
            if original.width * original.height > 28_000_000:
                raise UploadError("Cover dimensions are too large.")
            img = ImageOps.exif_transpose(original).convert("RGB")
            img.thumbnail((1400, 1000), Image.Resampling.LANCZOS)
            out = BytesIO()
            img.save(out, format="JPEG", quality=79, optimize=True)
            return base64.b64encode(out.getvalue()).decode("ascii")
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        if isinstance(exc, UploadError):
            raise
        raise UploadError("Could not read the cover image.") from exc


def cover_bytes(story: dict) -> bytes | None:
    try:
        return base64.b64decode(story.get("cover_base64", ""), validate=True) if story.get("cover_base64") else None
    except (ValueError, TypeError):
        return None
