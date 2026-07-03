"""
tax/employment_return.py

Employment (P9) return preparation. Supports three ways of getting P9
data into the system:
  1. Manual entry (monthly totals typed in by the user)
  2. Import from a P9 PDF (text extraction via pdfplumber, best-effort)
  3. Import from an Excel P9 template (openpyxl/pandas)

All three paths converge on a `P9Data` object, which is validated and fed
into the tax calculation engine, then rendered as a PDF summary.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import pandas as pd
import pdfplumber

from config.settings import settings
from pdf_engine.generator import PDFBuilder, PDFDocumentSpec, PDFSection
from security.validation import sanitize_filename
from tax.calculations import calculate_paye, PAYEResult
from database.repository import return_repo
from utils.logger import log, audit_event

MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


@dataclass
class P9Data:
    full_name: str
    kra_pin: str
    employer_name: str
    tax_year: str
    monthly_gross_pay: List[float] = field(default_factory=lambda: [0.0] * 12)
    monthly_insurance_premium: List[float] = field(default_factory=lambda: [0.0] * 12)
    source: str = "manual"  # manual | pdf_import | excel_import

    @property
    def annual_gross_pay(self) -> float:
        return round(sum(self.monthly_gross_pay), 2)

    @property
    def annual_insurance_premium(self) -> float:
        return round(sum(self.monthly_insurance_premium), 2)


@dataclass
class EmploymentReturnResult:
    p9: P9Data
    monthly_results: List[PAYEResult]
    annual_paye_payable: float
    annual_net_pay: float


# ---------------------------------------------------------------------------
# Manual entry helper (UI calls this after collecting values)
# ---------------------------------------------------------------------------

def build_manual_p9(full_name: str, kra_pin: str, employer_name: str, tax_year: str,
                     monthly_gross_pay: List[float], monthly_insurance_premium: Optional[List[float]] = None) -> P9Data:
    if len(monthly_gross_pay) != 12:
        raise ValueError("Exactly 12 monthly gross pay values are required.")
    return P9Data(
        full_name=full_name, kra_pin=kra_pin, employer_name=employer_name, tax_year=tax_year,
        monthly_gross_pay=monthly_gross_pay,
        monthly_insurance_premium=monthly_insurance_premium or [0.0] * 12,
        source="manual",
    )


# ---------------------------------------------------------------------------
# PDF import (best-effort text/number extraction from a scanned/typed P9)
# ---------------------------------------------------------------------------

_NUMBER_PATTERN = re.compile(r"-?\d[\d,]*\.?\d*")


def import_p9_from_pdf(pdf_path: Path, full_name: str, kra_pin: str, employer_name: str, tax_year: str) -> P9Data:
    """
    Best-effort extraction of the 'Gross Pay' row from a P9 PDF using
    pdfplumber table extraction. KRA P9 layouts vary by employer payroll
    system, so this is a heuristic: it looks for a row whose first cell
    contains 'gross pay' and reads the following 12 numeric cells as the
    monthly figures. If extraction is ambiguous, the caller should fall
    back to manual entry / let the user correct the values before saving.
    """
    monthly_values: List[float] = []
    found = False

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables() or []:
                for row in table:
                    if not row or not row[0]:
                        continue
                    label = str(row[0]).strip().lower()
                    if "gross pay" in label:
                        numbers = []
                        for cell in row[1:]:
                            if cell is None:
                                continue
                            match = _NUMBER_PATTERN.search(str(cell).replace(",", ""))
                            if match:
                                try:
                                    numbers.append(float(match.group()))
                                except ValueError:
                                    continue
                        if len(numbers) >= 12:
                            monthly_values = numbers[:12]
                            found = True
                            break
                if found:
                    break
            if found:
                break

    if not found:
        log.warning("Could not confidently locate a 'Gross Pay' row in {}; defaulting to zeros for manual correction.", pdf_path)
        monthly_values = [0.0] * 12

    return P9Data(
        full_name=full_name, kra_pin=kra_pin, employer_name=employer_name, tax_year=tax_year,
        monthly_gross_pay=monthly_values, monthly_insurance_premium=[0.0] * 12, source="pdf_import",
    )


# ---------------------------------------------------------------------------
# Excel import
# ---------------------------------------------------------------------------

def import_p9_from_excel(excel_path: Path, full_name: str, kra_pin: str, employer_name: str, tax_year: str) -> P9Data:
    """
    Expects an Excel file with a 'Month' column (Jan..Dec or 1..12) and a
    'Gross Pay' column (and optionally an 'Insurance Premium' column).
    """
    df = pd.read_excel(excel_path)
    df.columns = [str(c).strip().lower() for c in df.columns]

    if "gross pay" not in df.columns:
        raise ValueError("Excel file must contain a 'Gross Pay' column.")

    gross = df["gross pay"].fillna(0).astype(float).tolist()
    if len(gross) < 12:
        gross = gross + [0.0] * (12 - len(gross))
    gross = gross[:12]

    insurance = [0.0] * 12
    if "insurance premium" in df.columns:
        vals = df["insurance premium"].fillna(0).astype(float).tolist()
        if len(vals) < 12:
            vals = vals + [0.0] * (12 - len(vals))
        insurance = vals[:12]

    return P9Data(
        full_name=full_name, kra_pin=kra_pin, employer_name=employer_name, tax_year=tax_year,
        monthly_gross_pay=gross, monthly_insurance_premium=insurance, source="excel_import",
    )


# ---------------------------------------------------------------------------
# Calculation + PDF output
# ---------------------------------------------------------------------------

def compute_employment_return(p9: P9Data) -> EmploymentReturnResult:
    monthly_results = [
        calculate_paye(gross_pay=p9.monthly_gross_pay[i], insurance_premium=p9.monthly_insurance_premium[i])
        for i in range(12)
    ]
    annual_paye = round(sum(r.paye_payable for r in monthly_results), 2)
    annual_net = round(sum(r.net_pay for r in monthly_results), 2)
    return EmploymentReturnResult(
        p9=p9, monthly_results=monthly_results, annual_paye_payable=annual_paye, annual_net_pay=annual_net,
    )


def generate_employment_return_pdf(result: EmploymentReturnResult) -> Path:
    p9 = result.p9
    filename = sanitize_filename(f"Employment_Return_{p9.kra_pin}_{p9.tax_year}.pdf")
    output_path = Path(settings.get("default_save_folder")) / filename

    monthly_rows = [
        [MONTHS[i], f"{p9.monthly_gross_pay[i]:,.2f}", f"{result.monthly_results[i].paye_payable:,.2f}",
         f"{result.monthly_results[i].net_pay:,.2f}"]
        for i in range(12)
    ]

    spec = PDFDocumentSpec(
        title="Employment (P9) Income Tax Return Summary",
        output_path=output_path,
        subtitle="Prepared for lodging with the Kenya Revenue Authority (KRA)",
        reference_number=f"EMP-{p9.kra_pin}-{p9.tax_year}",
        sections=[
            PDFSection(
                heading="Taxpayer & Employer Details",
                table_headers=["Field", "Value"],
                table_rows=[
                    ["Full Name", p9.full_name],
                    ["KRA PIN", p9.kra_pin],
                    ["Employer", p9.employer_name],
                    ["Tax Year", p9.tax_year],
                    ["Data Source", p9.source],
                ],
            ),
            PDFSection(
                heading="Monthly Breakdown",
                table_headers=["Month", "Gross Pay (KES)", "PAYE Payable (KES)", "Net Pay (KES)"],
                table_rows=monthly_rows,
            ),
            PDFSection(
                heading="Annual Summary",
                table_headers=["Item", "Amount (KES)"],
                table_rows=[
                    ["Annual Gross Pay", f"{p9.annual_gross_pay:,.2f}"],
                    ["Annual PAYE Payable", f"{result.annual_paye_payable:,.2f}"],
                    ["Annual Net Pay", f"{result.annual_net_pay:,.2f}"],
                ],
            ),
            PDFSection(
                heading="Notes",
                paragraphs=[
                    "This summary is a preparation aid based on figures provided or extracted from the "
                    "supplied P9 document. Please verify all figures against your official P9 form before "
                    "filing through the KRA iTax portal.",
                ],
            ),
        ],
    )
    return PDFBuilder().build(spec)


def process_employment_return(profile_id: int, p9: P9Data) -> EmploymentReturnResult:
    result = compute_employment_return(p9)
    pdf_path = generate_employment_return_pdf(result)
    summary = {
        "full_name": p9.full_name, "kra_pin": p9.kra_pin, "employer": p9.employer_name,
        "tax_year": p9.tax_year, "annual_gross_pay": p9.annual_gross_pay,
        "annual_paye_payable": result.annual_paye_payable, "annual_net_pay": result.annual_net_pay,
        "source": p9.source, "generated_on": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    return_repo.save(profile_id, "EMPLOYMENT", p9.tax_year, summary, str(pdf_path))
    audit_event("system", "EMPLOYMENT_RETURN_GENERATED", f"profile_id={profile_id} year={p9.tax_year} source={p9.source}")
    log.info("Employment return generated for profile {} year {}", profile_id, p9.tax_year)
    return result
