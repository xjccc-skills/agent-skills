"""Reuse the unmodified R31 generator, original task contracts and strict scoring."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "r31"))
import bootstrap31
