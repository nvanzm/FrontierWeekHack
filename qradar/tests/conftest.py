import sys
from pathlib import Path

QRADAR_DIR = Path(__file__).resolve().parents[1]
for sub in ("challenge-1-build", "challenge-4-deploy", "challenge-3-evaluate"):
    path = str(QRADAR_DIR / sub)
    if path not in sys.path:
        sys.path.insert(0, path)
