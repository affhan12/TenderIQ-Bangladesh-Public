"""Extract page text from tender PDFs.

* Text layer: pdfplumber.
* Pages with almost no text (likely scanned) are rendered with pypdfium2 and read
  with Tesseract OCR when OCR is enabled and the ``tesseract`` binary is installed.
* Uploaded files are only parsed as PDF data — never executed.
"""

from __future__ import annotations

import logging
import shutil
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

PDF_MAGIC = b"%PDF-"


class PdfExtractionError(RuntimeError):
    """The file could not be read as a PDF (corrupt, encrypted, too large…)."""


@dataclass(slots=True)
class PageText:
    page_no: int
    text: str
    method: str  # "text" | "ocr" | "empty"


@dataclass(slots=True)
class ExtractionResult:
    pages: list[PageText]
    page_count: int
    warnings: list[str] = field(default_factory=list)

    @property
    def method(self) -> str:
        methods = {p.method for p in self.pages if p.method != "empty"}
        if not methods:
            return "empty"
        return methods.pop() if len(methods) == 1 else "mixed"

    @property
    def char_count(self) -> int:
        return sum(len(p.text) for p in self.pages)


def looks_like_pdf(head: bytes) -> bool:
    """Cheap signature check; full validation happens when parsing."""
    return head.lstrip()[:5] == PDF_MAGIC


def tesseract_available(cmd: str | None = None) -> bool:
    return shutil.which(cmd or "tesseract") is not None


def _ocr_page(pdf_path: Path, index: int, lang: str, dpi: int, timeout: int, tesseract_cmd: str | None) -> str:
    import pypdfium2 as pdfium
    import pytesseract

    if tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
    doc = pdfium.PdfDocument(str(pdf_path))
    try:
        page = doc[index]
        bitmap = page.render(scale=dpi / 72)
        image = bitmap.to_pil()
        return pytesseract.image_to_string(image, lang=lang, timeout=timeout)
    finally:
        doc.close()


def extract_pdf(
    pdf_path: str | Path,
    *,
    ocr_enabled: bool = True,
    ocr_lang: str = "eng",
    min_text_chars: int = 40,
    max_pages: int = 300,
    ocr_dpi: int = 300,
    ocr_timeout_seconds: int = 90,
    tesseract_cmd: str | None = None,
) -> ExtractionResult:
    """Return text for every page. Raises PdfExtractionError for unreadable files."""
    import pdfplumber

    path = Path(pdf_path)
    with path.open("rb") as fh:
        if not looks_like_pdf(fh.read(1024)):
            raise PdfExtractionError("File is not a PDF (missing %PDF- header).")

    warnings: list[str] = []
    can_ocr = ocr_enabled and tesseract_available(tesseract_cmd)
    if ocr_enabled and not can_ocr:
        warnings.append("OCR is enabled but the tesseract binary was not found; scanned pages stay empty.")

    pages: list[PageText] = []
    try:
        with pdfplumber.open(str(path)) as pdf:
            page_count = len(pdf.pages)
            if page_count == 0:
                raise PdfExtractionError("The PDF has no pages.")
            if page_count > max_pages:
                raise PdfExtractionError(f"The PDF has {page_count} pages; the limit is {max_pages}.")
            for index, page in enumerate(pdf.pages):
                text = (page.extract_text() or "").strip()
                method = "text" if len(text) >= min_text_chars else "empty"
                if method == "empty" and can_ocr:
                    try:
                        ocr_text = _ocr_page(path, index, ocr_lang, ocr_dpi, ocr_timeout_seconds, tesseract_cmd).strip()
                    except Exception as exc:
                        warnings.append(f"OCR failed on page {index + 1}: {exc.__class__.__name__}")
                        ocr_text = ""
                    if len(ocr_text) > len(text):
                        text, method = ocr_text, "ocr"
                pages.append(PageText(page_no=index + 1, text=text, method=method if text else "empty"))
    except PdfExtractionError:
        raise
    except Exception as exc:  # pdfminer raises many types for corrupt/encrypted files
        raise PdfExtractionError(f"Could not read the PDF: {exc.__class__.__name__}") from exc

    if not any(p.text for p in pages):
        warnings.append("No text could be extracted from any page.")
    return ExtractionResult(pages=pages, page_count=len(pages), warnings=warnings)
