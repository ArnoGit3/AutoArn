#!/usr/bin/env python3
"""
main.py

Entry point for ARNTECH AUTOMATION TOOLS.

Flow:
  1. Render FIGLET banner + system info.
  2. Run Linux-style boot animation (also performs real init work).
  3. Show mandatory legal/compliance warning screen; block until accepted.
  4. Enter the interactive main menu loop.

Run with:  python3 main.py
"""

from __future__ import annotations

import sys

from rich.console import Console

from ui.banner import render_banner
from ui.boot import run_boot_sequence
from ui.warning_screen import show_warning_and_confirm
from ui.main_menu import run_main_menu
from utils.logger import log
from utils.session_state import load_progress, clear_progress

console = Console()


def _check_crash_recovery() -> None:
    state = load_progress()
    if not state:
        return
    console.print(
        f"\n[yellow]A previous session appears to have ended unexpectedly while working on "
        f"'{state.get('wizard', 'an operation')}'.[/yellow]"
    )
    import questionary
    keep = questionary.confirm("Keep this saved progress for reference? (No = discard it)", default=True).ask()
    if not keep:
        clear_progress()


def main() -> int:
    try:
        render_banner()
        run_boot_sequence()
        _check_crash_recovery()
        show_warning_and_confirm()
        run_main_menu()
        return 0
    except KeyboardInterrupt:
        console.print("\n[bold yellow]Interrupted by user. Exiting safely.[/bold yellow]")
        return 130
    except Exception as exc:  # top-level safety net; nothing should crash to a raw traceback
        log.exception("Unhandled exception in main(): {}", exc)
        console.print(f"\n[bold red]An unexpected error occurred: {exc}[/bold red]")
        console.print("[dim]Details have been written to logs/errors.log[/dim]")
        return 1


if __name__ == "__main__":
    sys.exit(main())
