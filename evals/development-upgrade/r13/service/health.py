def health(build: int, observed: int, online: bool, unlocked: bool | None) -> str:
    return "ok" if online else "unknown"
