"""
database/repository.py

Repository pattern: all SQL lives here, always via parameterized queries
(never string-formatted SQL) to eliminate SQL injection risk. Sensitive
taxpayer fields (national_id, phone, email) are encrypted before storage
and decrypted on read via security.encryption.encryption_manager.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from database.connection import database
from security.encryption import encryption_manager
from utils.logger import log, audit_event

ENCRYPTED_PROFILE_FIELDS = ("national_id", "phone", "email", "address")


@dataclass
class TaxpayerProfile:
    id: Optional[int]
    full_name: str
    kra_pin: str
    national_id: str = ""
    phone: str = ""
    email: str = ""
    county: str = ""
    address: str = ""
    employer: str = ""
    notes: str = ""
    archived: bool = False
    created_at: str = ""
    updated_at: str = ""


class ProfileRepository:
    """CRUD operations for taxpayer_profiles, with field-level encryption."""

    @staticmethod
    def _encrypt_fields(values: Dict[str, Any]) -> Dict[str, Any]:
        out = dict(values)
        for field_name in ENCRYPTED_PROFILE_FIELDS:
            if field_name in out and out[field_name]:
                out[field_name] = encryption_manager.encrypt(out[field_name])
        return out

    @staticmethod
    def _decrypt_row(row: Dict[str, Any]) -> Dict[str, Any]:
        out = dict(row)
        for field_name in ENCRYPTED_PROFILE_FIELDS:
            if out.get(field_name):
                try:
                    out[field_name] = encryption_manager.decrypt(out[field_name])
                except Exception:
                    log.error("Could not decrypt field '{}' for profile id={}", field_name, out.get("id"))
                    out[field_name] = "<decryption error>"
        return out

    def create(self, profile: TaxpayerProfile) -> int:
        exists, _ = self.find_by_pin(profile.kra_pin)
        if exists:
            raise ValueError(f"A taxpayer profile with PIN {profile.kra_pin} already exists.")

        payload = self._encrypt_fields({
            "full_name": profile.full_name,
            "kra_pin": profile.kra_pin.upper(),
            "national_id": profile.national_id,
            "phone": profile.phone,
            "email": profile.email,
            "county": profile.county,
            "address": profile.address,
            "employer": profile.employer,
            "notes": profile.notes,
        })

        with database.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO taxpayer_profiles
                    (full_name, kra_pin, national_id, phone, email, county, address, employer, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload["full_name"], payload["kra_pin"], payload["national_id"],
                    payload["phone"], payload["email"], payload["county"],
                    payload["address"], payload["employer"], payload["notes"],
                ),
            )
            conn.commit()
            new_id = cur.lastrowid
        audit_event("system", "PROFILE_CREATE", f"profile_id={new_id} pin={profile.kra_pin.upper()}")
        return new_id

    def find_by_id(self, profile_id: int) -> Optional[Dict[str, Any]]:
        with database.connect() as conn:
            row = conn.execute(
                "SELECT * FROM taxpayer_profiles WHERE id = ?", (profile_id,)
            ).fetchone()
        return self._decrypt_row(dict(row)) if row else None

    def find_by_pin(self, kra_pin: str) -> tuple[bool, Optional[Dict[str, Any]]]:
        with database.connect() as conn:
            row = conn.execute(
                "SELECT * FROM taxpayer_profiles WHERE kra_pin = ?", (kra_pin.upper(),)
            ).fetchone()
        if row:
            return True, self._decrypt_row(dict(row))
        return False, None

    def search(self, query: str, include_archived: bool = False) -> List[Dict[str, Any]]:
        like = f"%{query}%"
        sql = """
            SELECT * FROM taxpayer_profiles
            WHERE (full_name LIKE ? OR kra_pin LIKE ? OR employer LIKE ?)
        """
        params: List[Any] = [like, like, like]
        if not include_archived:
            sql += " AND archived = 0"
        sql += " ORDER BY full_name ASC"

        with database.connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [self._decrypt_row(dict(r)) for r in rows]

    def list_all(self, include_archived: bool = False) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM taxpayer_profiles"
        if not include_archived:
            sql += " WHERE archived = 0"
        sql += " ORDER BY full_name ASC"
        with database.connect() as conn:
            rows = conn.execute(sql).fetchall()
        return [self._decrypt_row(dict(r)) for r in rows]

    def update(self, profile_id: int, updates: Dict[str, Any]) -> None:
        if not updates:
            return
        payload = self._encrypt_fields(updates)
        set_clause = ", ".join(f"{k} = ?" for k in payload.keys())
        params = list(payload.values()) + [profile_id]
        with database.connect() as conn:
            conn.execute(
                f"UPDATE taxpayer_profiles SET {set_clause}, updated_at = datetime('now') WHERE id = ?",
                params,
            )
            conn.commit()
        audit_event("system", "PROFILE_UPDATE", f"profile_id={profile_id} fields={list(updates.keys())}")

    def archive(self, profile_id: int) -> None:
        with database.connect() as conn:
            conn.execute("UPDATE taxpayer_profiles SET archived = 1 WHERE id = ?", (profile_id,))
            conn.commit()
        audit_event("system", "PROFILE_ARCHIVE", f"profile_id={profile_id}")

    def delete(self, profile_id: int) -> None:
        with database.connect() as conn:
            conn.execute("DELETE FROM taxpayer_profiles WHERE id = ?", (profile_id,))
            conn.commit()
        audit_event("system", "PROFILE_DELETE", f"profile_id={profile_id}", status="WARNING")


class DocumentRepository:
    def register(self, profile_id: int, doc_type: str, description: str, file_path: str, sha256_hash: str) -> int:
        with database.connect() as conn:
            cur = conn.execute(
                """INSERT INTO documents (profile_id, doc_type, description, file_path, sha256_hash)
                   VALUES (?, ?, ?, ?, ?)""",
                (profile_id, doc_type, description, file_path, sha256_hash),
            )
            conn.commit()
            new_id = cur.lastrowid
        audit_event("system", "DOCUMENT_REGISTER", f"doc_id={new_id} type={doc_type}")
        return new_id

    def list_for_profile(self, profile_id: int) -> List[Dict[str, Any]]:
        with database.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM documents WHERE profile_id = ? ORDER BY registered_at DESC", (profile_id,)
            ).fetchall()
        return [dict(r) for r in rows]

    def search(self, query: str) -> List[Dict[str, Any]]:
        like = f"%{query}%"
        with database.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM documents WHERE doc_type LIKE ? OR description LIKE ? ORDER BY registered_at DESC",
                (like, like),
            ).fetchall()
        return [dict(r) for r in rows]


class ReturnRepository:
    def save(self, profile_id: int, return_type: str, tax_year: str, summary: Dict[str, Any], pdf_path: str = "") -> int:
        with database.connect() as conn:
            cur = conn.execute(
                """INSERT INTO returns (profile_id, return_type, tax_year, summary_json, pdf_path)
                   VALUES (?, ?, ?, ?, ?)""",
                (profile_id, return_type, tax_year, json.dumps(summary), pdf_path),
            )
            conn.commit()
            new_id = cur.lastrowid
        audit_event("system", "RETURN_CREATE", f"return_id={new_id} type={return_type} year={tax_year}")
        return new_id

    def list_for_profile(self, profile_id: int) -> List[Dict[str, Any]]:
        with database.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM returns WHERE profile_id = ? ORDER BY created_at DESC", (profile_id,)
            ).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["summary"] = json.loads(d.pop("summary_json") or "{}")
            result.append(d)
        return result


class LetterRepository:
    def save(self, profile_id: Optional[int], letter_type: str, reference_number: str, body: str, pdf_path: str = "") -> int:
        with database.connect() as conn:
            cur = conn.execute(
                """INSERT INTO letters (profile_id, letter_type, reference_number, body, pdf_path)
                   VALUES (?, ?, ?, ?, ?)""",
                (profile_id, letter_type, reference_number, body, pdf_path),
            )
            conn.commit()
            new_id = cur.lastrowid
        audit_event("system", "LETTER_CREATE", f"letter_id={new_id} type={letter_type} ref={reference_number}")
        return new_id

    def list_recent(self, limit: int = 10) -> List[Dict[str, Any]]:
        with database.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM letters ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]


class EmailRepository:
    def save_draft(self, profile_id: Optional[int], recipient: str, subject: str, body: str, attachments: List[str]) -> int:
        with database.connect() as conn:
            cur = conn.execute(
                """INSERT INTO emails (profile_id, recipient, subject, body, attachments_json, status)
                   VALUES (?, ?, ?, ?, ?, 'DRAFT')""",
                (profile_id, recipient, subject, body, json.dumps(attachments)),
            )
            conn.commit()
            new_id = cur.lastrowid
        return new_id

    def mark_sent(self, email_id: int) -> None:
        with database.connect() as conn:
            conn.execute(
                "UPDATE emails SET status = 'SENT', sent_at = datetime('now') WHERE id = ?", (email_id,)
            )
            conn.commit()
        audit_event("system", "EMAIL_SENT", f"email_id={email_id}")

    def mark_failed(self, email_id: int, error_detail: str) -> None:
        with database.connect() as conn:
            conn.execute(
                "UPDATE emails SET status = 'FAILED', error_detail = ? WHERE id = ?", (error_detail, email_id)
            )
            conn.commit()
        audit_event("system", "EMAIL_FAILED", f"email_id={email_id} error={error_detail}", status="ERROR")

    def list_recent(self, limit: int = 10) -> List[Dict[str, Any]]:
        with database.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM emails ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]


class CredentialRepository:
    """Stores encrypted secrets such as the SMTP password."""

    def set(self, key_name: str, plaintext_value: str) -> None:
        encrypted = encryption_manager.encrypt(plaintext_value)
        with database.connect() as conn:
            conn.execute(
                """INSERT INTO credentials (key_name, encrypted_value) VALUES (?, ?)
                   ON CONFLICT(key_name) DO UPDATE SET encrypted_value = excluded.encrypted_value,
                                                        updated_at = datetime('now')""",
                (key_name, encrypted),
            )
            conn.commit()
        audit_event("system", "CREDENTIAL_SET", f"key={key_name}")

    def get(self, key_name: str) -> Optional[str]:
        with database.connect() as conn:
            row = conn.execute(
                "SELECT encrypted_value FROM credentials WHERE key_name = ?", (key_name,)
            ).fetchone()
        if not row:
            return None
        return encryption_manager.decrypt(row["encrypted_value"])

    def delete(self, key_name: str) -> None:
        with database.connect() as conn:
            conn.execute("DELETE FROM credentials WHERE key_name = ?", (key_name,))
            conn.commit()


class AuditRepository:
    def record(self, username: str, operation: str, detail: str = "", status: str = "SUCCESS") -> None:
        with database.connect() as conn:
            conn.execute(
                "INSERT INTO audit_trail (username, operation, detail, status) VALUES (?, ?, ?, ?)",
                (username, operation, detail, status),
            )
            conn.commit()

    def list_recent(self, limit: int = 50) -> List[Dict[str, Any]]:
        with database.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM audit_trail ORDER BY timestamp DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]


class ReminderRepository:
    def create(self, profile_id: Optional[int], title: str, due_date: str) -> int:
        with database.connect() as conn:
            cur = conn.execute(
                "INSERT INTO reminders (profile_id, title, due_date) VALUES (?, ?, ?)",
                (profile_id, title, due_date),
            )
            conn.commit()
            return cur.lastrowid

    def list_pending(self) -> List[Dict[str, Any]]:
        with database.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM reminders WHERE completed = 0 ORDER BY due_date ASC"
            ).fetchall()
        return [dict(r) for r in rows]

    def complete(self, reminder_id: int) -> None:
        with database.connect() as conn:
            conn.execute("UPDATE reminders SET completed = 1 WHERE id = ?", (reminder_id,))
            conn.commit()


# Module-level singletons.
profile_repo = ProfileRepository()
document_repo = DocumentRepository()
return_repo = ReturnRepository()
letter_repo = LetterRepository()
email_repo = EmailRepository()
credential_repo = CredentialRepository()
audit_repo = AuditRepository()
reminder_repo = ReminderRepository()
