def allocation(stock: int, cap: int | None) -> dict:
    return {"cap": cap or stock, "picked": cap or stock}
