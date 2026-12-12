import pytest

from app.pdf.extractor import PdfExtractionError, extract_pdf, looks_like_pdf, tesseract_available
from tests.helpers import make_text_pdf as _make_text_pdf


def test_extracts_text_layer(tmp_path):
    pdf = tmp_path / "t.pdf"
    _make_text_pdf(pdf, ["The Tenderer shall have a minimum of 5 years of general experience.", "A valid trade licence is required."])
    result = extract_pdf(pdf, ocr_enabled=False)
    assert result.page_count == 1
    assert result.pages[0].method == "text"
    assert "trade licence" in result.pages[0].text.lower()


def test_rejects_non_pdf(tmp_path):
    bad = tmp_path / "x.pdf"
    bad.write_bytes(b"MZ\x90 not a pdf")
    with pytest.raises(PdfExtractionError):
        extract_pdf(bad)
    assert looks_like_pdf(b"%PDF-1.7 ...") and not looks_like_pdf(b"<html>")


def test_corrupt_pdf_raises_clean_error(tmp_path):
    bad = tmp_path / "c.pdf"
    bad.write_bytes(b"%PDF-1.4\n garbage without objects")
    with pytest.raises(PdfExtractionError):
        extract_pdf(bad, ocr_enabled=False)


@pytest.mark.skipif(not tesseract_available(), reason="tesseract binary not installed")
def test_ocr_fallback_on_image_only_page(tmp_path):
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (1700, 400), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 48)
    except OSError:
        font = ImageFont.load_default(size=48)
    draw.text((40, 150), "Valid trade licence is required", fill="black", font=font)
    pdf = tmp_path / "scan.pdf"
    img.save(pdf, "PDF", resolution=150)
    result = extract_pdf(pdf, ocr_enabled=True)
    assert result.pages[0].method == "ocr"
    assert "trade" in result.pages[0].text.lower()
