"""
ui/profile_screens.py

Interactive screens for managing taxpayer profiles: create, search, edit,
archive, delete, and export. This is the first fully wired feature module,
demonstrating the pattern later modules (NIL returns, employment returns,
etc.) will follow: UI layer -> validation -> repository -> audit log.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import questionary
from rich.console import Console
from rich.table import Table

from config.settings import settings
from database.repository import TaxpayerProfile, profile_repo
from security.validation import (
    validate_kra_pin,
    validate_national_id,
    validate_phone,
    validate_email,
)
from utils.logger import log, audit_event

console = Console()


def _prompt_validated(label: str, validator, default: str = "", allow_blank: bool = False) -> str:
    while True:
        value = questionary.text(label, default=default).ask()
        if value is None:
            raise KeyboardInterrupt
        if allow_blank and not value.strip():
            return ""
        ok, error = validator(value)
        if ok:
            return value.strip()
        console.print(f"[red]{error}[/red]")


def _create_profile() -> None:
    console.rule("[bold cyan]New Taxpayer Profile[/bold cyan]")
    try:
        full_name = questionary.text("Full name:").ask()
        if not full_name:
            console.print("[yellow]Cancelled.[/yellow]")
            return
        kra_pin = _prompt_validated("KRA PIN (e.g. A012345678Z):", validate_kra_pin)
        national_id = _prompt_validated("National ID:", validate_national_id, allow_blank=True)
        phone = _prompt_validated("Phone number:", validate_phone, allow_blank=True)
        email = _prompt_validated("Email address:", validate_email, allow_blank=True)
        county = questionary.text("County:").ask() or ""
        address = questionary.text("Address:").ask() or ""
        employer = questionary.text("Employer (if any):").ask() or ""
    except KeyboardInterrupt:
        console.print("[yellow]Cancelled.[/yellow]")
        return

    profile = TaxpayerProfile(
        id=None, full_name=full_name, kra_pin=kra_pin, national_id=national_id,
        phone=phone, email=email, county=county, address=address, employer=employer,
    )
    try:
        new_id = profile_repo.create(profile)
        console.print(f"[bold green]Profile created successfully (ID {new_id}).[/bold green]")
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")


def _render_profiles_table(profiles: list[dict]) -> None:
    table = Table(title="Taxpayer Profiles", show_lines=False)
    table.add_column("ID", justify="right")
    table.add_column("Full Name")
    table.add_column("KRA PIN")
    table.add_column("Phone")
    table.add_column("Email")
    table.add_column("County")
    for p in profiles:
        table.add_row(str(p["id"]), p["full_name"], p["kra_pin"], p.get("phone", ""), p.get("email", ""), p.get("county", ""))
    console.print(table)


def _search_profiles() -> None:
    query = questionary.text("Search by name, PIN, or employer:").ask()
    if query is None:
        return
    results = profile_repo.search(query)
    if not results:
        console.print("[yellow]No matching profiles found.[/yellow]")
        return
    _render_profiles_table(results)


def _list_profiles() -> list[dict]:
    profiles = profile_repo.list_all()
    if profiles:
        _render_profiles_table(profiles)
    else:
        console.print("[yellow]No taxpayer profiles registered yet.[/yellow]")
    return profiles


def _select_profile() -> dict | None:
    profiles = profile_repo.list_all()
    if not profiles:
        console.print("[yellow]No profiles available.[/yellow]")
        return None
    choices = [questionary.Choice(f"{p['full_name']} ({p['kra_pin']})", value=p["id"]) for p in profiles]
    selected_id = questionary.select("Select a profile:", choices=choices).ask()
    if selected_id is None:
        return None
    return profile_repo.find_by_id(selected_id)


def _edit_profile() -> None:
    profile = _select_profile()
    if not profile:
        return
    console.print(f"[cyan]Editing {profile['full_name']} -- leave blank to keep current value.[/cyan]")
    updates = {}
    for field_name, validator in (
        ("phone", validate_phone), ("email", validate_email), ("national_id", validate_national_id),
    ):
        new_val = questionary.text(f"{field_name} [{profile.get(field_name, '')}]:").ask()
        if new_val:
            ok, error = validator(new_val)
            if not ok:
                console.print(f"[red]{error} -- field skipped.[/red]")
                continue
            updates[field_name] = new_val
    for field_name in ("county", "address", "employer", "notes"):
        new_val = questionary.text(f"{field_name} [{profile.get(field_name, '')}]:").ask()
        if new_val:
            updates[field_name] = new_val

    if updates:
        profile_repo.update(profile["id"], updates)
        console.print("[bold green]Profile updated.[/bold green]")
    else:
        console.print("[yellow]No changes made.[/yellow]")


def _archive_or_delete_profile() -> None:
    profile = _select_profile()
    if not profile:
        return
    action = questionary.select(
        f"What would you like to do with {profile['full_name']}?",
        choices=["Archive", "Delete permanently", "Cancel"],
    ).ask()
    if action == "Archive":
        profile_repo.archive(profile["id"])
        console.print("[green]Profile archived.[/green]")
    elif action == "Delete permanently":
        confirm = questionary.confirm(
            "This cannot be undone and will delete all linked documents/returns. Continue?", default=False
        ).ask()
        if confirm:
            profile_repo.delete(profile["id"])
            console.print("[red]Profile permanently deleted.[/red]")


def _export_profiles() -> None:
    profiles = profile_repo.list_all(include_archived=True)
    if not profiles:
        console.print("[yellow]Nothing to export.[/yellow]")
        return
    fmt = questionary.select("Export format:", choices=["CSV", "JSON"]).ask()
    out_dir = Path(settings.get("default_save_folder"))
    out_dir.mkdir(parents=True, exist_ok=True)

    if fmt == "CSV":
        out_path = out_dir / "taxpayer_profiles_export.csv"
        with open(out_path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(profiles[0].keys()))
            writer.writeheader()
            writer.writerows(profiles)
    else:
        out_path = out_dir / "taxpayer_profiles_export.json"
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump(profiles, fh, indent=2, default=str)

    audit_event("system", "PROFILE_EXPORT", f"format={fmt} path={out_path}")
    console.print(f"[bold green]Exported to {out_path}[/bold green]")


def manage_profiles_menu() -> None:
    while True:
        console.rule("[bold cyan]Manage Taxpayer Profiles[/bold cyan]")
        action = questionary.select(
            "Choose an action:",
            choices=[
                "List all profiles",
                "Search profiles",
                "Create new profile",
                "Edit profile",
                "Archive / delete profile",
                "Export profiles",
                "Back to main menu",
            ],
        ).ask()

        if action in (None, "Back to main menu"):
            return
        elif action == "List all profiles":
            _list_profiles()
        elif action == "Search profiles":
            _search_profiles()
        elif action == "Create new profile":
            _create_profile()
        elif action == "Edit profile":
            _edit_profile()
        elif action == "Archive / delete profile":
            _archive_or_delete_profile()
        elif action == "Export profiles":
            _export_profiles()
