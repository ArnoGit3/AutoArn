"""
ui/letter_library_screen.py

Generic access point to the full letter template library (option 10:
"Generate Official Request Letters"). Lets the user pick any template,
fill in the required fields, preview/edit, and generate the PDF.
"""

from __future__ import annotations

import questionary
from rich.console import Console
from rich.panel import Panel

from database.repository import profile_repo
from letters.generator import LETTER_TEMPLATES, LETTER_TITLES, LetterRequest, process_letter, render_letter_body
from ui.profile_screens import _select_profile, _create_profile

console = Console()

# Fields required by each template (used to prompt the user for exactly
# what that letter needs, beyond the always-present name/PIN/date/reference).
TEMPLATE_FIELD_PROMPTS: dict[str, dict[str, str]] = {
    "TAX_OBLIGATION_CHANGE": {
        "current_obligation": "Current tax obligation:", "desired_obligation": "Desired tax obligation:",
        "reason": "Reason for the change:", "supporting_explanation": "Supporting explanation:",
    },
    "PIN_UPDATE_REQUEST": {"details": "Details to update:", "supporting_explanation": "Supporting explanation:"},
    "EMAIL_UPDATE_REQUEST": {"new_email": "New email address:", "supporting_explanation": "Supporting explanation:"},
    "PHONE_UPDATE_REQUEST": {"new_phone": "New phone number:", "supporting_explanation": "Supporting explanation:"},
    "ADDRESS_UPDATE_REQUEST": {"new_address": "New address:", "supporting_explanation": "Supporting explanation:"},
    "EMPLOYER_UPDATE_REQUEST": {"new_employer": "New employer:", "supporting_explanation": "Supporting explanation:"},
    "OBJECTION_LETTER": {
        "objection_subject": "What are you objecting to?", "notice_date": "Date of the original notice (YYYY-MM-DD):",
        "grounds": "Grounds for objection:", "supporting_explanation": "Supporting explanation:",
    },
    "PENALTY_WAIVER_REQUEST": {
        "penalty_amount": "Penalty amount (KES):", "tax_obligation": "Tax obligation:",
        "tax_period": "Tax period:", "reason": "Reason for the request:", "supporting_explanation": "Supporting explanation:",
    },
    "INTEREST_WAIVER_REQUEST": {
        "interest_amount": "Interest amount (KES):", "tax_obligation": "Tax obligation:",
        "tax_period": "Tax period:", "reason": "Reason for the request:", "supporting_explanation": "Supporting explanation:",
    },
    "TAX_COMPLIANCE_CERTIFICATE_REQUEST": {"supporting_explanation": "Any additional notes:"},
    "GENERAL_ENQUIRY": {"enquiry_body": "Describe your enquiry:"},
    "CUSTOM_REQUEST": {"custom_body": "Describe your request:"},
}


def generate_official_letter() -> None:
    console.rule("[bold cyan]Generate Official Request Letters[/bold cyan]")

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

    # Exclude the two templates that have their own dedicated wizards
    # (REMOVE_TOT_OBLIGATION and AMNESTY_APPLICATION) to avoid duplication.
    choices = [
        letter_type for letter_type in LETTER_TEMPLATES
        if letter_type not in ("REMOVE_TOT_OBLIGATION", "AMNESTY_APPLICATION")
    ]
    letter_type = questionary.select(
        "Select a letter template:",
        choices=[questionary.Choice(LETTER_TITLES.get(lt, lt), value=lt) for lt in choices],
    ).ask()
    if letter_type is None:
        return

    field_prompts = TEMPLATE_FIELD_PROMPTS.get(letter_type, {})
    fields: dict[str, str] = {}
    for field_name, prompt in field_prompts.items():
        multiline = field_name in ("supporting_explanation", "enquiry_body", "custom_body", "grounds")
        fields[field_name] = questionary.text(prompt, multiline=multiline).ask() or ""

    body_preview = render_letter_body(letter_type, fields)
    while True:
        console.print(Panel(body_preview, title="Letter Preview (editable)", border_style="cyan"))
        action = questionary.select("What would you like to do?", choices=["Approve and generate PDF", "Edit letter text", "Cancel"]).ask()
        if action in ("Cancel", None):
            console.print("[yellow]Cancelled.[/yellow]")
            return
        elif action == "Edit letter text":
            edited = questionary.text("Edit the letter body:", multiline=True, default=body_preview).ask()
            if edited:
                body_preview = edited
            continue
        break

    request = LetterRequest(letter_type=letter_type, full_name=profile["full_name"], kra_pin=profile["kra_pin"],
                             fields=fields, profile_id=profile["id"])
    result = process_letter(request, editable_body=body_preview)

    console.print(Panel(
        f"[bold green]Letter generated.[/bold green]\n\nReference: {result['reference_number']}\n"
        f"PDF: [cyan]{result['pdf_path']}[/cyan]",
        title="Letter Ready", border_style="green",
    ))
    questionary.text("Press Enter to return to the main menu...").ask()
