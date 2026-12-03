"""Dependency container passed to every MCP handler. Built once per application."""

from dataclasses import dataclass

from .config import Settings
from .store import Store


@dataclass
class Services:
    settings: Settings
    store: Store
