"""
ui/settings_screen.py

Settings menu: SMTP/email configuration, default save folder, PDF logo
path, theme/colour mode, and auto-backup preferences.
"""

from __future__ import annotations

from pathlib import Path

import questionary
from rich.console import Console
from rich.table import Table

from config.settings import settings
from email_engine.smtp_client import save_smtp_config, test_smtp_connection
from security.validation import validate_email

console = Console()


def _configure_smtp() -> None:
    console.rule("[bold cyan]Email (SMTP) Configuration[/bold cyan]")
    console.print(
        "[dim]Tip: for Gmail, use an App Password (not your normal password). "
        "Generate one at https://myaccount.google.com/apppasswords[/dim]\n"
    )
    while True:
        username = questionary.text("Gmail address:", default=settings.get("smtp.username", "")).ask()
        if username is None:
            return
        ok, error = validate_email(username)
        if ok:
            break
        console.print(f"[red]{error}[/red]")

    app_password = questionary.password("Gmail App Password:").ask()
    if not app_password:
        console.print("[yellow]Cancelled -- no password entered.[/yellow]")
        return

    save_smtp_config(username=username, app_password=app_password)
    console.print("[green]SMTP settings saved (password stored encrypted).[/green]")

    test_now = questionary.confirm("Test the connection now?", default=True).ask()
    if test_now:
        ok, message = test_smtp_connection()
        console.print(f"[{'green' if ok else 'red'}]{message}[/{'green' if ok else 'red'}]")
    questionary.text("Press Enter to continue...").ask()


def _configure_save_folder() -> None:
    current = settings.get("default_save_folder")
    new_path = questionary.text(f"Default save folder [{current}]:").ask()
    if new_path:
        Path(new_path).expanduser().mkdir(parents=True, exist_ok=True)
        settings.set("default_save_folder", str(Path(new_path).expanduser()))
        settings.save()
        console.print("[green]Save folder updated.[/green]")


def _configure_pdf_logo() -> None:
    current = settings.get("pdf_logo_path", "")
    new_path = questionary.text(f"Path to PDF logo image [{current}]:").ask()
    if new_path:
        settings.set("pdf_logo_path", new_path)
        settings.save()
        console.print("[green]PDF logo path updated.[/green]")


def _configure_theme() -> None:
    theme = questionary.select("Theme:", choices=["dark", "light"], default=settings.get("theme", "dark")).ask()
    if theme:
        settings.set("theme", theme)
    high_contrast = questionary.confirm("Enable high-contrast mode?", default=settings.get("high_contrast", False)).ask()
    settings.set("high_contrast", bool(high_contrast))
    large_text = questionary.confirm("Enable large-text mode?", default=settings.get("large_text", False)).ask()
    settings.set("large_text", bool(large_text))
    settings.save()
    console.print("[green]Display preferences updated.[/green]")


def _configure_backup() -> None:
    auto_backup = questionary.confirm("Enable automatic backups?", default=settings.get("auto_backup", True)).ask()
    settings.set("auto_backup", bool(auto_backup))
    if auto_backup:
        hours = questionary.text("Backup interval (hours):", default=str(settings.get("auto_backup_interval_hours", 24))).ask()
        if hours and hours.isdigit():
            settings.set("auto_backup_interval_hours", int(hours))
    settings.save()
    console.print("[green]Backup preferences updated.[/green]")


def _view_current_settings() -> None:
    table = Table(title="Current Settings")
    table.add_column("Key")
    table.add_column("Value")
    for key in ("theme", "high_contrast", "large_text", "default_save_folder", "pdf_logo_path",
                "auto_backup", "auto_backup_interval_hours", "smtp.username", "smtp.host"):
        table.add_row(key, str(settings.get(key)))
    console.print(table)
    questionary.text("Press Enter to continue...").ask()


def settings_menu() -> None:
    while True:
        console.rule("[bold cyan]Settings[/bold cyan]")
        choice = questionary.select(
            "Choose a setting to configure:",
            choices=[
                "Email (SMTP) configuration",
                "Default save folder",
                "PDF logo path",
                "Theme / accessibility",
                "Auto-backup preferences",
                "View current settings",
                "Back to main menu",
            ],
        ).ask()
        if choice in (None, "Back to main menu"):
            return
        elif choice == "Email (SMTP) configuration":
            _configure_smtp()
        elif choice == "Default save folder":
            _configure_save_folder()
        elif choice == "PDF logo path":
            _configure_pdf_logo()
        elif choice == "Theme / accessibility":
            _configure_theme()
        elif choice == "Auto-backup preferences":
            _configure_backup()
        elif choice == "View current settings":
            _view_current_settings()
