"""
utils/reminders.py

Automatic reminders for annual NIL/employment/rental returns, upcoming
deadlines, and letters awaiting submission. Reminders are stored via
database.repository.reminder_repo and can be exported to a standard
.ics calendar file.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import List

from database.repository import reminder_repo, letter_repo
from utils.logger import log

ANNUAL_RETURN_DEADLINE_MONTH_DAY = (6, 30)  # 30 June, standard KRA individual return deadline


def generate_standard_deadline_reminders(profile_id: int, full_name: str) -> List[int]:
    """Create the standard set of annual filing reminders for a profile."""
    year = datetime.now().year
    deadline = datetime(year, *ANNUAL_RETURN_DEADLINE_MONTH_DAY)
    if deadline < datetime.now():
        deadline = datetime(year + 1, *ANNUAL_RETURN_DEADLINE_MONTH_DAY)

    titles = [
        f"Annual NIL/Income Tax Return due for {full_name}",
        f"Employment (P9) Return due for {full_name}",
        f"Rental Income Obligation review for {full_name}",
    ]
    created_ids = []
    for title in titles:
        rid = reminder_repo.create(profile_id, title, deadline.strftime("%Y-%m-%d"))
        created_ids.append(rid)
    log.info("Generated {} standard reminders for profile {}", len(created_ids), profile_id)
    return created_ids


def generate_letter_followup_reminders() -> List[int]:
    """Create reminders for any DRAFT letters awaiting submission for more than 3 days."""
    created = []
    for letter in letter_repo.list_recent(limit=100):
        if letter["status"] != "DRAFT":
            continue
        created_at = datetime.strptime(letter["created_at"], "%Y-%m-%d %H:%M:%S")
        if datetime.now() - created_at > timedelta(days=3):
            due = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
            rid = reminder_repo.create(
                None, f"Follow up: submit letter '{letter['letter_type']}' (ref {letter['reference_number']})", due,
            )
            created.append(rid)
    return created


def export_reminders_to_ics(output_path: Path) -> Path:
    """Export all pending reminders to a standard .ics calendar file."""
    reminders = reminder_repo.list_pending()
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Arntech Automation Tools//EN"]
    for r in reminders:
        try:
            due_date = datetime.strptime(r["due_date"], "%Y-%m-%d").strftime("%Y%m%d")
        except ValueError:
            continue
        lines += [
            "BEGIN:VEVENT",
            f"UID:arntech-reminder-{r['id']}@arntech",
            f"DTSTART;VALUE=DATE:{due_date}",
            f"SUMMARY:{r['title']}",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")
    log.info("Exported {} reminders to {}", len(reminders), output_path)
    return output_path
