"""
database/connection.py

SQLite connection management and schema definition for ARNTECH AUTOMATION
TOOLS. Uses parameterized queries exclusively throughout the application
(see database/repository.py) to protect against SQL injection.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from config.settings import DB_PATH
from utils.logger import log

SCHEMA = """
CREATE TABLE IF NOT EXISTS taxpayer_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    kra_pin TEXT NOT NULL UNIQUE,
    national_id TEXT,
    phone TEXT,
    email TEXT,
    county TEXT,
    address TEXT,
    employer TEXT,
    notes TEXT,
    archived INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER REFERENCES taxpayer_profiles(id) ON DELETE CASCADE,
    doc_type TEXT NOT NULL,
    description TEXT,
    file_path TEXT NOT NULL,
    sha256_hash TEXT NOT NULL,
    registered_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS returns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER REFERENCES taxpayer_profiles(id) ON DELETE CASCADE,
    return_type TEXT NOT NULL,          -- NIL, EMPLOYMENT, RENTAL, BUSINESS
    tax_year TEXT,
    summary_json TEXT,
    pdf_path TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS letters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER REFERENCES taxpayer_profiles(id) ON DELETE CASCADE,
    letter_type TEXT NOT NULL,
    reference_number TEXT UNIQUE,
    body TEXT,
    pdf_path TEXT,
    status TEXT NOT NULL DEFAULT 'DRAFT',   -- DRAFT, SENT, ARCHIVED
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS emails (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER REFERENCES taxpayer_profiles(id) ON DELETE CASCADE,
    recipient TEXT NOT NULL,
    subject TEXT,
    body TEXT,
    attachments_json TEXT,
    status TEXT NOT NULL DEFAULT 'DRAFT',   -- DRAFT, SENT, FAILED
    error_detail TEXT,
    sent_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS credentials (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key_name TEXT NOT NULL UNIQUE,      -- e.g. 'smtp_password'
    encrypted_value TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS audit_trail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT,
    operation TEXT NOT NULL,
    detail TEXT,
    status TEXT NOT NULL DEFAULT 'SUCCESS',
    timestamp TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER REFERENCES taxpayer_profiles(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    due_date TEXT NOT NULL,
    completed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_documents_profile ON documents(profile_id);
CREATE INDEX IF NOT EXISTS idx_returns_profile ON returns(profile_id);
CREATE INDEX IF NOT EXISTS idx_letters_profile ON letters(profile_id);
CREATE INDEX IF NOT EXISTS idx_emails_profile ON emails(profile_id);
CREATE INDEX IF NOT EXISTS idx_reminders_profile ON reminders(profile_id);
"""


class Database:
    """Thin wrapper around a SQLite connection with schema bootstrap."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_schema()

    def _initialize_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA)
            conn.commit()
        log.debug("Database schema verified at {}", self.db_path)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
        finally:
            conn.close()


database = Database()
