"""
ui/tax_computation_screen.py

Option 5: "Generate Tax Computation" -- a standalone calculator hub that
doesn't require creating a full return, useful for quick what-if
computations (PAYE, rental, business/TOT, penalty & interest estimates).
"""

from __future__ import annotations

import questionary
from rich.console import Console
from rich.table import Table

from security.validation import validate_numeric
from tax.calculations import calculate_paye, calculate_rental_tax, calculate_business_tax, estimate_penalty_and_interest

console = Console()


def _ask_number(label: str) -> float | None:
    while True:
        raw = questionary.text(label).ask()
        if raw is None:
            return None
        ok, error = validate_numeric(raw)
        if ok:
            return float(raw.replace(",", ""))
        console.print(f"[red]{error}[/red]")


def _paye_calculator() -> None:
    gross = _ask_number("Monthly gross pay (KES):")
    if gross is None:
        return
    insurance = _ask_number("Monthly insurance premium (KES, 0 if none):") or 0.0
    result = calculate_paye(gross_pay=gross, insurance_premium=insurance)

    table = Table(title="PAYE Computation")
    table.add_column("Item")
    table.add_column("Amount (KES)")
    table.add_row("Gross Pay", f"{result.gross_pay:,.2f}")
    table.add_row("NSSF Deduction", f"{result.nssf_deduction:,.2f}")
    table.add_row("Taxable Pay", f"{result.taxable_pay:,.2f}")
    table.add_row("Tax Before Relief", f"{result.tax_before_relief:,.2f}")
    table.add_row("Personal Relief", f"{result.personal_relief:,.2f}")
    table.add_row("Insurance Relief", f"{result.insurance_relief:,.2f}")
    table.add_row("PAYE Payable", f"[bold]{result.paye_payable:,.2f}[/bold]")
    table.add_row("Net Pay", f"[bold green]{result.net_pay:,.2f}[/bold green]")
    console.print(table)


def _rental_calculator() -> None:
    annual_rent = _ask_number("Gross annual rent (KES):")
    if annual_rent is None:
        return
    result = calculate_rental_tax(annual_rent)
    console.print(f"[bold]Estimated Rental Tax Payable:[/bold] KES {result.tax_payable:,.2f} (rate {result.tax_rate*100:.1f}%)")


def _business_calculator() -> None:
    turnover = _ask_number("Annual turnover (KES):")
    income = _ask_number("Annual income (KES):")
    expenses = _ask_number("Annual expenses (KES):")
    if None in (turnover, income, expenses):
        return
    result = calculate_business_tax(turnover, income, expenses)
    console.print(f"Net Profit: KES {result.net_profit:,.2f}")
    console.print(f"TOT Eligible: {'Yes' if result.is_tot_eligible else 'No'}")
    console.print(f"Estimated TOT Payable: KES {result.turnover_tax_payable:,.2f}")


def _penalty_calculator() -> None:
    principal = _ask_number("Principal tax amount (KES):")
    if principal is None:
        return
    months_raw = questionary.text("Months late:").ask()
    months_late = int(months_raw) if months_raw and months_raw.isdigit() else 0
    result = estimate_penalty_and_interest(principal, months_late)
    console.print(f"Penalty: KES {result.penalty:,.2f}   Interest: KES {result.interest:,.2f}   Total Due: KES {result.total_due:,.2f}")


def generate_tax_computation() -> None:
    while True:
        console.rule("[bold cyan]Generate Tax Computation[/bold cyan]")
        choice = questionary.select(
            "Which computation would you like to run?",
            choices=[
                "PAYE (Employment) Calculator",
                "Rental Income Calculator",
                "Business / Turnover Tax Calculator",
                "Penalty & Interest Estimator",
                "Back to main menu",
            ],
        ).ask()
        if choice in (None, "Back to main menu"):
            return
        elif choice == "PAYE (Employment) Calculator":
            _paye_calculator()
        elif choice == "Rental Income Calculator":
            _rental_calculator()
        elif choice == "Business / Turnover Tax Calculator":
            _business_calculator()
        elif choice == "Penalty & Interest Estimator":
            _penalty_calculator()
        questionary.text("\nPress Enter to continue...").ask()
