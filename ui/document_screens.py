"""
ui/document_screens.py

Screens for registering supporting documents into the encrypted vault,
listing documents for a profile, and searching across all documents.
"""

from __future__ import annotations

from pathlib import Path

import questionary
from rich.console import Console
from rich.table import Table

from database.repository import profile_repo
from vault.vault_manager import store_document, list_documents, search_documents, DOCUMENT_TYPES, VaultError
from ui.profile_screens import _select_profile, _create_profile

console = Console()


def _require_profile() -> dict | None:
    profiles = profile_repo.list_all()
    if not profiles:
        console.print("[yellow]No taxpayer profiles exist yet. Let's create one first.[/yellow]")
        _create_profile()
        profiles = profile_repo.list_all()
        if not profiles:
            return None
    return _select_profile()


def register_document() -> None:
    console.rule("[bold cyan]Register Taxpayer Document[/bold cyan]")
    profile = _require_profile()
    if not profile:
        return

    doc_type = questionary.select("Document type:", choices=DOCUMENT_TYPES).ask()
    if doc_type is None:
        return

    path_str = questionary.text("Path to the document file:").ask()
    if not path_str:
        return

    description = questionary.text("Short description (optional):").ask() or ""

    try:
        doc = store_document(profile["id"], Path(path_str), doc_type, description)
        console.print(
            f"[bold green]Document registered.[/bold green] ID {doc.id}, "
            f"SHA-256: [dim]{doc.sha256_hash[:24]}...[/dim]"
        )
    except VaultError as exc:
        console.print(f"[red]{exc}[/red]")

    questionary.text("Press Enter to continue...").ask()


def _render_documents_table(docs: list[dict]) -> None:
    table = Table(title="Registered Documents")
    table.add_column("ID")
    table.add_column("Type")
    table.add_column("Description")
    table.add_column("Registered At")
    table.add_column("SHA-256 (short)")
    for d in docs:
        table.add_row(str(d["id"]), d["doc_type"], d.get("description", ""), d["registered_at"], d["sha256_hash"][:16] + "...")
    console.print(table)


def view_profile_documents() -> None:
    console.rule("[bold cyan]View Documents for a Profile[/bold cyan]")
    profile = _require_profile()
    if not profile:
        return
    docs = list_documents(profile["id"])
    if not docs:
        console.print("[yellow]No documents registered for this profile yet.[/yellow]")
    else:
        _render_documents_table(docs)
    questionary.text("Press Enter to continue...").ask()


def search_all_documents() -> None:
    console.rule("[bold cyan]Search Documents[/bold cyan]")
    query = questionary.text("Search by document type or description:").ask()
    if not query:
        return
    docs = search_documents(query)
    if not docs:
        console.print("[yellow]No matching documents found.[/yellow]")
    else:
        _render_documents_table(docs)
    questionary.text("Press Enter to continue...").ask()


def document_registration_menu() -> None:
    while True:
        console.rule("[bold cyan]Document Registration & Vault[/bold cyan]")
        choice = questionary.select(
            "Choose an action:",
            choices=[
                "Register a new document",
                "View documents for a profile",
                "Search all documents",
                "Back to main menu",
            ],
        ).ask()
        if choice in (None, "Back to main menu"):
            return
        elif choice == "Register a new document":
            register_document()
        elif choice == "View documents for a profile":
            view_profile_documents()
        elif choice == "Search all documents":
            search_all_documents()
