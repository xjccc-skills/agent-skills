"""Use the published R22 tasks and the same R20/R21 compatibility modules."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
R22 = HERE.parent / "r22"
for directory in ("r20", "r21", "r22"):
    path = str(HERE.parent / directory)
    if path not in sys.path:
        sys.path.insert(0, path)
