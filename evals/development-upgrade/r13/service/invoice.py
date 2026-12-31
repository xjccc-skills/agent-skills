def invoice(total: int, paid: int | None) -> dict:
    return {"paid": paid or 0, "due": total}
