"""
tax/rental_income.py

Landlord / rental income module: collects rental property details,
computes simplified Monthly Rental Income (MRI) tax, and produces a
summary + PDF.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import List

from config.settings import settings
from pdf_engine.generator import PDFBuilder, PDFDocumentSpec, PDFSection
from security.validation import sanitize_filename
from tax.calculations import calculate_rental_tax
from database.repository import return_repo
from utils.logger import log, audit_event


@dataclass
class RentalProperty:
    address: str
    monthly_rent: float
    tenant_name: str = ""


@dataclass
class RentalIncomeInput:
    full_name: str
    kra_pin: str
    tax_year: str
    properties: List[RentalProperty] = field(default_factory=list)


def process_rental_income(profile_id: int, data: RentalIncomeInput) -> dict:
    gross_rent_annual = round(sum(p.monthly_rent for p in data.properties) * 12, 2)
    result = calculate_rental_tax(gross_rent_annual)

    filename = sanitize_filename(f"Rental_Income_{data.kra_pin}_{data.tax_year}.pdf")
    output_path = Path(settings.get("default_save_folder")) / filename

    property_rows = [
        [p.address, p.tenant_name or "-", f"{p.monthly_rent:,.2f}", f"{p.monthly_rent * 12:,.2f}"]
        for p in data.properties
    ]

    spec = PDFDocumentSpec(
        title="Rental Income Tax Computation",
        output_path=output_path,
        subtitle="Prepared for lodging with the Kenya Revenue Authority (KRA)",
        reference_number=f"RENT-{data.kra_pin}-{data.tax_year}",
        sections=[
            PDFSection(
                heading="Landlord Details",
                table_headers=["Field", "Value"],
                table_rows=[
                    ["Full Name", data.full_name], ["KRA PIN", data.kra_pin], ["Tax Year", data.tax_year],
                ],
            ),
            PDFSection(
                heading="Rental Properties",
                table_headers=["Property Address", "Tenant", "Monthly Rent (KES)", "Annual Rent (KES)"],
                table_rows=property_rows,
            ),
            PDFSection(
                heading="Tax Computation",
                table_headers=["Item", "Value"],
                table_rows=[
                    ["Gross Annual Rent", f"KES {gross_rent_annual:,.2f}"],
                    ["Applicable Rate (simplified MRI)", f"{result.tax_rate * 100:.1f}%"],
                    ["Estimated Tax Payable", f"KES {result.tax_payable:,.2f}"],
                ],
            ),
            PDFSection(
                heading="Notes",
                paragraphs=[
                    "This is a simplified Monthly Rental Income estimate for properties earning gross "
                    "annual rent within the MRI regime. Please verify current thresholds and rates with "
                    "KRA, and confirm your property qualifies for MRI rather than standard rates.",
                ],
            ),
        ],
    )
    pdf_path = PDFBuilder().build(spec)

    summary = {
        "full_name": data.full_name, "kra_pin": data.kra_pin, "tax_year": data.tax_year,
        "gross_rent_annual": gross_rent_annual, "tax_payable": result.tax_payable,
        "property_count": len(data.properties), "generated_on": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    return_repo.save(profile_id, "RENTAL", data.tax_year, summary, str(pdf_path))
    audit_event("system", "RENTAL_RETURN_GENERATED", f"profile_id={profile_id} year={data.tax_year}")
    log.info("Rental income return generated for profile {}", profile_id)
    summary["pdf_path"] = str(pdf_path)
    return summary
