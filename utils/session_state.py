"""
utils/session_state.py

Lightweight crash-recovery support: wizards can call `save_progress()`
periodically with a snapshot of their in-progress data; on next startup,
`load_progress()` lets the app offer to resume. State is stored as plain
JSON (non-sensitive scratch data only -- never store raw PINs/passwords
here; those belong in the encrypted DB).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from config.settings import SESSION_STATE_PATH
from utils.logger import log


def save_progress(wizard_name: str, data: Dict[str, Any]) -> None:
    SESSION_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {"wizard": wizard_name, "data": data}
    SESSION_STATE_PATH.write_text(json.dumps(payload, default=str), encoding="utf-8")
    log.debug("Saved session progress for wizard '{}'", wizard_name)


def load_progress() -> Optional[Dict[str, Any]]:
    if not SESSION_STATE_PATH.exists():
        return None
    try:
        return json.loads(SESSION_STATE_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        log.warning("Could not read session state: {}", exc)
        return None


def clear_progress() -> None:
    if SESSION_STATE_PATH.exists():
        SESSION_STATE_PATH.unlink()
