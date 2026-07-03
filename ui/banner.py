"""
ui/banner.py

Renders the startup FIGLET banner and system information block.
"""

from __future__ import annotations

from datetime import datetime

import pyfiglet
from rich.console import Console
from rich.panel import Panel
from rich.align import Align
from rich.text import Text

from config.settings import APP_NAME, APP_SUBTITLE, APP_VERSION, APP_AUTHOR, Settings

console = Console()


def clear_screen() -> None:
    console.clear()


def render_banner() -> None:
    """Clear the terminal and display the ARNTECH figlet banner + info block."""
    clear_screen()

    fig = pyfiglet.Figlet(font="slant")
    banner_text = fig.renderText(APP_NAME)

    banner = Text(banner_text, style="bold green")
    console.print(Align.center(banner))

    sys_info = Settings.system_info()
    now = datetime.now()

    info_lines = [
        f"[bold white]{APP_SUBTITLE}[/bold white]",
        f"Version: [cyan]{APP_VERSION}[/cyan]      Author: [cyan]{APP_AUTHOR}[/cyan]",
        f"Date: [yellow]{now.strftime('%Y-%m-%d')}[/yellow]      Time: [yellow]{now.strftime('%H:%M:%S')}[/yellow]",
        f"OS: [magenta]{sys_info['os']}[/magenta]      Python: [magenta]{sys_info['python_version']}[/magenta]",
    ]
    panel = Panel(
        "\n".join(info_lines),
        border_style="green",
        title="[bold]System Information[/bold]",
        expand=False,
    )
    console.print(Align.center(panel))
    console.print()
