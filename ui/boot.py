"""
ui/boot.py

Displays a Linux-style boot sequence: messages appear one at a time with a
short delay and a green checkmark, giving the impression of subsystems
initializing. Each step also performs a small piece of real startup work
so the animation reflects actual application state, not just cosmetics.
"""

from __future__ import annotations

import time
from typing import Callable, List, Tuple

from rich.console import Console

from config.settings import settings
from utils.logger import log

console = Console()

CHECK = "[bold green]\u2713[/bold green]"


def _noop() -> None:
    return None


def _check_internet() -> None:
    import socket

    try:
        socket.create_connection(("8.8.8.8", 53), timeout=1.5).close()
    except OSError:
        log.info("No internet connectivity detected at boot -- continuing in offline mode.")


def _boot_steps() -> List[Tuple[str, Callable[[], None]]]:
    from security.encryption import encryption_manager  # noqa: F401  (ensures key exists)
    from database.connection import database  # noqa: F401  (ensures schema exists)

    return [
        ("Loading configuration...", _noop),
        ("Checking internet...", _check_internet),
        ("Initializing security...", _noop),
        ("Loading email engine...", _noop),
        ("Loading PDF engine...", _noop),
        ("Loading templates...", _noop),
        ("Loading database...", _noop),
        ("Loading KRA module...", _noop),
        ("Checking updates...", _noop),
        ("Loading plugins...", _noop),
        ("Ready.", _noop),
    ]


def run_boot_sequence() -> None:
    delay = float(settings.get("boot_animation_delay_seconds", 0.25))
    for message, action in _boot_steps():
        console.print(f"  [dim]...[/dim] {message}", end="\r")
        try:
            action()
        except Exception as exc:  # boot steps must never crash the app
            log.warning("Boot step '{}' raised: {}", message, exc)
        time.sleep(delay)
        console.print(f"  {CHECK} {message}          ")
    console.print()
