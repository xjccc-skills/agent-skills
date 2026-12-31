"""Import the existing audited adapters, parsers and regression tasks."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
for directory in ("r20", "r21", "r22", "r23", "r24", "r25", "r26", "r27"):
    path = str(HERE.parent / directory)
    if path not in sys.path:
        sys.path.insert(0, path)
