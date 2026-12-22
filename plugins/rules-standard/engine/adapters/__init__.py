"""Per-tool adapters: parse a hook payload into an Event, render a Decision into the tool's output protocol."""
from __future__ import annotations

import importlib

NAMES = ("claude", "gemini", "antigravity", "codex")


def get_adapter(name: str):
    if name not in NAMES:
        raise KeyError(f"unknown adapter '{name}'")
    return importlib.import_module(f"adapters.{name}")
