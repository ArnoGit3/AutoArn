"""
ui/dashboard_screen.py

Client dashboard: registered profiles, recent reports/letters/emails,
pending reminders, recently uploaded documents, tax years handled, and
overall statistics.
"""

from __future__ import annotations

import questionary
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from database.repository import (
    profile_repo, return_repo, letter_repo, email_repo, reminder_repo, database,
)

console = Console()


def _count(table: str) -> int:
    with database.connect() as conn:
        row = conn.execute(f"SELECT COUNT(*) as c FROM {table}").fetchone()
    return row["c"] if row else 0


def show_dashboard() -> None:
    console.rule("[bold cyan]Client Dashboard[/bold cyan]")

    profiles = profile_repo.list_all()
    letters = letter_repo.list_recent(limit=5)
    emails = email_repo.list_recent(limit=5)
    reminders = reminder_repo.list_pending()

    stats = Table(title="Overview")
    stats.add_column("Metric")
    stats.add_column("Count", justify="right")
    stats.add_row("Registered Taxpayer Profiles", str(len(profiles)))
    stats.add_row("Total Returns Generated", str(_count("returns")))
    stats.add_row("Total Letters Generated", str(_count("letters")))
    stats.add_row("Total Emails Sent/Drafted", str(_count("emails")))
    stats.add_row("Documents in Vault", str(_count("documents")))
    stats.add_row("Pending Reminders", str(len(reminders)))
    console.print(stats)

    if letters:
        t = Table(title="Recent Letters")
        t.add_column("Type"); t.add_column("Reference"); t.add_column("Status")
        for letter in letters:
            t.add_row(letter["letter_type"], letter.get("reference_number", ""), letter["status"])
        console.print(t)

    if emails:
        t = Table(title="Recent Emails")
        t.add_column("Recipient"); t.add_column("Subject"); t.add_column("Status")
        for e in emails:
            t.add_row(e["recipient"], e.get("subject", ""), e["status"])
        console.print(t)

    if reminders:
        t = Table(title="Pending Reminders")
        t.add_column("Title"); t.add_column("Due Date")
        for r in reminders[:10]:
            t.add_row(r["title"], r["due_date"])
        console.print(t)
    else:
        console.print(Panel("No pending reminders.", border_style="green"))

    tax_years = set()
    for p in profiles:
        for r in return_repo.list_for_profile(p["id"]):
            if r.get("tax_year"):
                tax_years.add(r["tax_year"])
    if tax_years:
        console.print(f"[bold]Tax years handled:[/bold] {', '.join(sorted(tax_years))}")

    questionary.text("\nPress Enter to return to the main menu...").ask()
