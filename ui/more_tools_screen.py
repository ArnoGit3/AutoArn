"""
ui/more_tools_screen.py

Hub for the extended feature set: Client Dashboard, Reminders, OCR-
Assisted Import, PDF Utilities, Accountant Mode, and any dynamically
discovered plugins (see plugins/plugin_manager.py).
"""

from __future__ import annotations

import questionary
from rich.console import Console

from plugins.plugin_manager import discover_plugins

console = Console()

_BUILTIN_TOOLS = [
    ("Client Dashboard", "ui.dashboard_screen", "show_dashboard"),
    ("Reminders", "ui.reminders_screen", "reminders_menu"),
    ("OCR-Assisted Document Import", "ui.ocr_import_screen", "ocr_assisted_import"),
    ("PDF Utilities", "ui.pdf_utilities_screen", "pdf_utilities_menu"),
    ("Accountant Mode (Bulk Operations)", "ui.accountant_mode_screen", "accountant_mode_menu"),
]


def more_tools_menu() -> None:
    plugin_registry = discover_plugins()

    while True:
        console.rule("[bold cyan]More Tools[/bold cyan]")
        labels = [label for label, _, _ in _BUILTIN_TOOLS] + [label for label, _ in plugin_registry.items] + ["Back to main menu"]
        choice = questionary.select("Choose a tool:", choices=labels).ask()

        if choice in (None, "Back to main menu"):
            return

        for label, module_name, func_name in _BUILTIN_TOOLS:
            if choice == label:
                import importlib
                module = importlib.import_module(module_name)
                getattr(module, func_name)()
                break
        else:
            for label, handler in plugin_registry.items:
                if choice == label:
                    handler()
                    break
