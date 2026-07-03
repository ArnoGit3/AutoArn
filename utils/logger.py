"""
utils/logger.py

Central logging configuration using loguru. Produces:
  - logs/arntech.log        rotating general application log
  - logs/audit.log          append-only audit trail (security-relevant events)
  - logs/errors.log         errors and exceptions only

All modules should `from utils.logger import log, audit_log` rather than
configuring their own loguru sinks.
"""

from __future__ import annotations

import sys
from pathlib import Path

from loguru import logger

from config.settings import LOG_DIR

_GENERAL_LOG = LOG_DIR / "arntech.log"
_AUDIT_LOG = LOG_DIR / "audit.log"
_ERROR_LOG = LOG_DIR / "errors.log"


def _configure() -> "logger":
    logger.remove()  # remove default stderr handler; we define our own

    # Quiet console handler (only warnings and above show on screen so the
    # rich UI isn't cluttered by routine debug/info logs).
    logger.add(
        sys.stderr,
        level="WARNING",
        format="<level>{level: <8}</level> | {message}",
        colorize=True,
    )

    # General rotating file log.
    logger.add(
        _GENERAL_LOG,
        level="DEBUG",
        rotation="5 MB",
        retention="90 days",
        compression="zip",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
        enqueue=True,
        backtrace=False,
        diagnose=False,
    )

    # Errors-only file log.
    logger.add(
        _ERROR_LOG,
        level="ERROR",
        rotation="5 MB",
        retention="180 days",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
        enqueue=True,
    )

    return logger


log = _configure()


def audit_event(user: str, operation: str, detail: str = "", status: str = "SUCCESS") -> None:
    """
    Append an entry to the audit trail log (and, separately, the database
    audit_trail table -- see database.repository.AuditRepository).

    This file-based log is a durable, append-only backstop even if the
    database is unavailable.
    """
    Path(_AUDIT_LOG).parent.mkdir(parents=True, exist_ok=True)
    with open(_AUDIT_LOG, "a", encoding="utf-8") as fh:
        from datetime import datetime

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        fh.write(f"{timestamp} | user={user} | op={operation} | status={status} | {detail}\n")
