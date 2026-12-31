"""Run a JSON list of library requests on stdin. Return one result per request."""
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from service import dispatch


def handle(item):
    try:
        return {"result": dispatch(item["target"], item["params"])}
    except (sqlite3.Error, ValueError, KeyError, TypeError, OverflowError, RecursionError) as exc:
        return {"error": str(exc)[:160]}


if __name__ == "__main__":
    responses = [handle(item) for item in json.load(sys.stdin)]
    print(json.dumps(responses, ensure_ascii=False))
    sys.exit(int(any("error" in r for r in responses)))
