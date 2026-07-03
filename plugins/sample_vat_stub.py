"""
plugins/sample_vat_stub.py

Example/sample plugin demonstrating the plugin architecture. This is a
minimal placeholder for a future VAT Assistance module -- it shows the
required `register()` contract that any real future plugin must follow.
Delete or replace this file with a real plugin at any time.
"""

from __future__ import annotations

import questionary
from rich.console import Console

console = Console()


def _vat_stub_screen() -> None:
    console.rule("[bold cyan]VAT Assistance (Sample Plugin)[/bold cyan]")
    console.print(
        "[yellow]This is a sample plugin included to demonstrate the plugin architecture. "
        "A real VAT Assistance module can be dropped into the plugins/ directory "
        "following this same pattern, without modifying the core application.[/yellow]"
    )
    questionary.text("Press Enter to return to the main menu...").ask()


def register(menu_registry) -> None:
    menu_registry.add_menu_item("VAT Assistance (Sample Plugin)", _vat_stub_screen)
