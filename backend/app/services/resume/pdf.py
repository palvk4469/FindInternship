"""Validate uploaded resume PDFs and pull their text out."""

import io
import logging
from dataclasses import dataclass
from typing import Any

import pdfplumber
from pypdf import PdfReader
from pypdf.errors import PdfReadError

log = logging.getLogger(__name__)

MAX_BYTES = 5 * 1024 * 1024
MAX_PAGES = 10
MIN_TEXT_CHARS = 200  # less than this almost always means a scanned / image-only PDF
COLUMN_GAP = 18  # points; a wider gap than this between words is a separate column
SAME_LINE = 4  # points of height difference that still count as one line


class InvalidPDF(ValueError):
    """Message is shown to the user."""


@dataclass
class PDFText:
    text: str
    page_count: int
    scanned: bool


def lines_from_words(words: list[dict[str, Any]]) -> list[str]:
    """Rebuild lines from positioned words, in the PDF's own reading order so that two-column
    resumes stay in order. Separate columns on one line are kept three spaces apart."""
    lines: list[str] = []
    previous: dict[str, Any] | None = None
    for word in words:
        same_line = (
            previous is not None
            and abs(word["top"] - previous["top"]) <= SAME_LINE
            and word["x0"] >= previous["x0"]
        )
        if previous is None or not same_line:
            lines.append(word["text"])
        else:
            gap = word["x0"] - previous["x1"]
            lines[-1] += ("   " if gap >= COLUMN_GAP else " ") + word["text"]
        previous = word
    return lines


def _positioned_text(data: bytes) -> str:
    """Text taken from character positions. Some PDFs have no space characters around bold
    words, only a visual gap, which plain extraction loses: "serving1,000+ daily usersand"."""
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            pages = [
                lines_from_words(page.extract_words(x_tolerance=1.5, use_text_flow=True))
                for page in pdf.pages
            ]
    except Exception as exc:  # pdfminer raises many types on unusual files
        log.info("positioned text extraction failed: %s", type(exc).__name__)
        return ""
    return "\n".join(line for page in pages for line in page)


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
    text = _positioned_text(data) or text
    text = "\n".join(line.rstrip() for line in text.splitlines()).strip()
    return PDFText(text=text, page_count=len(pages), scanned=len(text) < MIN_TEXT_CHARS)
