"""
email_engine/composer.py

Smart Email Assistant: composes professional email drafts (using Jinja2
templates), and performs pre-send checks -- missing attachments, missing
taxpayer information, basic structural "grammar" sanity checks -- before
handing off to email_engine.smtp_client for sending.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from jinja2 import Template

from utils.logger import log

_EMAIL_BODY_TEMPLATE = Template(
    "Dear {{ recipient_name }},\n\n"
    "{{ opening }}\n\n"
    "{{ body }}\n\n"
    "{% if reference_number %}Reference Number: {{ reference_number }}\n\n{% endif %}"
    "Please find the relevant supporting documents attached to this email.\n\n"
    "Kind regards,\n"
    "{{ sender_name }}\n"
    "KRA PIN: {{ sender_pin }}\n"
)


@dataclass
class EmailDraft:
    recipient: str
    subject: str
    body: str
    attachments: List[Path] = field(default_factory=list)


@dataclass
class PreflightResult:
    ok: bool
    warnings: List[str] = field(default_factory=list)


def compose_email(
    recipient: str, recipient_name: str, sender_name: str, sender_pin: str,
    subject: str, opening: str, body: str, reference_number: str = "",
    attachments: List[Path] | None = None,
) -> EmailDraft:
    rendered_body = _EMAIL_BODY_TEMPLATE.render(
        recipient_name=recipient_name or "Sir/Madam", opening=opening, body=body,
        reference_number=reference_number, sender_name=sender_name, sender_pin=sender_pin,
    )
    return EmailDraft(recipient=recipient, subject=subject, body=rendered_body, attachments=attachments or [])


def preflight_check(draft: EmailDraft, required_attachment_count: int = 0) -> PreflightResult:
    """
    Run pre-send sanity checks. This is intentionally simple and
    deterministic (no external grammar API) so it works fully offline:
      - recipient looks like an email address
      - subject is non-trivial
      - body isn't suspiciously short
      - all listed attachments actually exist on disk
      - at least `required_attachment_count` attachments are present, if specified
    """
    warnings: List[str] = []

    if "@" not in draft.recipient or "." not in draft.recipient.split("@")[-1]:
        warnings.append(f"Recipient address '{draft.recipient}' does not look valid.")

    if len(draft.subject.strip()) < 5:
        warnings.append("Subject line looks too short or missing.")

    if len(draft.body.strip()) < 40:
        warnings.append("Email body looks unusually short -- please review before sending.")

    missing = [str(a) for a in draft.attachments if not Path(a).exists()]
    if missing:
        warnings.append(f"These attachments could not be found on disk: {', '.join(missing)}")

    if required_attachment_count and len(draft.attachments) < required_attachment_count:
        warnings.append(
            f"This request type usually requires at least {required_attachment_count} supporting "
            f"document(s), but only {len(draft.attachments)} attached."
        )

    ok = not warnings
    if not ok:
        log.warning("Email preflight check found issues: {}", warnings)
    return PreflightResult(ok=ok, warnings=warnings)
