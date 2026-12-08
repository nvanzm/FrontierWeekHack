"""
Repo-root discovery and .env loading, shared by every challenge script.

The factory template copies this logic into each script; here it lives in one place. Load the environment BEFORE
importing the Azure SDK (tracing variables are read at import time), so scripts call load_environment() first.
"""

import contextlib
from pathlib import Path

from dotenv import load_dotenv


def find_repo_root() -> Path:
    """The nearest parent folder that contains a .env (where deploy.sh wrote it); else the repository root."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / ".env").exists():
            return parent
    return here.parents[3]   # <repo>/qradar/backend/qradar_core/env.py -> <repo>


def load_environment() -> Path:
    """Load <root>/.env (existing environment variables win) and return the root. Safe to call repeatedly."""
    root = find_repo_root()
    load_dotenv(root / ".env")
    return root


def ensure_utf8_console() -> None:
    """Windows consoles default to cp1252; make print() of emoji and € safe."""
    import sys

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            with contextlib.suppress(Exception):
                stream.reconfigure(encoding="utf-8", errors="replace")
