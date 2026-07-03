"""
ui/main_menu.py

The interactive main menu loop. Each option is dispatched to its feature
module. Modules not yet implemented in the current build phase show a
clear "not yet available in this build" message rather than crashing or
silently doing nothing -- this is intentional scaffolding behaviour, not
a placeholder for the feature itself (each will be filled in during its
dedicated build phase, per the project plan).
"""

from __future__ import annotations

import questionary
from rich.console import Console
from rich.panel import Panel

from utils.logger import log, audit_event

console = Console()

MENU_OPTIONS = [
    ("1", "File NIL Return"),
    ("2", "File Employment Return using P9"),
    ("3", "Rental Income Assistance"),
    ("4", "Business Income Assistance"),
    ("5", "Generate Tax Computation"),
    ("6", "Generate PDF Reports"),
    ("7", "Register Taxpayer Documents"),
    ("8", "Manage Taxpayer Profiles"),
    ("9", "Contact KRA Support"),
    ("10", "Generate Official Request Letters"),
    ("11", "Email Centre"),
    ("12", "Settings"),
    ("13", "Backup Database"),
    ("14", "Restore Database"),
    ("15", "View Logs"),
    ("17", "More Tools (Dashboard, Reminders, OCR, PDF Utilities, Accountant Mode, Plugins)"),
    ("16", "Exit"),
]


def _not_yet_available(feature_name: str) -> None:
    console.print(
        Panel(
            f"[yellow]'{feature_name}' is scheduled for a later build phase of this project "
            f"and is not wired up yet in the current codebase.[/yellow]",
            border_style="yellow",
            title="Coming Soon",
        )
    )
    questionary.text("Press Enter to return to the main menu...").ask()


def _dispatch(choice_key: str) -> bool:
    """Handle a menu selection. Returns False if the app should exit."""
    if choice_key == "1":
        from ui.nil_return_screen import file_nil_return
        file_nil_return()
    elif choice_key == "2":
        from ui.employment_return_screen import file_employment_return
        file_employment_return()
    elif choice_key == "3":
        from ui.rental_business_screens import rental_income_assistance
        rental_income_assistance()
    elif choice_key == "4":
        from ui.rental_business_screens import business_income_assistance
        business_income_assistance()
    elif choice_key == "5":
        from ui.tax_computation_screen import generate_tax_computation
        generate_tax_computation()
    elif choice_key == "6":
        from ui.reports_screen import generate_pdf_reports
        generate_pdf_reports()
    elif choice_key == "7":
        from ui.document_screens import document_registration_menu
        document_registration_menu()
    elif choice_key == "8":
        from ui.profile_screens import manage_profiles_menu
        manage_profiles_menu()
    elif choice_key == "9":
        from ui.contact_kra_screen import contact_kra_support
        contact_kra_support()
    elif choice_key == "10":
        from ui.letter_library_screen import generate_official_letter
        generate_official_letter()
    elif choice_key == "11":
        from ui.email_screen import email_centre_menu
        email_centre_menu()
    elif choice_key == "12":
        from ui.settings_screen import settings_menu
        settings_menu()
    elif choice_key == "13":
        from ui.backup_screen import backup_database
        backup_database()
    elif choice_key == "14":
        from ui.backup_screen import restore_database
        restore_database()
    elif choice_key == "15":
        from ui.log_viewer import view_logs
        view_logs()
    elif choice_key == "17":
        from ui.more_tools_screen import more_tools_menu
        more_tools_menu()
    elif choice_key == "16":
        console.print("\n[bold green]Goodbye. Stay compliant.[/bold green]\n")
        audit_event("system", "APP_EXIT")
        return False
    else:
        label = dict(MENU_OPTIONS)[choice_key]
        _not_yet_available(label)
    return True


def run_main_menu() -> None:
    running = True
    while running:
        console.rule("[bold green]ARNTECH AUTOMATION TOOLS \u2014 Main Menu[/bold green]")
        choices = [questionary.Choice(title=f"{num}. {label}", value=num) for num, label in MENU_OPTIONS]
        selection = questionary.select(
            "Select an operation:",
            choices=choices,
        ).ask()

        if selection is None:
            # Ctrl-C
            console.print("\n[bold yellow]Interrupted. Exiting safely.[/bold yellow]")
            audit_event("system", "APP_EXIT", detail="interrupted", status="WARNING")
            break

        log.debug("Main menu selection: {}", selection)
        running = _dispatch(selection)
