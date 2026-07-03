"""
plugins/plugin_manager.py

Simple plugin architecture. Any .py file placed in the `plugins/`
directory that defines a top-level `register(menu_registry)` function is
automatically discovered and loaded at startup. This lets future KRA
modules (VAT, PAYE, Withholding Tax, etc.) be added without modifying
the core application.

Plugin contract:
    def register(menu_registry: "PluginMenuRegistry") -> None:
        menu_registry.add_menu_item("My New Feature", my_feature_entrypoint)

Where `my_feature_entrypoint` is a zero-argument callable (typically a
Rich/questionary screen function, following the same pattern as the
built-in ui/*.py screens).
"""

from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Tuple

from config.settings import PLUGIN_DIR
from utils.logger import log


@dataclass
class PluginMenuRegistry:
    items: List[Tuple[str, Callable[[], None]]] = field(default_factory=list)

    def add_menu_item(self, label: str, handler: Callable[[], None]) -> None:
        self.items.append((label, handler))


def discover_plugins() -> PluginMenuRegistry:
    registry = PluginMenuRegistry()
    PLUGIN_DIR.mkdir(parents=True, exist_ok=True)

    for plugin_file in sorted(PLUGIN_DIR.glob("*.py")):
        if plugin_file.name.startswith("_") or plugin_file.name == "plugin_manager.py":
            continue
        try:
            module_name = f"arntech_plugin_{plugin_file.stem}"
            spec = importlib.util.spec_from_file_location(module_name, plugin_file)
            if not spec or not spec.loader:
                continue
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            spec.loader.exec_module(module)

            if hasattr(module, "register"):
                module.register(registry)
                log.info("Loaded plugin: {}", plugin_file.name)
            else:
                log.warning("Plugin {} has no register() function -- skipped.", plugin_file.name)
        except Exception as exc:
            log.error("Failed to load plugin {}: {}", plugin_file.name, exc)

    return registry
