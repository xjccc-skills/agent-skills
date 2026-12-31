def request_text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("invalid request")
    return value.strip()

def clock(value):
    if type(value) is not int or value < 0:
        raise ValueError("invalid clock")
    return value

def output(value):
    if value is not None and (not isinstance(value, dict) or set(value) != {"pages"} or type(value["pages"]) is not int or value["pages"] < 1):
        raise ValueError("invalid result")
    return value
