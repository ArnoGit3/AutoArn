"""
pdf_engine/utilities.py

Standalone PDF utility operations, all operating on user-supplied files
(not the app's own generated documents specifically -- these are general
tools). Built on pypdf.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Sequence

from pypdf import PdfReader, PdfWriter

from utils.logger import log, audit_event


def merge_pdfs(input_paths: Sequence[Path], output_path: Path) -> Path:
    writer = PdfWriter()
    for path in input_paths:
        reader = PdfReader(str(path))
        for page in reader.pages:
            writer.add_page(page)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "wb") as fh:
        writer.write(fh)
    audit_event("system", "PDF_MERGE", f"inputs={len(input_paths)} output={output_path}")
    log.info("Merged {} PDFs into {}", len(input_paths), output_path)
    return output_path


def split_pdf(input_path: Path, output_dir: Path) -> List[Path]:
    reader = PdfReader(str(input_path))
    output_dir.mkdir(parents=True, exist_ok=True)
    outputs = []
    for i, page in enumerate(reader.pages, start=1):
        writer = PdfWriter()
        writer.add_page(page)
        out_path = output_dir / f"{Path(input_path).stem}_page_{i}.pdf"
        with open(out_path, "wb") as fh:
            writer.write(fh)
        outputs.append(out_path)
    audit_event("system", "PDF_SPLIT", f"input={input_path} pages={len(outputs)}")
    log.info("Split {} into {} pages", input_path, len(outputs))
    return outputs


def compress_pdf(input_path: Path, output_path: Path) -> Path:
    reader = PdfReader(str(input_path))
    writer = PdfWriter()
    for page in reader.pages:
        page.compress_content_streams()  # lossless content stream compression
        writer.add_page(page)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "wb") as fh:
        writer.write(fh)
    audit_event("system", "PDF_COMPRESS", f"input={input_path} output={output_path}")
    return output_path


def rotate_pdf(input_path: Path, output_path: Path, degrees: int, pages: Sequence[int] | None = None) -> Path:
    """Rotate all pages (or a specific 1-indexed page list) by `degrees` (multiple of 90)."""
    reader = PdfReader(str(input_path))
    writer = PdfWriter()
    target_pages = set(pages) if pages else None
    for i, page in enumerate(reader.pages, start=1):
        if target_pages is None or i in target_pages:
            page.rotate(degrees)
        writer.add_page(page)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "wb") as fh:
        writer.write(fh)
    audit_event("system", "PDF_ROTATE", f"input={input_path} degrees={degrees}")
    return output_path


def reorder_pdf(input_path: Path, output_path: Path, new_order: Sequence[int]) -> Path:
    """`new_order` is a 1-indexed list describing the new page sequence."""
    reader = PdfReader(str(input_path))
    writer = PdfWriter()
    for page_num in new_order:
        writer.add_page(reader.pages[page_num - 1])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "wb") as fh:
        writer.write(fh)
    audit_event("system", "PDF_REORDER", f"input={input_path} order={list(new_order)}")
    return output_path


def password_protect_pdf(input_path: Path, output_path: Path, password: str) -> Path:
    reader = PdfReader(str(input_path))
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.encrypt(password)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "wb") as fh:
        writer.write(fh)
    audit_event("system", "PDF_PASSWORD_PROTECTED", f"output={output_path}")
    return output_path


def remove_pdf_password(input_path: Path, output_path: Path, password: str) -> Path:
    """
    Remove a password from a PDF the user is legally authorized to modify
    (e.g. their own document). Requires the correct current password.
    """
    reader = PdfReader(str(input_path))
    if reader.is_encrypted:
        result = reader.decrypt(password)
        if result == 0:
            raise ValueError("Incorrect password -- could not decrypt the PDF.")
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "wb") as fh:
        writer.write(fh)
    audit_event("system", "PDF_PASSWORD_REMOVED", f"output={output_path}")
    return output_path
