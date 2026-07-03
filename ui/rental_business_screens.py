"""
ui/rental_business_screens.py

Interactive wizards for the Rental Income and Business Income modules.
"""

from __future__ import annotations

import questionary
from rich.console import Console
from rich.panel import Panel

from database.repository import profile_repo
from security.validation import validate_tax_year, validate_numeric, validate_kra_pin
from tax.rental_income import RentalProperty, RentalIncomeInput, process_rental_income
from tax.business_income import BusinessIncomeInput, process_business_income
from ui.profile_screens import _select_profile, _create_profile

console = Console()


def _require_profile() -> dict | None:
    profiles = profile_repo.list_all()
    if not profiles:
        console.print("[yellow]No taxpayer profiles exist yet. Let's create one first.[/yellow]")
        _create_profile()
        profiles = profile_repo.list_all()
        if not profiles:
            return None
    return _select_profile()


def _ask_numeric(label: str, allow_negative: bool = False) -> float | None:
    while True:
        raw = questionary.text(label).ask()
        if raw is None:
            return None
        ok, error = validate_numeric(raw, allow_negative=allow_negative)
        if ok:
            return float(raw.replace(",", ""))
        console.print(f"[red]{error}[/red]")


def _ask_tax_year() -> str | None:
    while True:
        tax_year = questionary.text("Tax year (e.g. 2025):").ask()
        if tax_year is None:
            return None
        ok, error = validate_tax_year(tax_year)
        if ok:
            return tax_year
        console.print(f"[red]{error}[/red]")


def rental_income_assistance() -> None:
    console.rule("[bold cyan]Rental Income Assistance[/bold cyan]")
    profile = _require_profile()
    if not profile:
        return

    tax_year = _ask_tax_year()
    if tax_year is None:
        return

    properties = []
    while True:
        address = questionary.text(f"Property #{len(properties) + 1} address (leave blank to finish):").ask()
        if not address:
            break
        rent = _ask_numeric("  Monthly rent (KES):")
        if rent is None:
            continue
        tenant = questionary.text("  Tenant name (optional):").ask() or ""
        properties.append(RentalProperty(address=address, monthly_rent=rent, tenant_name=tenant))
        another = questionary.confirm("Add another property?", default=False).ask()
        if not another:
            break

    if not properties:
        console.print("[yellow]No properties entered. Cancelled.[/yellow]")
        return

    data = RentalIncomeInput(
        full_name=profile["full_name"], kra_pin=profile["kra_pin"], tax_year=tax_year, properties=properties,
    )
    summary = process_rental_income(profile["id"], data)

    console.print(Panel(
        f"[bold green]Rental income computation ready.[/bold green]\n\n"
        f"Properties: {summary['property_count']}\n"
        f"Gross Annual Rent: KES {summary['gross_rent_annual']:,.2f}\n"
        f"Estimated Tax Payable: KES {summary['tax_payable']:,.2f}\n"
        f"PDF saved to: [cyan]{summary['pdf_path']}[/cyan]",
        title="Rental Income Ready", border_style="green",
    ))
    questionary.text("Press Enter to return to the main menu...").ask()


def business_income_assistance() -> None:
    console.rule("[bold cyan]Business Income Assistance[/bold cyan]")
    profile = _require_profile()
    if not profile:
        return

    business_name = questionary.text("Business name:").ask()
    if not business_name:
        return

    while True:
        business_pin = questionary.text("Business KRA PIN (or owner PIN if sole proprietor):").ask()
        if business_pin is None:
            return
        ok, error = validate_kra_pin(business_pin)
        if ok:
            break
        console.print(f"[red]{error}[/red]")

    registration_number = questionary.text("Business registration number (if applicable):").ask() or ""
    vat_registered = questionary.confirm("Is the business VAT registered?", default=False).ask()

    tax_year = _ask_tax_year()
    if tax_year is None:
        return

    income = _ask_numeric("Annual income (KES):")
    expenses = _ask_numeric("Annual expenses (KES):")
    turnover = _ask_numeric("Annual turnover (KES):")
    if income is None or expenses is None or turnover is None:
        console.print("[yellow]Cancelled.[/yellow]")
        return

    data = BusinessIncomeInput(
        owner_full_name=profile["full_name"], owner_kra_pin=profile["kra_pin"],
        business_name=business_name, business_pin=business_pin.upper(),
        registration_number=registration_number, tax_year=tax_year,
        annual_income=income, annual_expenses=expenses, annual_turnover=turnover,
        vat_registered=bool(vat_registered),
    )
    summary = process_business_income(profile["id"], data)

    console.print(Panel(
        f"[bold green]Business income computation ready.[/bold green]\n\n"
        f"Business: {summary['business_name']}\n"
        f"Net Profit: KES {summary['net_profit']:,.2f}\n"
        f"TOT Eligible: {'Yes' if summary['is_tot_eligible'] else 'No'}\n"
        f"Estimated TOT Payable: KES {summary['turnover_tax_payable']:,.2f}\n"
        f"PDF saved to: [cyan]{summary['pdf_path']}[/cyan]",
        title="Business Income Ready", border_style="green",
    ))
    questionary.text("Press Enter to return to the main menu...").ask()
