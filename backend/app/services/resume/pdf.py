"""Validate uploaded resume PDFs and pull their text out."""

import io
from dataclasses import dataclass

from pypdf import PdfReader
from pypdf.errors import PdfReadError

MAX_BYTES = 5 * 1024 * 1024
MAX_PAGES = 10
MIN_TEXT_CHARS = 200  # less than this almost always means a scanned / image-only PDF


class InvalidPDF(ValueError):
    """Message is shown to the user."""


@dataclass
class PDFText:
    text: str
    page_count: int
    scanned: bool


def read_pdf(data: bytes) -> PDFText:
    if len(data) > MAX_BYTES:
        raise InvalidPDF("The file is larger than 5 MB.")
    if not data.lstrip()[:5] == b"%PDF-":
        raise InvalidPDF("That file isn't a PDF. Export your resume as PDF and try again.")
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise InvalidPDF("The PDF is password-protected. Remove the password and try again.")
        pages = reader.pages
        if len(pages) > MAX_PAGES:
            raise InvalidPDF(f"Resumes longer than {MAX_PAGES} pages aren't supported.")
        text = "\n".join((page.extract_text() or "") for page in pages)
    except InvalidPDF:
        raise
    except (PdfReadError, ValueError, KeyError, TypeError) as exc:
        raise InvalidPDF("The PDF looks damaged and couldn't be read.") from exc
    text = "\n".join(line.rstrip() for line in text.splitlines()).strip()
    return PDFText(text=text, page_count=len(pages), scanned=len(text) < MIN_TEXT_CHARS)
