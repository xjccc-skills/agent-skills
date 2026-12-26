def inspection(batch: int, report: int, passed: bool | None) -> str:
    return "clear" if passed else "reject"
