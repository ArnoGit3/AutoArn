"""
ui/email_screen.py

Email Centre: compose a new email (optionally attaching a previously
generated letter/return PDF), preview it, run the smart preflight check,
edit if needed, and send. Also shows recent email history.
"""

from __future__ import annotations

from pathlib import Path

import questionary
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from database.repository import profile_repo, email_repo
from email_engine.composer import compose_email, preflight_check
from email_engine.smtp_client import send_email, test_smtp_connection, SMTPConfigError, SMTPSendError
from ui.profile_screens import _select_profile

console = Console()


def _test_connection() -> None:
    console.print("[cyan]Testing SMTP connection...[/cyan]")
    ok, message = test_smtp_connection()
    style = "green" if ok else "red"
    console.print(f"[{style}]{message}[/{style}]")
    questionary.text("Press Enter to continue...").ask()


def _compose_and_send() -> None:
    console.rule("[bold cyan]Compose Email[/bold cyan]")
    profile = _select_profile()
    if not profile:
        return

    recipient = questionary.text("Recipient email address:", default="callcentre@kra.go.ke").ask()
    if not recipient:
        return
    subject = questionary.text("Subject:").ask()
    if not subject:
        return
    opening = questionary.text("Opening line (e.g. 'I am writing to...'):").ask() or ""
    body = questionary.text("Main message body:", multiline=True).ask() or ""
    reference_number = questionary.text("Reference number (optional):").ask() or ""

    attachments: list[Path] = []
    while True:
        add_more = questionary.confirm(
            "Attach a file?" if not attachments else "Attach another file?", default=bool(not attachments)
        ).ask()
        if not add_more:
            break
        path_str = questionary.text("File path to attach:").ask()
        if path_str and Path(path_str).expanduser().exists():
            attachments.append(Path(path_str).expanduser())
        elif path_str:
            console.print("[red]File not found -- skipped.[/red]")

    draft = compose_email(
        recipient=recipient, recipient_name="KRA Support", sender_name=profile["full_name"],
        sender_pin=profile["kra_pin"], subject=subject, opening=opening, body=body,
        reference_number=reference_number, attachments=attachments,
    )

    console.print(Panel(f"[bold]Subject:[/bold] {draft.subject}\n\n{draft.body}", title="Email Preview", border_style="cyan"))

    result = preflight_check(draft)
    if not result.ok:
        console.print("[yellow]Preflight check found the following issues:[/yellow]")
        for w in result.warnings:
            console.print(f"  [yellow]- {w}[/yellow]")
        proceed = questionary.confirm("Send anyway?", default=False).ask()
        if not proceed:
            console.print("[yellow]Email not sent.[/yellow]")
            questionary.text("Press Enter to continue...").ask()
            return

    confirmed = questionary.confirm("Send this email now?", default=True).ask()
    if not confirmed:
        console.print("[yellow]Email not sent (saved as draft in history).[/yellow]")
        return

    try:
        result = send_email(draft.recipient, draft.subject, draft.body, draft.attachments, profile["id"])
        console.print(f"[bold green]Email sent successfully (ID {result['email_id']}).[/bold green]")
    except SMTPConfigError as exc:
        console.print(f"[red]{exc}[/red]")
    except SMTPSendError as exc:
        console.print(f"[red]Failed to send: {exc}[/red]")

    questionary.text("Press Enter to continue...").ask()


def _view_email_history() -> None:
    emails = email_repo.list_recent(limit=20)
    if not emails:
        console.print("[yellow]No emails drafted or sent yet.[/yellow]")
        questionary.text("Press Enter to continue...").ask()
        return
    table = Table(title="Recent Emails")
    table.add_column("ID")
    table.add_column("Recipient")
    table.add_column("Subject")
    table.add_column("Status")
    table.add_column("Created At")
    for e in emails:
        status_style = {"SENT": "green", "DRAFT": "yellow", "FAILED": "red"}.get(e["status"], "white")
        table.add_row(str(e["id"]), e["recipient"], e.get("subject", ""), f"[{status_style}]{e['status']}[/{status_style}]", e["created_at"])
    console.print(table)
    questionary.text("Press Enter to continue...").ask()


def email_centre_menu() -> None:
    while True:
        console.rule("[bold cyan]Email Centre[/bold cyan]")
        choice = questionary.select(
            "Choose an action:",
            choices=["Compose & send email", "Test SMTP connection", "View email history", "Back to main menu"],
        ).ask()
        if choice in (None, "Back to main menu"):
            return
        elif choice == "Compose & send email":
            _compose_and_send()
        elif choice == "Test SMTP connection":
            _test_connection()
        elif choice == "View email history":
            _view_email_history()
