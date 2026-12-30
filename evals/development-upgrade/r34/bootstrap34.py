"""Use the frozen readers, material selection and transport helpers."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "r33"))
import bootstrap33
