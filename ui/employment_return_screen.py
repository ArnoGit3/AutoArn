"""
ui/employment_return_screen.py

Interactive wizard for filing an Employment (P9) return via manual entry,
PDF import, or Excel import.
"""

from __future__ import annotations

from pathlib import Path

import questionary
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from database.repository import profile_repo
from security.validation import validate_tax_year, validate_numeric
from tax.employment_return import (
    MONTHS, build_manual_p9, import_p9_from_pdf, import_p9_from_excel, process_employment_return,
)
from ui.profile_screens import _select_profile, _create_profile

console = Console()


def _collect_manual_monthly_values(label: str) -> list[float]:
    values = []
    console.print(f"[cyan]Enter {label} for each month (numbers only, e.g. 80000):[/cyan]")
    for month in MONTHS:
        while True:
            raw = questionary.text(f"  {month}:", default="0").ask()
            if raw is None:
                raise KeyboardInterrupt
            ok, error = validate_numeric(raw)
            if ok:
                values.append(float(raw.replace(",", "")))
                break
            console.print(f"  [red]{error}[/red]")
    return values


def _manual_entry_flow(profile: dict, tax_year: str, employer_name: str) -> None:
    try:
        gross_pay = _collect_manual_monthly_values("gross pay")
        add_insurance = questionary.confirm(
            "Do you want to enter monthly insurance premiums for relief?", default=False
        ).ask()
        insurance = _collect_manual_monthly_values("insurance premium") if add_insurance else [0.0] * 12
    except KeyboardInterrupt:
        console.print("[yellow]Cancelled.[/yellow]")
        return

    p9 = build_manual_p9(profile["full_name"], profile["kra_pin"], employer_name, tax_year, gross_pay, insurance)
    _finalize(profile, p9)


def _pdf_import_flow(profile: dict, tax_year: str, employer_name: str) -> None:
    path_str = questionary.text("Path to the P9 PDF file:").ask()
    if not path_str:
        return
    path = Path(path_str).expanduser()
    if not path.exists():
        console.print(f"[red]File not found: {path}[/red]")
        return

    console.print("[cyan]Extracting figures from PDF (best-effort)...[/cyan]")
    p9 = import_p9_from_pdf(path, profile["full_name"], profile["kra_pin"], employer_name, tax_year)

    console.print("[yellow]Please review the extracted monthly gross pay figures below.[/yellow]")
    table = Table(title="Extracted Gross Pay")
    table.add_column("Month")
    table.add_column("Gross Pay")
    for m, v in zip(MONTHS, p9.monthly_gross_pay):
        table.add_row(m, f"{v:,.2f}")
    console.print(table)

    correct = questionary.confirm(
        "Do the figures look correct? (No = enter them manually instead)", default=True
    ).ask()
    if not correct:
        _manual_entry_flow(profile, tax_year, employer_name)
        return

    _finalize(profile, p9)


def _excel_import_flow(profile: dict, tax_year: str, employer_name: str) -> None:
    path_str = questionary.text("Path to the Excel (.xlsx) P9 file:").ask()
    if not path_str:
        return
    path = Path(path_str).expanduser()
    if not path.exists():
        console.print(f"[red]File not found: {path}[/red]")
        return
    try:
        p9 = import_p9_from_excel(path, profile["full_name"], profile["kra_pin"], employer_name, tax_year)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        return
    _finalize(profile, p9)


def _finalize(profile: dict, p9) -> None:
    result = process_employment_return(profile["id"], p9)
    console.print(Panel(
        f"[bold green]Employment return prepared successfully.[/bold green]\n\n"
        f"Taxpayer: {p9.full_name} ({p9.kra_pin})\n"
        f"Employer: {p9.employer_name}\n"
        f"Tax Year: {p9.tax_year}\n"
        f"Annual Gross Pay: KES {p9.annual_gross_pay:,.2f}\n"
        f"Annual PAYE Payable: KES {result.annual_paye_payable:,.2f}\n"
        f"Annual Net Pay: KES {result.annual_net_pay:,.2f}\n\n"
        f"[yellow]This is a preparation aid -- verify against your official P9 before filing "
        f"through the KRA iTax portal.[/yellow]",
        title="Employment Return Ready", border_style="green",
    ))
    questionary.text("Press Enter to return to the main menu...").ask()


def file_employment_return() -> None:
    console.rule("[bold cyan]File Employment Return (P9)[/bold cyan]")

    profiles = profile_repo.list_all()
    if not profiles:
        console.print("[yellow]No taxpayer profiles exist yet. Let's create one first.[/yellow]")
        _create_profile()
        profiles = profile_repo.list_all()
        if not profiles:
            return

    profile = _select_profile()
    if not profile:
        return

    employer_name = questionary.text("Employer name:", default=profile.get("employer", "")).ask()
    if employer_name is None:
        return

    while True:
        tax_year = questionary.text("Tax year (e.g. 2025):").ask()
        if tax_year is None:
            return
        ok, error = validate_tax_year(tax_year)
        if ok:
            break
        console.print(f"[red]{error}[/red]")

    method = questionary.select(
        "How would you like to provide P9 data?",
        choices=["Manual entry", "Import from P9 PDF", "Import from Excel"],
    ).ask()

    if method == "Manual entry":
        _manual_entry_flow(profile, tax_year, employer_name)
    elif method == "Import from P9 PDF":
        _pdf_import_flow(profile, tax_year, employer_name)
    elif method == "Import from Excel":
        _excel_import_flow(profile, tax_year, employer_name)
