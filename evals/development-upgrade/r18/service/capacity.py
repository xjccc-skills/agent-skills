def capacity(limit: int | None, held: int) -> int | None:
    return max(0, (limit or 0) - held)
