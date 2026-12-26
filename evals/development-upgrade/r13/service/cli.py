import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from api import dispatch

if __name__ == "__main__":
    print(json.dumps([dispatch(**item) for item in json.load(sys.stdin)], allow_nan=False))
