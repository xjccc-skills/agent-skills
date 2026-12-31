"""Load the frozen evaluation, session and material helpers."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "r36"))
import bootstrap36
