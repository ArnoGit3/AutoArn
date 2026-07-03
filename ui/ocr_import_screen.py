"""
ui/ocr_import_screen.py

Lets the user point at a scanned document (image or PDF), runs OCR to
extract candidate fields, and lets them review/correct each field before
saving anything. Also offers to register the source file into the vault.
"""

from __future__ import annotations

from pathlib import Path

import questionary
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from ocr.ocr_engine import process_document_ocr
from vault.vault_manager import store_document, DOCUMENT_TYPES, VaultError
from ui.profile_screens import _select_profile, _create_profile
from database.repository import profile_repo

console = Console()


def ocr_assisted_import() -> None:
    console.rule("[bold cyan]OCR-Assisted Document Import[/bold cyan]")
    console.print(
        "[dim]Supported: P9 PDFs/scans, KRA letters, National ID, PIN Certificate, "
        "Business Registration Certificate, rental documents (image or PDF).[/dim]\n"
    )

    path_str = questionary.text("Path to the scanned document:").ask()
    if not path_str:
        return
    path = Path(path_str).expanduser()
    if not path.exists():
        console.print(f"[red]File not found: {path}[/red]")
        return

    console.print("[cyan]Running OCR -- this may take a moment...[/cyan]")
    try:
        result = process_document_ocr(path)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        return
    except Exception as exc:
        console.print(f"[red]OCR failed: {exc}[/red]")
        return

    console.print(Panel(result.confidence_note, border_style="yellow"))

    if not result.extracted_fields:
        console.print("[yellow]No fields could be automatically extracted. You can still register this document.[/yellow]")
    else:
        table = Table(title="Extracted Fields (please review)")
        table.add_column("Field")
        table.add_column("Value")
        for k, v in result.extracted_fields.items():
            table.add_row(k, v)
        console.print(table)

    corrected: dict[str, str] = {}
    for key, value in result.extracted_fields.items():
        corrected_value = questionary.text(f"Confirm/correct '{key}':", default=value).ask()
        corrected[key] = corrected_value if corrected_value is not None else value

    if corrected:
        console.print("[bold green]Confirmed values:[/bold green]")
        for k, v in corrected.items():
            console.print(f"  {k}: {v}")

    register_now = questionary.confirm("Register this document into the taxpayer's document vault?", default=True).ask()
    if not register_now:
        questionary.text("Press Enter to continue...").ask()
        return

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

    doc_type = questionary.select("Document type:", choices=DOCUMENT_TYPES).ask()
    if doc_type is None:
        return
    description = questionary.text("Description (optional):").ask() or "Imported via OCR"

    try:
        doc = store_document(profile["id"], path, doc_type, description)
        console.print(f"[bold green]Document registered (ID {doc.id}).[/bold green]")
    except VaultError as exc:
        console.print(f"[red]{exc}[/red]")

    questionary.text("Press Enter to continue...").ask()
