"""
ui/contact_kra_screen.py

Interactive wizard for "Contact KRA Support". Asks the user to select an
issue category, then routes to the appropriate specialised wizard (e.g.
TOT correction) or, for general categories, collects details and
generates a general request letter + email draft using the letter
template library.
"""

from __future__ import annotations

import questionary
from rich.console import Console
from rich.panel import Panel

from database.repository import profile_repo
from letters.generator import LetterRequest, process_letter
from ui.profile_screens import _select_profile, _create_profile

console = Console()

ISSUE_CATEGORIES = {
    "PIN issue": "PIN_UPDATE_REQUEST",
    "Password reset": "GENERAL_ENQUIRY",
    "Tax obligation change": "TAX_OBLIGATION_CHANGE",
    "Email update": "EMAIL_UPDATE_REQUEST",
    "Phone update": "PHONE_UPDATE_REQUEST",
    "Employer issue": "EMPLOYER_UPDATE_REQUEST",
    "Registration issue": "GENERAL_ENQUIRY",
    "Return issue": "GENERAL_ENQUIRY",
    "KRA Amnesty Application": "AMNESTY_APPLICATION",
    "Other": "CUSTOM_REQUEST",
}


def _require_profile() -> dict | None:
    profiles = profile_repo.list_all()
    if not profiles:
        console.print("[yellow]No taxpayer profiles exist yet. Let's create one first.[/yellow]")
        _create_profile()
        profiles = profile_repo.list_all()
        if not profiles:
            return None
    return _select_profile()


def contact_kra_support() -> None:
    console.rule("[bold cyan]Contact KRA Support[/bold cyan]")

    category = questionary.select("What is your issue category?", choices=list(ISSUE_CATEGORIES.keys())).ask()
    if category is None:
        return

    if category == "Tax obligation change":
        # Ask whether this is specifically the TOT-mistake scenario, which has its own dedicated wizard.
        is_tot = questionary.confirm(
            "Is this specifically about a Turnover Tax (TOT) obligation registered by mistake?", default=False
        ).ask()
        if is_tot:
            from ui.tot_correction_wizard import run_tot_correction_wizard
            run_tot_correction_wizard()
            return

    if category == "KRA Amnesty Application":
        from ui.amnesty_wizard import run_amnesty_wizard
        run_amnesty_wizard()
        return

    profile = _require_profile()
    if not profile:
        return

    letter_type = ISSUE_CATEGORIES[category]
    console.print(f"[cyan]Preparing a '{category}' request. Please provide the following details:[/cyan]")

    fields: dict[str, str] = {}
    if letter_type == "PIN_UPDATE_REQUEST":
        fields["details"] = questionary.text("What details need to be updated on your PIN record?").ask() or ""
    elif letter_type == "EMAIL_UPDATE_REQUEST":
        fields["new_email"] = questionary.text("New email address:").ask() or ""
    elif letter_type == "PHONE_UPDATE_REQUEST":
        fields["new_phone"] = questionary.text("New phone number:").ask() or ""
    elif letter_type == "EMPLOYER_UPDATE_REQUEST":
        fields["new_employer"] = questionary.text("New employer name:").ask() or ""
    elif letter_type == "TAX_OBLIGATION_CHANGE":
        fields["current_obligation"] = questionary.text("Current tax obligation:").ask() or ""
        fields["desired_obligation"] = questionary.text("Desired tax obligation:").ask() or ""
        fields["reason"] = questionary.text("Reason for the change:").ask() or ""
    elif letter_type == "GENERAL_ENQUIRY":
        fields["enquiry_body"] = questionary.text("Describe your enquiry in detail:", multiline=True).ask() or ""
    else:  # CUSTOM_REQUEST
        fields["custom_body"] = questionary.text("Describe your request in detail:", multiline=True).ask() or ""

    fields["supporting_explanation"] = questionary.text("Any additional notes? (optional)").ask() or ""

    request = LetterRequest(
        letter_type=letter_type, full_name=profile["full_name"], kra_pin=profile["kra_pin"],
        fields=fields, profile_id=profile["id"],
    )
    result = process_letter(request)

    console.print(Panel(
        f"[bold green]Request letter generated.[/bold green]\n\n"
        f"Reference: {result['reference_number']}\n"
        f"PDF: [cyan]{result['pdf_path']}[/cyan]",
        title="KRA Support Request Ready", border_style="green",
    ))

    send_email_now = questionary.confirm("Would you like to draft an email with this letter attached now?", default=True).ask()
    if send_email_now:
        from ui.email_screen import _compose_and_send  # reuse the composer flow
        console.print("[dim]Opening the Email Centre composer -- attach the PDF above when prompted.[/dim]")
        _compose_and_send()

    questionary.text("Press Enter to return to the main menu...").ask()
