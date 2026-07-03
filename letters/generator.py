"""
letters/generator.py

Generates official PDF request letters: professional formatting, header,
footer, reference number, date, digital signature placeholder, and a QR
code linking to the reference ID. Also defines the letter template
library referenced by the various wizards (TOT correction, amnesty,
general KRA support requests, etc.)
"""

from __future__ import annotations

import io
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict

import qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as RLImage

from config.settings import settings, APP_NAME
from security.validation import sanitize_filename
from database.repository import letter_repo
from utils.logger import log, audit_event

_STYLES = getSampleStyleSheet()
_BODY = ParagraphStyle("LetterBody", parent=_STYLES["Normal"], fontSize=11, leading=16)
_HEADER = ParagraphStyle("LetterHeader", parent=_STYLES["Heading1"], fontSize=14, textColor=colors.HexColor("#0B5D1E"))

# ---------------------------------------------------------------------------
# Template library: each entry produces the letter body text given a dict
# of collected fields. Templates are intentionally professional/neutral so
# they can be edited by the user before sending.
# ---------------------------------------------------------------------------

LETTER_TEMPLATES: Dict[str, str] = {
    "TAX_OBLIGATION_CHANGE": (
        "I am writing to formally request a change to my registered tax obligation(s) with the "
        "Kenya Revenue Authority. My current obligation is {current_obligation} and I am requesting "
        "that this be updated to {desired_obligation}.\n\n"
        "Reason for this request: {reason}\n\n{supporting_explanation}"
    ),
    "REMOVE_TOT_OBLIGATION": (
        "I am writing to formally request the removal of the Turnover Tax (TOT) obligation currently "
        "registered against my KRA PIN. This obligation was, to the best of my knowledge, registered "
        "in error on or around {mistake_date}.\n\n"
        "{business_context}\n\nReason: {reason}\n\n{supporting_explanation}"
    ),
    "PIN_UPDATE_REQUEST": (
        "I am writing to request an update to the personal/registration details held against my KRA PIN. "
        "{details}\n\n{supporting_explanation}"
    ),
    "EMAIL_UPDATE_REQUEST": (
        "I am writing to request that the email address registered against my KRA PIN be updated to "
        "{new_email}. {supporting_explanation}"
    ),
    "PHONE_UPDATE_REQUEST": (
        "I am writing to request that the phone number registered against my KRA PIN be updated to "
        "{new_phone}. {supporting_explanation}"
    ),
    "ADDRESS_UPDATE_REQUEST": (
        "I am writing to request that my registered address be updated to {new_address}. "
        "{supporting_explanation}"
    ),
    "EMPLOYER_UPDATE_REQUEST": (
        "I am writing to request that my registered employer details be updated to reflect my current "
        "employer, {new_employer}. {supporting_explanation}"
    ),
    "OBJECTION_LETTER": (
        "I am writing to formally object to {objection_subject}, as communicated on {notice_date}. "
        "The grounds for this objection are as follows: {grounds}\n\n{supporting_explanation}"
    ),
    "PENALTY_WAIVER_REQUEST": (
        "I am writing to formally request a waiver of the penalty amounting to KES {penalty_amount} "
        "charged in respect of {tax_obligation} for the period {tax_period}.\n\n"
        "Reason for the request: {reason}\n\n{supporting_explanation}"
    ),
    "INTEREST_WAIVER_REQUEST": (
        "I am writing to formally request a waiver of the interest amounting to KES {interest_amount} "
        "accrued in respect of {tax_obligation} for the period {tax_period}.\n\n"
        "Reason for the request: {reason}\n\n{supporting_explanation}"
    ),
    "TAX_COMPLIANCE_CERTIFICATE_REQUEST": (
        "I am writing to formally request the issuance of a Tax Compliance Certificate. I confirm that "
        "all my tax obligations are up to date to the best of my knowledge. {supporting_explanation}"
    ),
    "AMNESTY_APPLICATION": (
        "I am writing to formally apply for tax amnesty in respect of the following obligation(s): "
        "{tax_obligations}, for the tax period(s): {tax_periods}.\n\n"
        "Nature of penalties/interest: {penalty_nature}\n"
        "Returns filed: {returns_filed}\n"
        "Outstanding taxes paid: {taxes_paid}\n\n"
        "Reason for requesting amnesty: {reason}\n\n{supporting_explanation}"
    ),
    "GENERAL_ENQUIRY": "{enquiry_body}",
    "CUSTOM_REQUEST": "{custom_body}",
}

