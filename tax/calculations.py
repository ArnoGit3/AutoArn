"""
tax/calculations.py

Dedicated tax calculation engine, isolated from the UI so tax logic can be
tested, audited, and extended (VAT, withholding tax, etc.) independently.

PAYE bands below reflect the Kenyan monthly tax bands effective from the
2023 Finance Act (as commonly published by KRA). Rates and the personal
relief are defined as constants at the top of this module so they can be
updated in one place if KRA revises them -- always verify against the
current KRA PAYE guide before relying on this for a real filing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

# Monthly PAYE bands: (upper_limit, rate). The last band uses float('inf').
PAYE_BANDS: List[Tuple[float, float]] = [
    (24_000, 0.10),
    (32_333, 0.25),
    (500_000, 0.30),
    (800_000, 0.325),
    (float("inf"), 0.35),
]

PERSONAL_RELIEF_MONTHLY = 2_400.0
INSURANCE_RELIEF_RATE = 0.15
INSURANCE_RELIEF_CAP_MONTHLY = 5_000.0

NSSF_TIER_I_LIMIT = 8_000.0
NSSF_TIER_II_LIMIT = 72_000.0
NSSF_RATE = 0.06

RENTAL_TAX_RATE = 0.075          # Monthly Rental Income (MRI) simplified rate on gross rent
TURNOVER_TAX_RATE = 0.03         # Turnover Tax (TOT) simplified rate on gross turnover

PENALTY_RATE_LATE_FILING = 0.05  # simplified illustrative rate
INTEREST_RATE_MONTHLY = 0.01     # simplified illustrative rate


@dataclass
class PAYEResult:
    gross_pay: float
    nssf_deduction: float
    taxable_pay: float
    tax_before_relief: float
    personal_relief: float
    insurance_relief: float
    paye_payable: float
    net_pay: float
    band_breakdown: List[dict]


def calculate_nssf(gross_pay: float) -> float:
    """Simplified NSSF Tier I + Tier II employee contribution."""
    tier_i = min(gross_pay, NSSF_TIER_I_LIMIT) * NSSF_RATE
    tier_ii_base = max(0.0, min(gross_pay, NSSF_TIER_II_LIMIT) - NSSF_TIER_I_LIMIT)
    tier_ii = tier_ii_base * NSSF_RATE
    return round(tier_i + tier_ii, 2)


def calculate_paye(
    gross_pay: float,
    insurance_premium: float = 0.0,
    other_deductions: float = 0.0,
    apply_nssf: bool = True,
) -> PAYEResult:
    """
    Calculate monthly PAYE using the standard band method.
    `other_deductions` covers items like mortgage interest relief inputs
    that reduce taxable pay before bands are applied, if provided by the user.
    """
    nssf = calculate_nssf(gross_pay) if apply_nssf else 0.0
    taxable_pay = max(0.0, gross_pay - nssf - other_deductions)

    remaining = taxable_pay
    lower = 0.0
    tax = 0.0
    breakdown = []
    for upper, rate in PAYE_BANDS:
        band_width = (upper - lower) if upper != float("inf") else remaining
        band_amount = min(remaining, band_width)
        if band_amount <= 0:
            lower = upper
            continue
        band_tax = round(band_amount * rate, 2)
        tax += band_tax
        breakdown.append({
            "band": f"Up to {upper:,.0f}" if upper != float("inf") else "Above 800,000",
            "rate": f"{rate * 100:.1f}%",
            "amount_in_band": round(band_amount, 2),
            "tax": band_tax,
        })
        remaining -= band_amount
        lower = upper
        if remaining <= 0:
            break

    insurance_relief = min(insurance_premium * INSURANCE_RELIEF_RATE, INSURANCE_RELIEF_CAP_MONTHLY)
    payable = max(0.0, tax - PERSONAL_RELIEF_MONTHLY - insurance_relief)
    net_pay = round(gross_pay - nssf - payable - other_deductions, 2)

    return PAYEResult(
        gross_pay=gross_pay,
        nssf_deduction=nssf,
        taxable_pay=round(taxable_pay, 2),
        tax_before_relief=round(tax, 2),
        personal_relief=PERSONAL_RELIEF_MONTHLY,
        insurance_relief=round(insurance_relief, 2),
        paye_payable=round(payable, 2),
        net_pay=net_pay,
        band_breakdown=breakdown,
    )


@dataclass
class RentalTaxResult:
    gross_rent_annual: float
    tax_rate: float
    tax_payable: float


def calculate_rental_tax(gross_rent_annual: float) -> RentalTaxResult:
    """Simplified Monthly Rental Income (residential) tax on gross rent."""
    tax = round(gross_rent_annual * RENTAL_TAX_RATE, 2)
    return RentalTaxResult(gross_rent_annual=gross_rent_annual, tax_rate=RENTAL_TAX_RATE, tax_payable=tax)


@dataclass
class BusinessTaxResult:
    turnover_annual: float
    income: float
    expenses: float
    net_profit: float
    turnover_tax_payable: float
    is_tot_eligible: bool


def calculate_business_tax(turnover_annual: float, income: float, expenses: float) -> BusinessTaxResult:
    """
    Simplified business tax estimate. Businesses with turnover between the
    TOT thresholds may qualify for Turnover Tax; larger businesses are
    subject to standard corporate/individual rates (not modelled here in
    detail -- flagged for accountant review).
    """
    net_profit = round(income - expenses, 2)
    is_tot_eligible = turnover_annual <= 25_000_000
    tot_payable = round(turnover_annual * TURNOVER_TAX_RATE, 2) if is_tot_eligible else 0.0
    return BusinessTaxResult(
        turnover_annual=turnover_annual, income=income, expenses=expenses,
        net_profit=net_profit, turnover_tax_payable=tot_payable, is_tot_eligible=is_tot_eligible,
    )


@dataclass
class PenaltyEstimate:
    principal_tax: float
    months_late: int
    penalty: float
    interest: float
    total_due: float


def estimate_penalty_and_interest(principal_tax: float, months_late: int) -> PenaltyEstimate:
    months_late = max(0, months_late)
    penalty = round(principal_tax * PENALTY_RATE_LATE_FILING, 2) if months_late > 0 else 0.0
    interest = round(principal_tax * INTEREST_RATE_MONTHLY * months_late, 2)
    return PenaltyEstimate(
        principal_tax=principal_tax, months_late=months_late,
        penalty=penalty, interest=interest, total_due=round(principal_tax + penalty + interest, 2),
    )
