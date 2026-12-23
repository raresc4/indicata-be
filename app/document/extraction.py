import logging
import subprocess
from collections.abc import Callable

import pymupdf

from app.document.pages import PageText

logger = logging.getLogger(__name__)

SCANNED_TEXT_THRESHOLD = 50
OCR_LANGUAGE = "ron"
OCR_DPI = 300
OCR_TIMEOUT_SECONDS = 180
BOLD_FLAG = 16
PAGE_SEPARATOR = "\n\n---\n\n"

PageOcr = Callable[[pymupdf.Page], str]


class PdfExtractionError(Exception):
    pass


class InvalidPdfError(PdfExtractionError):
    pass


class EncryptedPdfError(PdfExtractionError):
    pass


class PageLimitError(PdfExtractionError):
    pass


class EmptyPdfError(PdfExtractionError):
    pass


class OcrUnavailableError(PdfExtractionError):
    pass


def tesseract_ocr(page: pymupdf.Page) -> str:
    image = page.get_pixmap(dpi=OCR_DPI).tobytes("png")
    try:
        result = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", OCR_LANGUAGE],
            input=image,
            capture_output=True,
            timeout=OCR_TIMEOUT_SECONDS,
            check=False,
        )
    except FileNotFoundError as error:
        raise OcrUnavailableError("Tesseract OCR is not installed") from error
    except subprocess.TimeoutExpired as error:
        raise PdfExtractionError(
            f"OCR timed out on page {page.number + 1}"
        ) from error
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", errors="replace").strip()[:200]
        raise OcrUnavailableError(f"Tesseract OCR failed: {detail}")
    return result.stdout.decode("utf-8", errors="replace").strip()


def extract_pages(
    data: bytes, max_pages: int, ocr: PageOcr = tesseract_ocr
) -> list[PageText]:
    document = open_document(data)
    with document:
        if document.page_count > max_pages:
            raise PageLimitError(
                f"PDF has {document.page_count} pages, the limit is {max_pages}"
            )
        pages: list[PageText] = []
        ocr_failed = False
        for index, page in enumerate(document, start=1):
            try:
                text = page_text(page, ocr)
            except OcrUnavailableError:
                ocr_failed = True
                logger.warning("OCR unavailable, page %d keeps its digital text", index)
                text = digital_page_text(page)
            pages.append(PageText(index, text))
    if not any(page.text.strip() for page in pages):
        if ocr_failed:
            raise OcrUnavailableError(
                "Scanned PDF needs Tesseract OCR with the Romanian language pack"
            )
        raise EmptyPdfError("PDF contains no extractable text")
    return pages


def pages_to_markdown(pages: list[PageText]) -> str:
    return PAGE_SEPARATOR.join(page.text for page in pages)


def open_document(data: bytes) -> pymupdf.Document:
    try:
        document = pymupdf.open(stream=data, filetype="pdf")
    except (pymupdf.FileDataError, RuntimeError, ValueError) as error:
        raise InvalidPdfError("File is not a readable PDF") from error
    if document.needs_pass:
        document.close()
        raise EncryptedPdfError("PDF is password protected")
    return document


def page_text(page: pymupdf.Page, ocr: PageOcr) -> str:
    digital = digital_page_text(page)
    if len(page.get_text("text").strip()) >= SCANNED_TEXT_THRESHOLD:
        return digital
    recognised = ocr(page)
    return recognised if len(recognised.strip()) > len(digital.strip()) else digital


def digital_page_text(page: pymupdf.Page) -> str:
    blocks = page.get_text("dict", flags=pymupdf.TEXT_PRESERVE_WHITESPACE)["blocks"]
    paragraphs: list[str] = []
    for block in blocks:
        if block["type"] != 0:
            continue
        lines = [marked_line(line["spans"]) for line in block["lines"]]
        lines = [line for line in lines if line]
        if lines:
            paragraphs.append("\n".join(lines))
    return "\n\n".join(paragraphs)


def marked_line(spans: list[dict]) -> str:
    if not spans:
        return ""
    text = "".join(span["text"] for span in spans).strip()
    if not text:
        return ""
    average_size = sum(span["size"] for span in spans) / len(spans)
    is_bold = any(span["flags"] & BOLD_FLAG for span in spans)
    if average_size >= 16 or (is_bold and average_size >= 13):
        return f"## {text}"
    if average_size >= 13 or is_bold:
        return f"### {text}"
    return text
