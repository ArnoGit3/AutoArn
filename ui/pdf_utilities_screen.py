"""
ui/pdf_utilities_screen.py

Interactive access to the PDF utility toolkit.
"""

from __future__ import annotations

from pathlib import Path

import questionary
from rich.console import Console

from config.settings import settings
from pdf_engine import utilities as pdf_utils

console = Console()


def _ask_path(label: str) -> Path | None:
    raw = questionary.text(label).ask()
    if not raw:
        return None
    path = Path(raw).expanduser()
    if not path.exists():
        console.print(f"[red]File not found: {path}[/red]")
        return None
    return path


def _default_output(name: str) -> Path:
    return Path(settings.get("default_save_folder")) / name


def _merge() -> None:
    paths = []
    while True:
        p = _ask_path(f"PDF #{len(paths) + 1} to merge (blank to finish):")
        if p is None:
            break
        paths.append(p)
    if len(paths) < 2:
        console.print("[yellow]Need at least 2 PDFs to merge.[/yellow]")
        return
    out = pdf_utils.merge_pdfs(paths, _default_output("merged.pdf"))
    console.print(f"[green]Merged PDF saved to {out}[/green]")


def _split() -> None:
    p = _ask_path("PDF to split:")
    if not p:
        return
    out_dir = Path(settings.get("default_save_folder")) / "split_output"
    outputs = pdf_utils.split_pdf(p, out_dir)
    console.print(f"[green]Split into {len(outputs)} files in {out_dir}[/green]")


def _compress() -> None:
    p = _ask_path("PDF to compress:")
    if not p:
        return
    out = pdf_utils.compress_pdf(p, _default_output(f"{p.stem}_compressed.pdf"))
    console.print(f"[green]Compressed PDF saved to {out}[/green]")


def _rotate() -> None:
    p = _ask_path("PDF to rotate:")
    if not p:
        return
    degrees_raw = questionary.select("Rotation:", choices=["90", "180", "270"]).ask()
    out = pdf_utils.rotate_pdf(p, _default_output(f"{p.stem}_rotated.pdf"), int(degrees_raw))
    console.print(f"[green]Rotated PDF saved to {out}[/green]")


def _reorder() -> None:
    p = _ask_path("PDF to reorder:")
    if not p:
        return
    order_raw = questionary.text("New page order, comma-separated (e.g. 3,1,2):").ask()
    if not order_raw:
        return
    try:
        order = [int(x.strip()) for x in order_raw.split(",")]
    except ValueError:
        console.print("[red]Invalid page order.[/red]")
        return
    out = pdf_utils.reorder_pdf(p, _default_output(f"{p.stem}_reordered.pdf"), order)
    console.print(f"[green]Reordered PDF saved to {out}[/green]")


def _password_protect() -> None:
    p = _ask_path("PDF to password-protect:")
    if not p:
        return
    password = questionary.password("Set a password:").ask()
    if not password:
        return
    out = pdf_utils.password_protect_pdf(p, _default_output(f"{p.stem}_protected.pdf"), password)
    console.print(f"[green]Password-protected PDF saved to {out}[/green]")


def _remove_password() -> None:
    p = _ask_path("Password-protected PDF (you must be authorized to remove its password):")
    if not p:
        return
    password = questionary.password("Current password:").ask()
    if not password:
        return
    try:
        out = pdf_utils.remove_pdf_password(p, _default_output(f"{p.stem}_unlocked.pdf"), password)
        console.print(f"[green]Password removed. Saved to {out}[/green]")
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")


def pdf_utilities_menu() -> None:
    while True:
        console.rule("[bold cyan]PDF Utilities[/bold cyan]")
        choice = questionary.select(
            "Choose a PDF operation:",
            choices=[
                "Merge PDFs", "Split PDF", "Compress PDF", "Rotate PDF", "Reorder pages",
                "Password protect PDF", "Remove PDF password", "Back to main menu",
            ],
        ).ask()
        if choice in (None, "Back to main menu"):
            return
        elif choice == "Merge PDFs":
            _merge()
        elif choice == "Split PDF":
            _split()
        elif choice == "Compress PDF":
            _compress()
        elif choice == "Rotate PDF":
            _rotate()
        elif choice == "Reorder pages":
            _reorder()
        elif choice == "Password protect PDF":
            _password_protect()
        elif choice == "Remove PDF password":
            _remove_password()
        questionary.text("\nPress Enter to continue...").ask()
