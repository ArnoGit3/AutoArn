"""
ui/nil_return_screen.py

Interactive wizard for filing a NIL return: select/create taxpayer
profile, collect declaration details, validate, generate PDF, offer to
draft an email.
"""

from __future__ import annotations

import questionary
from rich.console import Console
from rich.panel import Panel

from database.repository import profile_repo
from security.validation import validate_tax_year
from tax.nil_return import NilReturnInput, process_nil_return
from ui.profile_screens import _select_profile, _create_profile

console = Console()


def file_nil_return() -> None:
    console.rule("[bold cyan]File NIL Return[/bold cyan]")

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

    while True:
        tax_year = questionary.text("Tax year (e.g. 2025):").ask()
        if tax_year is None:
            return
        ok, error = validate_tax_year(tax_year)
        if ok:
            break
        console.print(f"[red]{error}[/red]")

    reason = questionary.select(
        "Reason for NIL declaration:",
        choices=[
            "No income earned during the period",
            "Business dormant / not operational",
            "Between jobs / unemployed",
            "Other (specify)",
        ],
    ).ask()
    if reason is None:
        return
    if reason == "Other (specify)":
        reason = questionary.text("Please specify the reason:").ask() or "Not specified"

    data = NilReturnInput(
        full_name=profile["full_name"], kra_pin=profile["kra_pin"], tax_year=tax_year, declaration_reason=reason,
    )
    summary = process_nil_return(profile["id"], data)

    console.print(Panel(
        f"[bold green]NIL return prepared successfully.[/bold green]\n\n"
        f"Taxpayer: {summary['full_name']} ({summary['kra_pin']})\n"
        f"Tax Year: {summary['tax_year']}\n"
        f"PDF saved to: [cyan]{summary['pdf_path']}[/cyan]\n\n"
        f"[yellow]Remember: this is a preparation aid. Please review and file it "
        f"through the official KRA iTax portal.[/yellow]",
        title="NIL Return Ready", border_style="green",
    ))
    questionary.text("Press Enter to return to the main menu...").ask()
