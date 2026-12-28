"""Use the original task contracts and R28 receipt validators."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "r28"))
import bootstrap28  # also locates the R20–27 modules
