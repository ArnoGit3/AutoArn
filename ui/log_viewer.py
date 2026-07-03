"""
ui/log_viewer.py

Lets the user browse recent application logs and the audit trail from
within the app itself, without needing to open files manually.
"""

from __future__ import annotations

from pathlib import Path

import questionary
from rich.console import Console
from rich.table import Table

from config.settings import LOG_DIR
from database.repository import audit_repo

console = Console()

_GENERAL_LOG = LOG_DIR / "arntech.log"
_ERROR_LOG = LOG_DIR / "errors.log"


def _tail(path: Path, n: int = 40) -> list[str]:
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        lines = fh.readlines()
    return lines[-n:]


def _view_audit_trail() -> None:
    entries = audit_repo.list_recent(limit=50)
    if not entries:
        console.print("[yellow]No audit entries recorded yet.[/yellow]")
        return
    table = Table(title="Audit Trail (most recent 50)")
    table.add_column("Timestamp")
    table.add_column("User")
    table.add_column("Operation")
    table.add_column("Status")
    table.add_column("Detail", overflow="fold")
    for e in entries:
        status_style = {"SUCCESS": "green", "WARNING": "yellow", "ERROR": "red"}.get(e["status"], "white")
        table.add_row(
            e["timestamp"], e.get("username", "") or "-", e["operation"],
            f"[{status_style}]{e['status']}[/{status_style}]", e.get("detail", "") or "",
        )
    console.print(table)


def _view_file_log(path: Path, title: str) -> None:
    lines = _tail(path)
    if not lines:
        console.print(f"[yellow]{title} is empty or has not been created yet.[/yellow]")
        return
    console.rule(f"[bold]{title} (last {len(lines)} lines)[/bold]")
    for line in lines:
        style = "white"
        if "ERROR" in line:
            style = "red"
        elif "WARNING" in line:
            style = "yellow"
        console.print(line.rstrip(), style=style)


def view_logs() -> None:
    while True:
        console.rule("[bold cyan]View Logs[/bold cyan]")
        choice = questionary.select(
            "Which log would you like to view?",
            choices=[
                "Application log",
                "Error log",
                "Audit trail (database)",
                "Back to main menu",
            ],
        ).ask()

        if choice in (None, "Back to main menu"):
            return
        elif choice == "Application log":
            _view_file_log(_GENERAL_LOG, "Application Log")
        elif choice == "Error log":
            _view_file_log(_ERROR_LOG, "Error Log")
        elif choice == "Audit trail (database)":
            _view_audit_trail()

        questionary.text("\nPress Enter to continue...").ask()