LETTER_TITLES: Dict[str, str] = {
    "TAX_OBLIGATION_CHANGE": "Request for Change of Tax Obligation",
    "REMOVE_TOT_OBLIGATION": "Request for Removal of Turnover Tax (TOT) Obligation",
    "PIN_UPDATE_REQUEST": "Request for KRA PIN Details Update",
    "EMAIL_UPDATE_REQUEST": "Request for Email Address Update",
    "PHONE_UPDATE_REQUEST": "Request for Phone Number Update",
    "ADDRESS_UPDATE_REQUEST": "Request for Address Update",
    "EMPLOYER_UPDATE_REQUEST": "Request for Employer Details Update",
    "OBJECTION_LETTER": "Notice of Objection",
    "PENALTY_WAIVER_REQUEST": "Request for Penalty Waiver",
    "INTEREST_WAIVER_REQUEST": "Request for Interest Waiver",
    "TAX_COMPLIANCE_CERTIFICATE_REQUEST": "Request for Tax Compliance Certificate",
    "AMNESTY_APPLICATION": "Tax Amnesty Application",
    "GENERAL_ENQUIRY": "General Enquiry",
    "CUSTOM_REQUEST": "Request Letter",
}


@dataclass
class LetterRequest:
    letter_type: str
    full_name: str
    kra_pin: str
    fields: Dict[str, str]
    profile_id: int | None = None


def render_letter_body(letter_type: str, fields: Dict[str, str]) -> str:
    template = LETTER_TEMPLATES.get(letter_type, LETTER_TEMPLATES["CUSTOM_REQUEST"])
    safe_fields = {k: (v if v else "") for k, v in fields.items()}
    try:
        return template.format(**safe_fields)
    except KeyError as exc:
        log.warning("Missing template field {} for letter type {}; using raw template.", exc, letter_type)
        return template


def _generate_reference_number(letter_type: str) -> str:
    return f"ARN-{letter_type[:4]}-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"


def _make_qr_image(reference_number: str) -> RLImage:
    qr = qrcode.QRCode(box_size=4, border=2)
    qr.add_data(f"ARNTECH-REF:{reference_number}")
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return RLImage(buf, width=25 * mm, height=25 * mm)


def generate_letter_pdf(request: LetterRequest, editable_body: str | None = None) -> tuple[Path, str]:
    """Render the letter to PDF. Returns (pdf_path, reference_number)."""
    reference_number = _generate_reference_number(request.letter_type)
    body_text = editable_body if editable_body is not None else render_letter_body(request.letter_type, request.fields)
    title = LETTER_TITLES.get(request.letter_type, "Official Request Letter")

    filename = sanitize_filename(f"Letter_{request.letter_type}_{request.kra_pin}_{reference_number}.pdf")
    output_path = Path(settings.get("default_save_folder")) / filename
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(output_path), pagesize=A4,
        topMargin=25 * mm, bottomMargin=25 * mm, leftMargin=22 * mm, rightMargin=22 * mm,
    )

    story = [
        Paragraph(APP_NAME, _HEADER),
        Paragraph("Professional KRA Automation Suite -- Official Correspondence", _BODY),
        Spacer(1, 6 * mm),
        Paragraph(f"Date: {datetime.now().strftime('%d %B %Y')}", _BODY),
        Paragraph(f"Reference Number: <b>{reference_number}</b>", _BODY),
        Spacer(1, 6 * mm),
        Paragraph("To: The Commissioner, Kenya Revenue Authority", _BODY),
        Paragraph(f"From: {request.full_name} (KRA PIN: {request.kra_pin})", _BODY),
        Spacer(1, 6 * mm),
        Paragraph(f"<b>Subject: {title}</b>", _BODY),
        Spacer(1, 4 * mm),
    ]

    for paragraph in body_text.split("\n\n"):
        if paragraph.strip():
            story.append(Paragraph(paragraph.strip().replace("\n", "<br/>"), _BODY))
            story.append(Spacer(1, 3 * mm))

    story.append(Spacer(1, 10 * mm))
    story.append(Paragraph("Yours faithfully,", _BODY))
    story.append(Spacer(1, 14 * mm))
    story.append(Paragraph("_____________________________", _BODY))
    story.append(Paragraph("(Digital Signature Placeholder)", _BODY))
    story.append(Paragraph(request.full_name, _BODY))
    story.append(Spacer(1, 8 * mm))
    story.append(_make_qr_image(reference_number))
    story.append(Paragraph(f"<font size=7 color='grey'>Scan to verify reference: {reference_number}</font>", _BODY))

    doc.build(story)
    log.info("Generated letter PDF: {} (ref {})", output_path, reference_number)
    return output_path, reference_number


def process_letter(request: LetterRequest, editable_body: str | None = None) -> dict:
    pdf_path, reference_number = generate_letter_pdf(request, editable_body)
    body = editable_body if editable_body is not None else render_letter_body(request.letter_type, request.fields)
    letter_id = letter_repo.save(request.profile_id, request.letter_type, reference_number, body, str(pdf_path))
    audit_event("system", "LETTER_GENERATED", f"letter_id={letter_id} type={request.letter_type} ref={reference_number}")
    return {"letter_id": letter_id, "pdf_path": str(pdf_path), "reference_number": reference_number, "body": body}
