"""Use existing strict parsers, host adapters and historical questions."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for directory in ("r20", "r21", "r22", "r23"):
    path = str(HERE.parent / directory)
    if path not in sys.path:
        sys.path.insert(0, path)
