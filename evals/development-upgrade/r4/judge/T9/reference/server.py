import json


def packet(start, stop):
    return json.dumps({"begin": start, "end": stop})
