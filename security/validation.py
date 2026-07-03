"""
security/validation.py

Centralised input validation. Every user-supplied value that reaches the
database, filesystem, or an outgoing email/PDF should pass through here
first. Validators return (is_valid: bool, error_message: str).
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Tuple

# KRA PINs: one letter, 9 digits, one letter. e.g. A012345678Z
KRA_PIN_PATTERN = re.compile(r"^[A-Za-z]\d{9}[A-Za-z]$")

# Kenyan national ID: 7-8 digits (older IDs can be 7).
NATIONAL_ID_PATTERN = re.compile(r"^\d{7,8}$")

# Kenyan phone numbers: +254XXXXXXXXX, 254XXXXXXXXX, or 07/01XXXXXXXX.
PHONE_PATTERN = re.compile(r"^(?:\+254|254|0)(7|1)\d{8}$")

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Disallow path separators and null bytes in any value used to build a filename.
UNSAFE_FILENAME_CHARS = re.compile(r'[\\/:*?"<>|\x00]')

MIN_TAX_YEAR = 2000
MAX_TAX_YEAR = datetime.now().year


def validate_kra_pin(value: str) -> Tuple[bool, str]:
    value = (value or "").strip().upper()
    if not KRA_PIN_PATTERN.match(value):
        return False, "KRA PIN must be in the format A012345678Z (letter, 9 digits, letter)."
    return True, ""


def validate_national_id(value: str) -> Tuple[bool, str]:
    value = (value or "").strip()
    if not NATIONAL_ID_PATTERN.match(value):
        return False, "National ID must be 7 or 8 digits."
    return True, ""


def validate_phone(value: str) -> Tuple[bool, str]:
    value = (value or "").strip().replace(" ", "")
    if not PHONE_PATTERN.match(value):
        return False, "Phone number must be a valid Kenyan number, e.g. 0712345678 or +254712345678."
    return True, ""


def validate_email(value: str) -> Tuple[bool, str]:
    value = (value or "").strip()
    if not EMAIL_PATTERN.match(value):
        return False, "Email address is not in a valid format."
    return True, ""


def validate_date(value: str, fmt: str = "%Y-%m-%d") -> Tuple[bool, str]:
    value = (value or "").strip()
    try:
        datetime.strptime(value, fmt)
        return True, ""
    except ValueError:
        return False, f"Date must be in {fmt} format (e.g. 2025-06-30)."


def validate_numeric(value: str, allow_negative: bool = False, allow_decimal: bool = True) -> Tuple[bool, str]:
    value = (value or "").strip().replace(",", "")
    pattern = r"^-?\d+(\.\d+)?$" if allow_decimal else r"^-?\d+$"
    if not re.match(pattern, value):
        return False, "Value must be a valid number."
    if not allow_negative and float(value) < 0:
        return False, "Value cannot be negative."
    return True, ""


def validate_tax_year(value: str) -> Tuple[bool, str]:
    value = (value or "").strip()
    if not value.isdigit():
        return False, "Tax year must be a 4-digit number."
    year = int(value)
    if not (MIN_TAX_YEAR <= year <= MAX_TAX_YEAR):
        return False, f"Tax year must be between {MIN_TAX_YEAR} and {MAX_TAX_YEAR}."
    return True, ""


def sanitize_filename(name: str) -> str:
    """Strip path separators and unsafe characters from a filename."""
    name = UNSAFE_FILENAME_CHARS.sub("_", (name or "").strip())
    name = name.replace("..", "_")
    return name[:200] if len(name) > 200 else name


def validate_safe_path(path: str, allowed_root: Path) -> Tuple[bool, str]:
    """
    Ensure a user-supplied path resolves inside an allowed root directory,
    preventing directory traversal (e.g. ../../etc/passwd).
    """
    try:
        resolved = Path(path).expanduser().resolve()
        allowed_root = allowed_root.resolve()
        if allowed_root not in resolved.parents and resolved != allowed_root:
            return False, f"Path must be inside {allowed_root}."
        return True, ""
    except (OSError, RuntimeError) as exc:
        return False, f"Invalid path: {exc}"
