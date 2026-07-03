"""
security/encryption.py

Handles encryption at rest for sensitive taxpayer and credential data.

Design:
  - A master key is generated once on first run and stored in
    `security/master.key` with 0600 permissions (Linux). This file is the
    single point of trust; back it up alongside the database.
  - All sensitive fields (PIN, National ID, phone, email, SMTP password,
    document paths, etc.) are encrypted with Fernet (AES-128-CBC + HMAC)
    before being written to SQLite.
  - Hashing (SHA-256) is used separately for document integrity checks
    (see security.hashing) -- hashing is one-way and NOT used for fields
    that need to be decrypted later.

No password or sensitive value is ever stored in plaintext.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from config.settings import BASE_DIR
from utils.logger import log

_KEY_DIR = BASE_DIR / "security"
_KEY_PATH = _KEY_DIR / "master.key"


class EncryptionError(Exception):
    """Raised when encryption or decryption fails."""


class EncryptionManager:
    """Wraps a Fernet cipher backed by a locally-stored master key."""

    def __init__(self, key_path: Path = _KEY_PATH) -> None:
        self._key_path = key_path
        self._fernet = Fernet(self._load_or_create_key())

    # -- key management -------------------------------------------------

    def _load_or_create_key(self) -> bytes:
        self._key_path.parent.mkdir(parents=True, exist_ok=True)
        if self._key_path.exists():
            return self._key_path.read_bytes()

        key = Fernet.generate_key()
        self._key_path.write_bytes(key)
        try:
            # Restrict to owner read/write only, matching Linux best practice
            # for secret material.
            os.chmod(self._key_path, stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            log.warning("Could not set restrictive permissions on master.key")
        log.info("Generated new master encryption key at {}", self._key_path)
        return key

    # -- public API -------------------------------------------------------

    def cipher(self) -> Fernet:
        """Expose the underlying Fernet cipher for callers that need raw
        byte-level encrypt/decrypt (e.g. the document vault encrypting
        whole files rather than short text fields)."""
        return self._fernet

    def encrypt(self, plaintext: str) -> str:
        """Encrypt a string and return a URL-safe base64 token as str."""
        if not plaintext:
            return ""
        token = self._fernet.encrypt(plaintext.encode("utf-8"))
        return token.decode("utf-8")

    def decrypt(self, token: str) -> str:
        """Decrypt a token previously produced by `encrypt`."""
        if not token:
            return ""
        try:
            plaintext = self._fernet.decrypt(token.encode("utf-8"))
            return plaintext.decode("utf-8")
        except InvalidToken as exc:
            log.error("Failed to decrypt value: invalid token or wrong key")
            raise EncryptionError("Decryption failed: invalid token or corrupted data") from exc

    def rotate_key(self, new_key_path: Path | None = None) -> None:
        """
        Generate a brand new key. NOTE: existing encrypted data must be
        re-encrypted with the new key by the caller (decrypt with the old
        cipher, encrypt with the new one) -- this method only swaps keys.
        """
        new_key = Fernet.generate_key()
        target = new_key_path or self._key_path
        target.write_bytes(new_key)
        self._fernet = Fernet(new_key)
        log.info("Encryption key rotated")


# Module-level singleton used by the rest of the application.
encryption_manager = EncryptionManager()
