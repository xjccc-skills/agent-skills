def slack(arrival: int | None, onward: int, walk: int) -> int | None:
    return onward - (arrival or 0)
