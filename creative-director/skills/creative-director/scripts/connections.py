"""Find visual joins across a whole inventory of observations. No image uploads."""
import argparse
import json
from heapq import nlargest
from itertools import combinations
from math import hypot
from pathlib import Path


def validate(rows):
    if not isinstance(rows, list) or not 1 <= len(rows) <= 512:
        raise ValueError("supply 1–512 observations")
    seen = set()
    for i, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError(f"row {i} must be an object")
        label = row.get("id")
        if not isinstance(label, str) or not label.strip() or label in seen:
            raise ValueError(f"row {i} needs a unique string id")
        seen.add(label)
        for field in ("scene", "subject", "shape", "color", "phase"):
            if field in row and (not isinstance(row[field], str) or not row[field].strip()):
                raise ValueError(f"row {i} needs a nonempty {field} label or no field")
        if type(row.get("protected", False)) is not bool:
            raise ValueError(f"row {i} needs a boolean protected flag")
        if "anchor" in row:
            xy = row["anchor"]
            if not (isinstance(xy, list) and len(xy) == 2 and
                    all(type(x) in (int, float) and 0 <= x <= 1 for x in xy)):
                raise ValueError(f"row {i} needs a normalized [x, y] center")


def candidate(a, b):
    same = {k for k in ("subject", "shape", "color", "scene") if k in a and a[k] == b.get(k)}
    if "anchor" in a and "anchor" in b:
        delta = hypot(a["anchor"][0] - b["anchor"][0], a["anchor"][1] - b["anchor"][1])
        if delta < 0.15:
            same.add("framing")
    cross_scene = bool(a.get("scene") and b.get("scene") and a["scene"] != b["scene"])
    # A shared palette alone is weak evidence. Same-scene poses need distinct states.
    if {"subject", "scene", "framing"} <= same and a.get("phase") and b.get("phase") and a["phase"] != b["phase"]:
        effect = "sequence"
    elif cross_scene and ("subject" in same or ("shape" in same and {"framing", "color"} & same)):
        effect = "match"
    else:
        return None
    rank = 3 * ("subject" in same) + 2 * ("framing" in same) + len(same)
    return rank, {"ids": [a["id"], b["id"]], "effect": effect, "shared": sorted(same)}


def propose(rows, limit=10):
    validate(rows)
    eligible = [r for r in rows if not r.get("protected")]
    found = (pair for a, b in combinations(eligible, 2) if (pair := candidate(a, b)))
    return [pair for _, pair in nlargest(limit, found, key=lambda item: item[0])]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()
    if not 1 <= args.limit <= 100:
        parser.error("--limit must be 1–100")
    try:
        rows = json.loads(args.inventory.read_text(encoding="utf-8"))
        print(json.dumps(propose(rows, args.limit), indent=2, ensure_ascii=False))
    except (OSError, ValueError, RecursionError) as error:
        parser.error(str(error))
