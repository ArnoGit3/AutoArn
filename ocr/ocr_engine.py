"""
ocr/ocr_engine.py

OCR pipeline for extracting information from scanned documents: P9 forms,
KRA letters, National IDs, PIN certificates, Business Registration
Certificates, and rental documents. Uses pytesseract (Tesseract OCR)
against images, and pdf2image-free page rasterisation via pdfplumber for
PDFs (falls back to direct text extraction first, since many "scanned"
PDFs actually contain a text layer).

Extraction of structured fields (PIN, ID number, name, etc.) is done with
regex heuristics over the raw OCR text -- this is best-effort, and
extracted values are always presented to the user for confirmation/
correction before being saved, per the application's design.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

import pdfplumber
import pytesseract
from PIL import Image

from security.validation import KRA_PIN_PATTERN, NATIONAL_ID_PATTERN
from utils.logger import log

_ID_NUMBER_RE = re.compile(r"\b\d{7,8}\b")
_PIN_RE = re.compile(r"\b[A-Za-z]\d{9}[A-Za-z]\b")
_NAME_LINE_RE = re.compile(r"(?:name|full name)[:\-]?\s*(.+)", re.IGNORECASE)
_DATE_RE = re.compile(r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b")


@dataclass
class OCRResult:
    raw_text: str
    extracted_fields: Dict[str, str] = field(default_factory=dict)
    confidence_note: str = ""


def ocr_image(image_path: Path) -> str:
    """Run Tesseract OCR on a single image file and return raw text."""
    image = Image.open(image_path)
    text = pytesseract.image_to_string(image)
    return text


def extract_text_from_pdf(pdf_path: Path) -> str:
    """
    Try direct text extraction first (fast, accurate for digitally
    generated PDFs). If a page yields little/no text, fall back to
    rasterising it and running OCR -- this covers scanned PDFs.
    """
    text_parts: List[str] = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text() or ""
            if len(page_text.strip()) < 20:
                # Likely a scanned page with no text layer -- rasterise and OCR.
                try:
                    pil_image = page.to_image(resolution=300).original
                    page_text = pytesseract.image_to_string(pil_image)
                except Exception as exc:
                    log.warning("OCR fallback failed for a page in {}: {}", pdf_path, exc)
            text_parts.append(page_text)
    return "\n".join(text_parts)


def extract_document_text(file_path: Path) -> str:
    file_path = Path(file_path)
    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        return extract_text_from_pdf(file_path)
    elif suffix in (".png", ".jpg", ".jpeg", ".tiff", ".bmp"):
        return ocr_image(file_path)
    else:
        raise ValueError(f"Unsupported file type for OCR: {suffix}")


def extract_fields(raw_text: str) -> Dict[str, str]:
    """Best-effort structured field extraction from OCR/extracted text."""
    fields: Dict[str, str] = {}

    pin_match = _PIN_RE.search(raw_text)
    if pin_match:
        fields["kra_pin"] = pin_match.group().upper()

    id_match = _ID_NUMBER_RE.search(raw_text)
    if id_match:
        fields["national_id"] = id_match.group()

    name_match = _NAME_LINE_RE.search(raw_text)
    if name_match:
        fields["full_name"] = name_match.group(1).strip().splitlines()[0][:80]

    date_match = _DATE_RE.search(raw_text)
    if date_match:
        fields["date_found"] = date_match.group(1)

    return fields


def process_document_ocr(file_path: Path) -> OCRResult:
    """
    Main entry point: extract text, then best-effort structured fields.
    The caller (UI layer) MUST present extracted_fields to the user for
    confirmation/correction before persisting anything.
    """
    raw_text = extract_document_text(file_path)
    fields = extract_fields(raw_text)

    confidence_note = (
        "Automatic extraction is best-effort and depends heavily on scan quality. "
        "Please review every field below carefully before saving."
    )
    log.info("OCR processed {} -- extracted fields: {}", file_path, list(fields.keys()))
    return OCRResult(raw_text=raw_text, extracted_fields=fields, confidence_note=confidence_note)
