"""
utils/backup_manager.py

Backs up the SQLite database (and optionally the vault + master key) into
a timestamped archive under BACKUP_DIR, and restores from one.
"""

from __future__ import annotations

import shutil
import zipfile
from datetime import datetime
from pathlib import Path
from typing import List

from config.settings import BACKUP_DIR, DB_PATH, VAULT_DIR
from security.encryption import _KEY_PATH
from utils.logger import log, audit_event


def create_backup(include_vault: bool = True) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = BACKUP_DIR / f"arntech_backup_{timestamp}.zip"
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(backup_path, "w", zipfile.ZIP_DEFLATED) as zf:
        if DB_PATH.exists():
            zf.write(DB_PATH, arcname="database/arntech.db")
        if _KEY_PATH.exists():
            zf.write(_KEY_PATH, arcname="security/master.key")
        if include_vault and VAULT_DIR.exists():
            for file in VAULT_DIR.rglob("*"):
                if file.is_file():
                    zf.write(file, arcname=f"vault/storage/{file.name}")

    audit_event("system", "BACKUP_CREATED", f"path={backup_path}")
    log.info("Backup created at {}", backup_path)
    return backup_path


def list_backups() -> List[Path]:
    if not BACKUP_DIR.exists():
        return []
    return sorted(BACKUP_DIR.glob("arntech_backup_*.zip"), reverse=True)


def restore_backup(backup_path: Path) -> None:
    """
    Restore database, master key, and vault contents from a backup zip.
    NOTE: this overwrites the current database and master key -- callers
    must confirm with the user before calling this (irreversible).
    """
    backup_path = Path(backup_path)
    if not backup_path.exists():
        raise FileNotFoundError(f"Backup file not found: {backup_path}")

    with zipfile.ZipFile(backup_path, "r") as zf:
        for member in zf.namelist():
            if member.startswith("database/"):
                target = DB_PATH
            elif member.startswith("security/"):
                target = _KEY_PATH
            elif member.startswith("vault/storage/"):
                target = VAULT_DIR / Path(member).name
            else:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(member) as source, open(target, "wb") as dest:
                shutil.copyfileobj(source, dest)

    audit_event("system", "BACKUP_RESTORED", f"path={backup_path}", status="WARNING")
    log.warning("Database and vault restored from backup {}", backup_path)
