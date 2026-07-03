"""
config/settings.py

Central configuration for ARNTECH AUTOMATION TOOLS.

Loads defaults, merges with a user-editable YAML config file, and exposes
a single `Settings` object used throughout the application. Also loads
secrets (e.g. SMTP credentials placeholders) from a .env file via
python-dotenv -- actual SMTP passwords are stored encrypted in the
database, never in plaintext config.
"""

from __future__ import annotations

import os
import sys
import platform
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict

import yaml
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Base paths
# ---------------------------------------------------------------------------

APP_NAME = "ARNTECH AUTOMATION TOOLS"
APP_SUBTITLE = "Professional KRA Automation Suite"
APP_VERSION = "1.0.0"
APP_AUTHOR = "Arntech"

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = BASE_DIR / "config"
LOG_DIR = BASE_DIR / "logs"
BACKUP_DIR = BASE_DIR / "backups"
VAULT_DIR = BASE_DIR / "vault" / "storage"
TEMPLATE_DIR = BASE_DIR / "templates"
PLUGIN_DIR = BASE_DIR / "plugins"
DB_PATH = BASE_DIR / "database" / "arntech.db"
USER_CONFIG_PATH = CONFIG_DIR / "user_config.yaml"
SESSION_STATE_PATH = BASE_DIR / "logs" / "session_state.json"
ENV_PATH = BASE_DIR / ".env"

# Ensure runtime directories exist on import.
for directory in (LOG_DIR, BACKUP_DIR, VAULT_DIR, TEMPLATE_DIR, PLUGIN_DIR, DB_PATH.parent):
    directory.mkdir(parents=True, exist_ok=True)

# Load environment variables (non-secret runtime flags only).
load_dotenv(dotenv_path=ENV_PATH, override=False)

DEFAULT_CONFIG: Dict[str, Any] = {
    "theme": "dark",
    "color_mode": "auto",       # auto | always | never
    "high_contrast": False,
    "large_text": False,
    "default_save_folder": str(BASE_DIR / "output"),
    "pdf_logo_path": "",
    "auto_backup": True,
    "auto_backup_interval_hours": 24,
    "dry_run_default": False,
    "smtp": {
        "host": "smtp.gmail.com",
        "port": 587,
        "use_tls": True,
        "username": "",
        # password is never stored here -- see security.credential_store
    },
    "update_check_enabled": True,
    "boot_animation_delay_seconds": 0.25,
}


@dataclass
class Settings:
    """Runtime application settings, merged from defaults + user YAML."""

    data: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.data = self._load()

    # -- loading / saving ---------------------------------------------------

    def _load(self) -> Dict[str, Any]:
        merged = dict(DEFAULT_CONFIG)
        if USER_CONFIG_PATH.exists():
            try:
                with open(USER_CONFIG_PATH, "r", encoding="utf-8") as fh:
                    user_data = yaml.safe_load(fh) or {}
                merged = self._deep_merge(merged, user_data)
            except (yaml.YAMLError, OSError):
                # Fall back to defaults; caller may log this via loguru.
                pass
        else:
            self._write(merged)
        return merged

    @staticmethod
    def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
        result = dict(base)
        for key, value in override.items():
            if isinstance(value, dict) and isinstance(result.get(key), dict):
                result[key] = Settings._deep_merge(result[key], value)
            else:
                result[key] = value
        return result

    def _write(self, data: Dict[str, Any]) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with open(USER_CONFIG_PATH, "w", encoding="utf-8") as fh:
            yaml.safe_dump(data, fh, default_flow_style=False, sort_keys=False)

    def save(self) -> None:
        """Persist current settings to the user YAML config file."""
        self._write(self.data)

    # -- access helpers -------------------------------------------------

    def get(self, dotted_key: str, fallback: Any = None) -> Any:
        node: Any = self.data
        for part in dotted_key.split("."):
            if isinstance(node, dict) and part in node:
                node = node[part]
            else:
                return fallback
        return node

    def set(self, dotted_key: str, value: Any) -> None:
        parts = dotted_key.split(".")
        node = self.data
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = value

    # -- system info ------------------------------------------------------

    @staticmethod
    def system_info() -> Dict[str, str]:
        return {
            "os": f"{platform.system()} {platform.release()}",
            "python_version": sys.version.split()[0],
            "machine": platform.machine(),
        }


settings = Settings()
