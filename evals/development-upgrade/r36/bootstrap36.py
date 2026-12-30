"""Reuse the frozen three-blank papers, routing, scoring and transport."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "r35"))
import bootstrap35
