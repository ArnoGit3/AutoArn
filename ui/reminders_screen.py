"""
ui/reminders_screen.py

View pending reminders, mark them complete, generate the standard set for
a profile, and export to a calendar (.ics) file.
"""

from __future__ import annotations

from pathlib import Path

import questionary
from rich.console import Console
from rich.table import Table

from config.settings import settings
from database.repository import reminder_repo
from ui.profile_screens import _select_profile
from utils.reminders import generate_standard_deadline_reminders, export_reminders_to_ics

console = Console()


def _view_pending() -> None:
    reminders = reminder_repo.list_pending()
    if not reminders:
        console.print("[yellow]No pending reminders.[/yellow]")
        return
    table = Table(title="Pending Reminders")
    table.add_column("ID"); table.add_column("Title"); table.add_column("Due Date")
    for r in reminders:
        table.add_row(str(r["id"]), r["title"], r["due_date"])
    console.print(table)


def _mark_complete() -> None:
    reminders = reminder_repo.list_pending()
    if not reminders:
        console.print("[yellow]No pending reminders.[/yellow]")
        return
    choice = questionary.select(
        "Select a reminder to mark complete:",
        choices=[questionary.Choice(f"{r['title']} (due {r['due_date']})", value=r["id"]) for r in reminders],
    ).ask()
    if choice:
        reminder_repo.complete(choice)
        console.print("[green]Reminder marked complete.[/green]")


def _generate_standard() -> None:
    profile = _select_profile()
    if not profile:
        return
    ids = generate_standard_deadline_reminders(profile["id"], profile["full_name"])
    console.print(f"[green]Generated {len(ids)} standard reminders for {profile['full_name']}.[/green]")


def _export_calendar() -> None:
    out_path = Path(settings.get("default_save_folder")) / "arntech_reminders.ics"
    path = export_reminders_to_ics(out_path)
    console.print(f"[bold green]Exported reminders to:[/bold green] {path}")


def reminders_menu() -> None:
    while True:
        console.rule("[bold cyan]Reminders[/bold cyan]")
        choice = questionary.select(
            "Choose an action:",
            choices=[
                "View pending reminders",
                "Mark a reminder complete",
                "Generate standard deadline reminders for a profile",
                "Export reminders to calendar (.ics)",
                "Back to main menu",
            ],
        ).ask()
        if choice in (None, "Back to main menu"):
            return
        elif choice == "View pending reminders":
            _view_pending()
        elif choice == "Mark a reminder complete":
            _mark_complete()
        elif choice == "Generate standard deadline reminders for a profile":
            _generate_standard()
        elif choice == "Export reminders to calendar (.ics)":
            _export_calendar()
        questionary.text("\nPress Enter to continue...").ask()
