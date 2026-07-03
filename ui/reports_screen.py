"""
ui/reports_screen.py

Option 6: "Generate PDF Reports" -- browse previously generated returns
and letters for a profile, and view their PDF paths. Also offers a
consolidated "taxpayer report" PDF combining all of a profile's return
summaries.
"""

from __future__ import annotations

from pathlib import Path

import questionary
from rich.console import Console
from rich.table import Table

from config.settings import settings
from database.repository import profile_repo, return_repo, letter_repo
from pdf_engine.generator import PDFBuilder, PDFDocumentSpec, PDFSection
from security.validation import sanitize_filename
from ui.profile_screens import _select_profile

console = Console()


def _view_returns_for_profile() -> None:
    profile = _select_profile()
    if not profile:
        return
    returns = return_repo.list_for_profile(profile["id"])
    if not returns:
        console.print("[yellow]No returns generated for this profile yet.[/yellow]")
        return
    table = Table(title=f"Returns for {profile['full_name']}")
    table.add_column("Type")
    table.add_column("Tax Year")
    table.add_column("PDF Path")
    table.add_column("Created At")
    for r in returns:
        table.add_row(r["return_type"], r.get("tax_year", ""), r.get("pdf_path", ""), r["created_at"])
    console.print(table)


def _view_recent_letters() -> None:
    letters = letter_repo.list_recent(limit=20)
    if not letters:
        console.print("[yellow]No letters generated yet.[/yellow]")
        return
    table = Table(title="Recent Letters")
    table.add_column("Type")
    table.add_column("Reference")
    table.add_column("Status")
    table.add_column("PDF Path")
    for letter in letters:
        table.add_row(letter["letter_type"], letter.get("reference_number", ""), letter["status"], letter.get("pdf_path", ""))
    console.print(table)


def _generate_consolidated_report() -> None:
    profile = _select_profile()
    if not profile:
        return
    returns = return_repo.list_for_profile(profile["id"])
    if not returns:
        console.print("[yellow]No returns to consolidate for this profile.[/yellow]")
        return

    rows = [[r["return_type"], r.get("tax_year", ""), r["created_at"]] for r in returns]
    filename = sanitize_filename(f"Consolidated_Report_{profile['kra_pin']}.pdf")
    output_path = Path(settings.get("default_save_folder")) / filename

    spec = PDFDocumentSpec(
        title="Consolidated Taxpayer Report",
        output_path=output_path,
        subtitle=f"{profile['full_name']} -- KRA PIN {profile['kra_pin']}",
        sections=[
            PDFSection(
                heading="All Returns on Record",
                table_headers=["Return Type", "Tax Year", "Generated On"],
                table_rows=rows,
            ),
        ],
    )
    pdf_path = PDFBuilder().build(spec)
    console.print(f"[bold green]Consolidated report generated:[/bold green] {pdf_path}")


def generate_pdf_reports() -> None:
    while True:
        console.rule("[bold cyan]Generate PDF Reports[/bold cyan]")
        choice = questionary.select(
            "Choose an action:",
            choices=[
                "View returns for a profile",
                "View recent letters",
                "Generate consolidated taxpayer report",
                "Back to main menu",
            ],
        ).ask()
        if choice in (None, "Back to main menu"):
            return
        elif choice == "View returns for a profile":
            _view_returns_for_profile()
        elif choice == "View recent letters":
            _view_recent_letters()
        elif choice == "Generate consolidated taxpayer report":
            _generate_consolidated_report()
        questionary.text("\nPress Enter to continue...").ask()
