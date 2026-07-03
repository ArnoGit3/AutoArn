"""
ui/accountant_mode_screen.py

Accountant Mode: bulk operations for users managing multiple taxpayer
clients -- bulk profile import from CSV, bulk NIL return generation
across selected clients, client search/filter/archive.
"""

from __future__ import annotations

import csv
from pathlib import Path

import questionary
from rich.console import Console
from rich.table import Table

from database.repository import profile_repo, TaxpayerProfile
from security.validation import validate_kra_pin
from tax.nil_return import NilReturnInput, process_nil_return

console = Console()


def _bulk_import_profiles() -> None:
    console.rule("[bold cyan]Bulk Profile Import (CSV)[/bold cyan]")
    console.print(
        "[dim]Expected CSV columns: full_name, kra_pin, national_id, phone, email, county, "
        "address, employer[/dim]\n"
    )
    path_str = questionary.text("Path to CSV file:").ask()
    if not path_str:
        return
    path = Path(path_str).expanduser()
    if not path.exists():
        console.print(f"[red]File not found: {path}[/red]")
        return

    created, skipped = 0, 0
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            pin = (row.get("kra_pin") or "").strip()
            ok, _ = validate_kra_pin(pin)
            if not ok or not row.get("full_name"):
                skipped += 1
                continue
            try:
                profile_repo.create(TaxpayerProfile(
                    id=None, full_name=row["full_name"].strip(), kra_pin=pin,
                    national_id=row.get("national_id", ""), phone=row.get("phone", ""),
                    email=row.get("email", ""), county=row.get("county", ""),
                    address=row.get("address", ""), employer=row.get("employer", ""),
                ))
                created += 1
            except ValueError:
                skipped += 1

    console.print(f"[bold green]Import complete.[/bold green] Created: {created}, Skipped: {skipped}")
    questionary.text("Press Enter to continue...").ask()


def _bulk_nil_filing() -> None:
    console.rule("[bold cyan]Bulk NIL Return Generation[/bold cyan]")
    profiles = profile_repo.list_all()
    if not profiles:
        console.print("[yellow]No profiles available.[/yellow]")
        return

    choices = [questionary.Choice(f"{p['full_name']} ({p['kra_pin']})", value=p["id"]) for p in profiles]
    selected_ids = questionary.checkbox("Select clients to file NIL returns for:", choices=choices).ask()
    if not selected_ids:
        return

    tax_year = questionary.text("Tax year (applies to all selected):").ask()
    if not tax_year:
        return
    reason = questionary.text("Declaration reason (applies to all selected):", default="No income earned during the period").ask()

    results = []
    for pid in selected_ids:
        profile = profile_repo.find_by_id(pid)
        if not profile:
            continue
        data = NilReturnInput(full_name=profile["full_name"], kra_pin=profile["kra_pin"], tax_year=tax_year, declaration_reason=reason)
        summary = process_nil_return(pid, data)
        results.append((profile["full_name"], summary["pdf_path"]))

    table = Table(title="Bulk NIL Filing Results")
    table.add_column("Client")
    table.add_column("PDF Path")
    for name, path in results:
        table.add_row(name, path)
    console.print(table)
    questionary.text("Press Enter to continue...").ask()


def _client_filter() -> None:
    console.rule("[bold cyan]Client Filter[/bold cyan]")
    county = questionary.text("Filter by county (blank for all):").ask() or ""
    profiles = profile_repo.list_all()
    if county:
        profiles = [p for p in profiles if county.lower() in (p.get("county") or "").lower()]

    if not profiles:
        console.print("[yellow]No matching clients.[/yellow]")
        return
    table = Table(title=f"Clients{' in ' + county if county else ''}")
    table.add_column("Name"); table.add_column("PIN"); table.add_column("County")
    for p in profiles:
        table.add_row(p["full_name"], p["kra_pin"], p.get("county", ""))
    console.print(table)
    questionary.text("Press Enter to continue...").ask()


def accountant_mode_menu() -> None:
    while True:
        console.rule("[bold cyan]Accountant Mode[/bold cyan]")
        choice = questionary.select(
            "Choose a bulk operation:",
            choices=[
                "Bulk import clients (CSV)",
                "Bulk NIL return generation",
                "Filter / search clients",
                "Back to main menu",
            ],
        ).ask()
        if choice in (None, "Back to main menu"):
            return
        elif choice == "Bulk import clients (CSV)":
            _bulk_import_profiles()
        elif choice == "Bulk NIL return generation":
            _bulk_nil_filing()
        elif choice == "Filter / search clients":
            _client_filter()
