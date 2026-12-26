def remaining(total: int | None, done: int) -> dict:
    return {"total": total or 0, "left": (total or 0) - done}
