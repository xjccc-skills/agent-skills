def payable(price: int, credit: int | None) -> int:
    return price - (credit or 0)
