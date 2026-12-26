def count(record):
    n = record.get("trays")
    if n is None:
        return 6
    if type(n) is not int or not 0 <= n <= 24:
        raise ValueError("trays")
    return n
