import json


def lit(raw, now):
    row = json.loads(raw)
    return row["begin"] <= now < row["begin"] + row["length"]
