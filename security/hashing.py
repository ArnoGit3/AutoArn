"""
security/hashing.py

One-way SHA-256 hashing used for:
  - Document integrity verification (vault, document registration)
  - Detecting duplicate uploaded files

This is NOT used for anything that must be recovered (use encryption.py
for that). Hashing is deliberately irreversible.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

_CHUNK_SIZE = 65536  # 64 KB, streamed to keep memory flat for large files


def hash_file(path: str | Path) -> str:
    """Return the SHA-256 hex digest of a file's contents."""
    sha256 = hashlib.sha256()
    path = Path(path)
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"Cannot hash missing file: {path}")

    with open(path, "rb") as fh:
        while chunk := fh.read(_CHUNK_SIZE):
            sha256.update(chunk)
    return sha256.hexdigest()


def hash_text(value: str) -> str:
    """Return the SHA-256 hex digest of a text string (e.g. for dedup checks)."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def verify_file_hash(path: str | Path, expected_hash: str) -> bool:
    """Return True if the file's current SHA-256 hash matches expected_hash."""
    try:
        return hash_file(path) == expected_hash
    except FileNotFoundError:
        return False
