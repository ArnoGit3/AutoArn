"""
ui/warning_screen.py

Displays the mandatory legal/compliance warning screen. The application
must not proceed to the main menu until the user explicitly accepts.
"""

from __future__ import annotations

import sys

import questionary
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from utils.logger import log, audit_event

console = Console()

_GREEN_NOTICES = [
    "Arntech values your privacy. Sensitive information is encrypted at rest.",
    "No passwords are ever stored in plaintext.",
]

_AMBER_NOTICES = [
    "This software is intended only for lawful tax administration purposes.",
    "The user is solely responsible for the accuracy of information provided.",
    "Please respect Kenya Revenue Authority (KRA) regulations at all times.",
    "Electronic activities performed through this tool may be auditable and "
    "should only be carried out with proper authorization.",
]

_RED_NOTICES = [
    "Unauthorized use of this software is strictly prohibited.",
    "Do not impersonate taxpayers under any circumstances.",
    "Do not submit false or misleading information to KRA.",
    "Attempting fraudulent tax activities of any kind is strictly prohibited.",
    "Every operation performed in this application is logged locally.",
]


def _build_panel() -> Panel:
    body = Text()

    body.append("GREEN NOTICES\n", style="bold green")
    for line in _GREEN_NOTICES:
        body.append(f"  \u2022 {line}\n", style="green")
    body.append("\n")

    body.append("AMBER NOTICES\n", style="bold yellow")
    for line in _AMBER_NOTICES:
        body.append(f"  \u2022 {line}\n", style="yellow")
    body.append("\n")

    body.append("RED NOTICES\n", style="bold red")
    for line in _RED_NOTICES:
        body.append(f"  \u2022 {line}\n", style="red")

    return Panel(
        body,
        title="[bold white on red]  IMPORTANT NOTICE -- PLEASE READ CAREFULLY  [/bold white on red]",
        border_style="red",
        padding=(1, 2),
    )


def show_warning_and_confirm() -> bool:
    """Display the warning panel and block until the user accepts or exits."""
    console.print(_build_panel())
    console.print()

    accepted = questionary.confirm(
        "I have read and agree to the above terms and will use this software lawfully. Continue?",
        default=False,
    ).ask()

    if accepted is None:
        # Ctrl-C / EOF during the prompt.
        accepted = False

    if not accepted:
        audit_event("system", "TERMS_DECLINED", status="WARNING")
        console.print("\n[bold red]You must accept the terms to use this application. Exiting.[/bold red]")
        log.warning("User declined the compliance warning screen; exiting.")
        sys.exit(0)

    audit_event("system", "TERMS_ACCEPTED")
    log.info("User accepted the compliance warning screen.")
    return True
