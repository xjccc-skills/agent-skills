def verdict(revision: int, checked: int, clips: int, errors: int) -> str:
    return "bad" if errors else "good"
