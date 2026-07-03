"""
ui/backup_screen.py

Options 13/14: Backup Database and Restore Database.
"""

from __future__ import annotations

import questionary
from rich.console import Console
from rich.table import Table

from utils.backup_manager import create_backup, list_backups, restore_backup

console = Console()


def backup_database() -> None:
    console.rule("[bold cyan]Backup Database[/bold cyan]")
    include_vault = questionary.confirm("Include the encrypted document vault in this backup?", default=True).ask()
    console.print("[cyan]Creating backup...[/cyan]")
    path = create_backup(include_vault=bool(include_vault))
    console.print(f"[bold green]Backup created:[/bold green] {path}")
    questionary.text("Press Enter to continue...").ask()


def restore_database() -> None:
    console.rule("[bold cyan]Restore Database[/bold cyan]")
    backups = list_backups()
    if not backups:
        console.print("[yellow]No backups found.[/yellow]")
        questionary.text("Press Enter to continue...").ask()
        return

    table = Table(title="Available Backups")
    table.add_column("#")
    table.add_column("File")
    for i, b in enumerate(backups, start=1):
        table.add_row(str(i), b.name)
    console.print(table)

    choice = questionary.select(
        "Select a backup to restore:",
        choices=[questionary.Choice(b.name, value=b) for b in backups] + [questionary.Choice("Cancel", value=None)],
    ).ask()
    if not choice:
        return

    confirm = questionary.confirm(
        "[!] This will OVERWRITE your current database, encryption key, and vault. This cannot be undone. Continue?",
        default=False,
    ).ask()
    if not confirm:
        console.print("[yellow]Restore cancelled.[/yellow]")
        return

    restore_backup(choice)
    console.print("[bold green]Restore complete. Please restart the application.[/bold green]")
    questionary.text("Press Enter to continue...").ask()
