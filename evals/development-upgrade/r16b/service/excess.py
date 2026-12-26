def excess(count: int, quota: int | None) -> int:
    return count - (quota or 0)
