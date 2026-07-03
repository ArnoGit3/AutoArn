"""
email_engine/smtp_client.py

SMTP email sending using Python's built-in smtplib and email.message.
Credentials (Gmail App Password recommended) are stored encrypted via
database.repository.credential_repo -- never in plaintext config.
"""

from __future__ import annotations

import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from pathlib import Path
from typing import List, Optional

from config.settings import settings
from database.repository import credential_repo, email_repo
from utils.logger import log, audit_event


class SMTPConfigError(Exception):
    pass


class SMTPSendError(Exception):
    pass


@dataclass
class SMTPConfig:
    host: str
    port: int
    username: str
    password: str
    use_tls: bool = True


def get_smtp_config() -> Optional[SMTPConfig]:
    username = settings.get("smtp.username", "")
    password = credential_repo.get("smtp_password")
    if not username or not password:
        return None
    return SMTPConfig(
        host=settings.get("smtp.host", "smtp.gmail.com"),
        port=int(settings.get("smtp.port", 587)),
        username=username,
        password=password,
        use_tls=bool(settings.get("smtp.use_tls", True)),
    )


def save_smtp_config(username: str, app_password: str, host: str = "smtp.gmail.com", port: int = 587) -> None:
    settings.set("smtp.username", username)
    settings.set("smtp.host", host)
    settings.set("smtp.port", port)
    settings.save()
    credential_repo.set("smtp_password", app_password)
    audit_event("system", "SMTP_CONFIG_SAVED", f"username={username} host={host}")


def test_smtp_connection() -> tuple[bool, str]:
    config = get_smtp_config()
    if not config:
        return False, "SMTP is not configured yet. Please set it up in Settings > Email Configuration."
    try:
        context = ssl.create_default_context()
        with smtplib.SMTP(config.host, config.port, timeout=10) as server:
            server.ehlo()
            if config.use_tls:
                server.starttls(context=context)
                server.ehlo()
            server.login(config.username, config.password)
        return True, "Connection successful. SMTP credentials are valid."
    except smtplib.SMTPAuthenticationError:
        return False, "Authentication failed. Check the username and app password."
    except (smtplib.SMTPException, OSError) as exc:
        return False, f"Could not connect: {exc}"


def build_email_message(sender: str, recipient: str, subject: str, body: str, attachments: List[Path]) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = recipient
    msg["Subject"] = subject
    msg.set_content(body)

    for attachment_path in attachments:
        attachment_path = Path(attachment_path)
        if not attachment_path.exists():
            log.warning("Attachment not found, skipping: {}", attachment_path)
            continue
        data = attachment_path.read_bytes()
        maintype, subtype = ("application", "octet-stream")
        if attachment_path.suffix.lower() == ".pdf":
            maintype, subtype = "application", "pdf"
        elif attachment_path.suffix.lower() in (".png", ".jpg", ".jpeg"):
            maintype, subtype = "image", attachment_path.suffix.lstrip(".").lower()
        msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=attachment_path.name)

    return msg


def send_email(recipient: str, subject: str, body: str, attachments: Optional[List[Path]] = None,
                profile_id: Optional[int] = None) -> dict:
    """Send an email via SMTP and record it (draft -> sent/failed) in the database."""
    attachments = attachments or []
    config = get_smtp_config()
    if not config:
        raise SMTPConfigError("SMTP is not configured. Please configure it under Settings first.")

    email_id = email_repo.save_draft(profile_id, recipient, subject, body, [str(a) for a in attachments])

    msg = build_email_message(config.username, recipient, subject, body, attachments)
    try:
        context = ssl.create_default_context()
        with smtplib.SMTP(config.host, config.port, timeout=20) as server:
            server.ehlo()
            if config.use_tls:
                server.starttls(context=context)
                server.ehlo()
            server.login(config.username, config.password)
            server.send_message(msg)
        email_repo.mark_sent(email_id)
        log.info("Email sent to {} (subject: {})", recipient, subject)
        return {"email_id": email_id, "status": "SENT"}
    except (smtplib.SMTPException, OSError) as exc:
        email_repo.mark_failed(email_id, str(exc))
        log.error("Failed to send email to {}: {}", recipient, exc)
        raise SMTPSendError(str(exc)) from exc
