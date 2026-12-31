"""Use the historical readers without modifying their frozen source files."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "r29"))
import bootstrap29
