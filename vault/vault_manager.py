"""
vault/vault_manager.py

Encrypted document vault: securely stores copies of uploaded taxpayer
documents (P9s, PIN certificates, IDs, business registration, etc.)
inside VAULT_DIR, encrypting file bytes at rest with the same
EncryptionManager used for database fields. Also handles SHA-256 hashing,
duplicate detection, search, and registration in the `documents` table.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import List

from config.settings import VAULT_DIR
from security.encryption import encryption_manager
from security.hashing import hash_file
from security.validation import sanitize_filename
from database.repository import document_repo
from utils.logger import log, audit_event

DOCUMENT_TYPES = [
    "National ID", "PIN Certificate", "P9 Form", "Business Registration Certificate",
    "Lease Agreement", "Title Deed", "Supporting Letter", "Other",
]


@dataclass
class VaultDocument:
    id: int
    profile_id: int
    doc_type: str
    description: str
    file_path: str
    sha256_hash: str
    registered_at: str


class VaultError(Exception):
    pass


def store_document(profile_id: int, source_path: Path, doc_type: str, description: str) -> VaultDocument:
    """
    Copy a file into the encrypted vault, hash it for integrity, and
    register it against the taxpayer profile.
    """
    source_path = Path(source_path).expanduser()
    if not source_path.exists() or not source_path.is_file():
        raise VaultError(f"Source file not found: {source_path}")

    file_hash = hash_file(source_path)

    existing = [d for d in document_repo.list_for_profile(profile_id) if d["sha256_hash"] == file_hash]
    if existing:
        log.info("Duplicate document detected for profile {} (hash {}); reusing existing entry.", profile_id, file_hash[:12])

    safe_name = sanitize_filename(f"{profile_id}_{uuid.uuid4().hex[:8]}_{source_path.name}")
    vault_target = VAULT_DIR / f"{safe_name}.enc"

    plaintext_bytes = source_path.read_bytes()
    cipher = encryption_manager.cipher()
    token = cipher.encrypt(plaintext_bytes)
    vault_target.write_bytes(token)

    doc_id = document_repo.register(
        profile_id=profile_id, doc_type=doc_type, description=description,
        file_path=str(vault_target), sha256_hash=file_hash,
    )
    audit_event("system", "VAULT_DOCUMENT_STORED", f"doc_id={doc_id} type={doc_type} hash={file_hash[:12]}")
    log.info("Stored document {} ({}) in vault for profile {}", doc_id, doc_type, profile_id)

    row = [d for d in document_repo.list_for_profile(profile_id) if d["id"] == doc_id][0]
    return VaultDocument(**row)


def retrieve_document(vault_path: str, destination_dir: Path) -> Path:
    """Decrypt a vault file and write a plaintext copy to destination_dir for viewing/export."""
    vault_file = Path(vault_path)
    if not vault_file.exists():
        raise VaultError(f"Vault file missing: {vault_file}")

    token = vault_file.read_bytes()
    cipher = encryption_manager.cipher()
    plaintext = cipher.decrypt(token)

    destination_dir.mkdir(parents=True, exist_ok=True)
    out_path = destination_dir / sanitize_filename(vault_file.name.replace(".enc", ""))
    out_path.write_bytes(plaintext)
    return out_path


def list_documents(profile_id: int) -> List[dict]:
    return document_repo.list_for_profile(profile_id)


def search_documents(query: str) -> List[dict]:
    return document_repo.search(query)
