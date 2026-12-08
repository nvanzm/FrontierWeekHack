"""
Repo-root discovery and .env loading, shared by every entry point.

Load the environment BEFORE importing the Azure SDK (tracing variables are read at import time), so entry points
call load_environment() first.
"""

import contextlib
import sys
from pathlib import Path

from dotenv import load_dotenv


class Environment:
    """Finds the repository root and loads its .env; makes the console safe for non-ASCII output."""

    def __init__(self, module_file: str = __file__):
        self._here = Path(module_file).resolve()

    def find_root(self) -> Path:
        """The nearest parent folder that contains a .env (where deploy.sh wrote it); else the repository root."""
        for parent in self._here.parents:
            if (parent / ".env").exists():
                return parent
        return self._here.parents[3]  # <repo>/qradar/backend/qradar_core/env.py -> <repo>

    def load(self) -> Path:
        """Load <root>/.env (existing environment variables win) and return the root. Safe to call repeatedly."""
        root = self.find_root()
        load_dotenv(root / ".env")
        return root

    @staticmethod
    def ensure_utf8_console() -> None:
        """Windows consoles default to cp1252; make print() of emoji and € safe."""
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                with contextlib.suppress(Exception):
                    stream.reconfigure(encoding="utf-8", errors="replace")


_ENVIRONMENT = Environment()
load_environment = _ENVIRONMENT.load
ensure_utf8_console = _ENVIRONMENT.ensure_utf8_console
