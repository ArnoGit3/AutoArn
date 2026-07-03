"""
tax/business_income.py

Business income module: collects business details (name, PIN,
registration, income, expenses, VAT, turnover), computes simplified
Turnover Tax where applicable, and produces a summary + PDF.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from config.settings import settings
from pdf_engine.generator import PDFBuilder, PDFDocumentSpec, PDFSection
from security.validation import sanitize_filename
from tax.calculations import calculate_business_tax
from database.repository import return_repo
from utils.logger import log, audit_event


@dataclass
class BusinessIncomeInput:
    owner_full_name: str
    owner_kra_pin: str
    business_name: str
    business_pin: str
    registration_number: str
    tax_year: str
    annual_income: float
    annual_expenses: float
    annual_turnover: float
    vat_registered: bool = False


def process_business_income(profile_id: int, data: BusinessIncomeInput) -> dict:
    result = calculate_business_tax(data.annual_turnover, data.annual_income, data.annual_expenses)

    filename = sanitize_filename(f"Business_Income_{data.business_pin}_{data.tax_year}.pdf")
    output_path = Path(settings.get("default_save_folder")) / filename

    spec = PDFDocumentSpec(
        title="Business Income Tax Computation",
        output_path=output_path,
        subtitle="Prepared for lodging with the Kenya Revenue Authority (KRA)",
        reference_number=f"BIZ-{data.business_pin}-{data.tax_year}",
        sections=[
            PDFSection(
                heading="Business & Owner Details",
                table_headers=["Field", "Value"],
                table_rows=[
                    ["Owner Full Name", data.owner_full_name],
                    ["Owner KRA PIN", data.owner_kra_pin],
                    ["Business Name", data.business_name],
                    ["Business KRA PIN", data.business_pin],
                    ["Registration Number", data.registration_number],
                    ["VAT Registered", "Yes" if data.vat_registered else "No"],
                    ["Tax Year", data.tax_year],
                ],
            ),
            PDFSection(
                heading="Financial Summary",
                table_headers=["Item", "Amount (KES)"],
                table_rows=[
                    ["Annual Turnover", f"{data.annual_turnover:,.2f}"],
                    ["Annual Income", f"{data.annual_income:,.2f}"],
                    ["Annual Expenses", f"{data.annual_expenses:,.2f}"],
                    ["Net Profit", f"{result.net_profit:,.2f}"],
                ],
            ),
            PDFSection(
                heading="Tax Computation",
                table_headers=["Item", "Value"],
                table_rows=[
                    ["Turnover Tax (TOT) Eligible", "Yes" if result.is_tot_eligible else "No"],
                    ["Estimated TOT Payable", f"KES {result.turnover_tax_payable:,.2f}" if result.is_tot_eligible else "N/A"],
                ],
            ),
            PDFSection(
                heading="Notes",
                paragraphs=[
                    "Businesses with annual turnover exceeding the TOT threshold are subject to standard "
                    "income tax rates rather than Turnover Tax; such cases should be reviewed by a "
                    "qualified accountant. VAT obligations, if applicable, are computed separately.",
                ],
            ),
        ],
    )
    pdf_path = PDFBuilder().build(spec)

    summary = {
        "business_name": data.business_name, "business_pin": data.business_pin,
        "tax_year": data.tax_year, "net_profit": result.net_profit,
        "turnover_tax_payable": result.turnover_tax_payable, "is_tot_eligible": result.is_tot_eligible,
        "generated_on": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    return_repo.save(profile_id, "BUSINESS", data.tax_year, summary, str(pdf_path))
    audit_event("system", "BUSINESS_RETURN_GENERATED", f"profile_id={profile_id} year={data.tax_year}")
    log.info("Business income return generated for profile {}", profile_id)
    summary["pdf_path"] = str(pdf_path)
    return summary
