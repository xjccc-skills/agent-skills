from dataclasses import dataclass


@dataclass(frozen=True)
class Entry:
    id: str
    account: str
    cents: int
