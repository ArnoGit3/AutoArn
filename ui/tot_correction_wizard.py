"""
ui/tot_correction_wizard.py

Special wizard: "Tax obligation mistakenly registered as Turnover Tax
(TOT)". Collects every detail requested in the spec, generates a
professional letter + PDF, and offers to draft the accompanying email,
allowing edits before sending.
"""

from __future__ import annotations

import questionary
from rich.console import Console
from rich.panel import Panel

from database.repository import profile_repo
from security.validation import validate_kra_pin, validate_national_id, validate_phone, validate_email, validate_date
from letters.generator import LetterRequest, process_letter
from ui.profile_screens import _select_profile, _create_profile

console = Console()


def _ask_validated(label: str, validator) -> str | None:
    while True:
        value = questionary.text(label).ask()
        if value is None:
            return None
        ok, error = validator(value)
        if ok:
            return value.strip()
        console.print(f"[red]{error}[/red]")


def run_tot_correction_wizard() -> None:
    console.rule("[bold cyan]TOT Obligation Correction Wizard[/bold cyan]")
    console.print(
        "[dim]This wizard prepares a request letter and email to help correct a tax obligation "
        "mistakenly registered as Turnover Tax (TOT).[/dim]\n"
    )

    use_existing = questionary.confirm("Use an existing taxpayer profile?", default=True).ask()
    if use_existing:
        profiles = profile_repo.list_all()
        if not profiles:
            console.print("[yellow]No profiles exist -- let's collect your details directly.[/yellow]")
            use_existing = False
        else:
            profile = _select_profile()
            if not profile:
                return

    try:
        if not use_existing:
            full_name = questionary.text("Full Name:").ask()
            kra_pin = _ask_validated("KRA PIN:", validate_kra_pin)
            national_id = _ask_validated("National ID:", validate_national_id)
            phone = _ask_validated("Phone:", validate_phone)
            email = _ask_validated("Email:", validate_email)
            profile = {"full_name": full_name, "kra_pin": kra_pin, "id": None,
                       "national_id": national_id, "phone": phone, "email": email}

        current_obligations = questionary.text("Current obligation(s) registered against your PIN:").ask() or ""
        desired_obligation = questionary.text("Desired/correct obligation:").ask() or ""
        ever_operated_business = questionary.confirm("Have you ever operated a business?", default=False).ask()
        business_exists = False
        business_closed = False
        if ever_operated_business:
            business_exists = questionary.confirm("Does the business still exist?", default=False).ask()
            if business_exists:
                business_closed = questionary.confirm("Has the business since been closed?", default=False).ask()

        while True:
            mistake_date = questionary.text("Date the mistake occurred / was noticed (YYYY-MM-DD):").ask()
            if mistake_date is None:
                return
            ok, error = validate_date(mistake_date)
            if ok:
                break
            console.print(f"[red]{error}[/red]")

        reason = questionary.text("Reason the obligation was registered incorrectly:").ask() or ""
        supporting_explanation = questionary.text("Supporting explanation (details):", multiline=True).ask() or ""
        additional_notes = questionary.text("Additional notes (optional):").ask() or ""
    except KeyboardInterrupt:
        console.print("[yellow]Cancelled.[/yellow]")
        return

    if ever_operated_business:
        business_context = (
            f"I have operated a business in the past. "
            f"{'The business is currently still registered/operating.' if business_exists else 'The business is not currently operating.'} "
            f"{'It has since been closed.' if business_closed else ''}"
        ).strip()
    else:
        business_context = "I have never operated a business and have no basis for a Turnover Tax obligation."

    full_supporting_text = (
        f"{supporting_explanation}\n\nCurrent obligations on file: {current_obligations}. "
        f"Requested obligation: {desired_obligation}. {additional_notes}"
    ).strip()

    request = LetterRequest(
        letter_type="REMOVE_TOT_OBLIGATION",
        full_name=profile["full_name"], kra_pin=profile["kra_pin"],
        fields={
            "mistake_date": mistake_date,
            "business_context": business_context,
            "reason": reason,
            "supporting_explanation": full_supporting_text,
        },
        profile_id=profile.get("id"),
    )

    body_preview = None
    while True:
        from letters.generator import render_letter_body
        body_preview = body_preview or render_letter_body(request.letter_type, request.fields)
        console.print(Panel(body_preview, title="Letter Preview (editable)", border_style="cyan"))
        action = questionary.select("What would you like to do?", choices=["Approve and generate PDF", "Edit letter text", "Cancel"]).ask()
        if action == "Cancel" or action is None:
            console.print("[yellow]Cancelled.[/yellow]")
            return
        elif action == "Edit letter text":
            edited = questionary.text("Edit the letter body:", multiline=True, default=body_preview).ask()
            if edited:
                body_preview = edited
            continue
        else:
            break

    result = process_letter(request, editable_body=body_preview)

    console.print(Panel(
        f"[bold green]TOT correction letter generated.[/bold green]\n\n"
        f"Reference: {result['reference_number']}\n"
        f"PDF: [cyan]{result['pdf_path']}[/cyan]",
        title="TOT Correction Request Ready", border_style="green",
    ))

    draft_email = questionary.confirm("Draft the accompanying email now?", default=True).ask()
    if draft_email:
        from ui.email_screen import _compose_and_send
        console.print(f"[dim]Attach the PDF above ({result['pdf_path']}) when composing.[/dim]")
        _compose_and_send()

    questionary.text("Press Enter to return to the main menu...").ask()
