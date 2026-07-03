"""
tax/nil_return.py

Business logic for preparing a NIL Income Tax Return summary and PDF.
A NIL return is filed by a taxpayer who had no taxable income for the
period. This module validates inputs, builds a summary record, and
generates a printable PDF via pdf_engine.generator.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from config.settings import settings
from pdf_engine.generator import PDFBuilder, PDFDocumentSpec, PDFSection
from security.validation import sanitize_filename
from database.repository import return_repo
from utils.logger import log, audit_event


@dataclass
class NilReturnInput:
    full_name: str
    kra_pin: str
    tax_year: str
    declaration_reason: str  # e.g. "No income earned during the period"


def build_nil_return_summary(data: NilReturnInput) -> dict:
    return {
        "full_name": data.full_name,
        "kra_pin": data.kra_pin.upper(),
        "tax_year": data.tax_year,
        "declaration_reason": data.declaration_reason,
        "return_type": "NIL",
        "generated_on": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def generate_nil_return_pdf(summary: dict) -> Path:
    filename = sanitize_filename(f"NIL_Return_{summary['kra_pin']}_{summary['tax_year']}.pdf")
    output_path = Path(settings.get("default_save_folder")) / filename

    spec = PDFDocumentSpec(
        title="NIL Income Tax Return Summary",
        output_path=output_path,
        subtitle="Prepared for lodging with the Kenya Revenue Authority (KRA)",
        reference_number=f"NIL-{summary['kra_pin']}-{summary['tax_year']}",
        sections=[
            PDFSection(
                heading="Taxpayer Details",
                table_headers=["Field", "Value"],
                table_rows=[
                    ["Full Name", summary["full_name"]],
                    ["KRA PIN", summary["kra_pin"]],
                    ["Tax Year", summary["tax_year"]],
                ],
            ),
            PDFSection(
                heading="Declaration",
                paragraphs=[
                    f"I, {summary['full_name']}, holder of KRA PIN {summary['kra_pin']}, declare that "
                    f"I had no taxable income for the tax year {summary['tax_year']}.",
                    f"Reason: {summary['declaration_reason']}",
                    "This document is a preparation aid. It must be reviewed and formally submitted "
                    "through the official KRA iTax portal by the taxpayer.",
                ],
            ),
        ],
    )
    return PDFBuilder().build(spec)


def process_nil_return(profile_id: int, data: NilReturnInput) -> dict:
    summary = build_nil_return_summary(data)
    pdf_path = generate_nil_return_pdf(summary)
    summary["pdf_path"] = str(pdf_path)
    return_repo.save(profile_id, "NIL", data.tax_year, summary, str(pdf_path))
    audit_event("system", "NIL_RETURN_GENERATED", f"profile_id={profile_id} year={data.tax_year}")
    log.info("NIL return generated for profile {} year {}", profile_id, data.tax_year)
    return summary
