"""Resolve the versioned evaluators without changing the R30 checkout."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "r30"))
import bootstrap30
